"""Outcome judge: deterministic per-milestone detection from a recorded run.

Each milestone is a predicate over the game's own on-screen text (the label the
game prints when you act) and, for a few, the whole frame. Predicates are
declared in a spec file and run over hash-verified after-frames.

This is the outcome counterpart to the process judge. It emits `achieved` /
`not_achieved` per milestone; a milestone whose signal never appears is
`not_achieved` (we saw every frame), and one the spec marks `visual` without a
signal is reported `unsupported` rather than guessed.

Usage:
  python -m lakebench.outcome_judge --spec <spec.json> --run <run-dir> --output <out.json>
"""
from __future__ import annotations

import argparse, hashlib, json, os
from pathlib import Path

BAND = (330, 8, 790, 72)
# Item labels are printed as LARGE glyphs at varying screen positions (game- and
# scene-dependent): measured 24-44 px tall across the reference sets. Smaller
# signs, dial numbers, inventory digits and dialogue are usually filtered out,
# but title and recipe headings can also be large. A fixed crop band cannot
# follow the label, so known heading collisions need spec-level exclusions.
LABEL_MIN_HEIGHT = 24
_ocr = None


def _engine():
    global _ocr
    if _ocr is None:
        import os
        from rapidocr_onnxruntime import RapidOCR
        n = os.environ.get("LAKEBENCH_OCR_THREADS")
        kw = {"intra_op_num_threads": int(n), "inter_op_num_threads": 1} if n else {}
        _ocr = RapidOCR(**kw)
    return _ocr


def band_text(path):
    from PIL import Image
    im = Image.open(path).convert("RGB").crop(BAND)
    im = im.resize((im.width * 2, im.height * 2))
    res, _ = _engine()(im)
    return " ".join(t[1] for t in (res or [])).strip().lower()


def full_text(path):
    from PIL import Image
    im = Image.open(path).convert("RGB").resize((1600, 960))
    res, _ = _engine()(im)
    return " ".join(t[1] for t in (res or [])).strip().lower()


def label_text(path, min_height=LABEL_MIN_HEIGHT):
    """OCR the whole frame, keeping only boxes tall enough to be an item label.

    The game prints each item label as a large word at a game/scene-specific
    position (top-centre, top-left, or lower-right), so a fixed crop both misses
    labels and clips glyphs (clipping "egg" produced the misread "66a"). Reading
    the full frame and filtering by glyph height keeps the label and drops
    smaller recipe/dialogue text. Large headings need separate context rules.

    The game's thin hand-drawn font is misread on some frames ("grass" ->
    "grdss") and read correctly on others only after binarising, so run OCR over
    the raw frame and a few binarisations and union the tokens. Match terms
    still have to appear as whole tokens, with spec-level exclusions for known
    menu and recipe collisions.
    """
    from PIL import Image
    from PIL import ImageOps
    import numpy as np
    im = Image.open(path).convert("RGB")
    variants = [im]
    gray = ImageOps.grayscale(im)
    for threshold in (130, 150):
        variants.append(gray.point(lambda value: 0 if value < threshold else 255).convert("RGB"))
    tokens = []
    for variant in variants:
        res, _ = _engine()(np.asarray(variant))
        for box, text, _conf in (res or []):
            ys = [point[1] for point in box]
            if int(max(ys) - min(ys)) >= min_height:
                tokens.extend(text.lower().split())
    return " ".join(dict.fromkeys(tokens))


def label_region_text(path, box):
    """Read a known item-label position when whole-frame OCR misses thin glyphs."""
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("RGB").crop(tuple(box))
    im = im.resize((im.width * 2, im.height * 2))
    res, _ = _engine()(np.asarray(im))
    return " ".join(text.lower() for _box, text, _conf in (res or []))


# Label glyph box; dark-column count in this strip is 42-106 when the game prints
# a label and 0 when it does not (validated on labelled vs plain frames).
GLYPH_BOX = (425, 26, 610, 52)


def has_label_glyphs(path):
    """Cheap pre-filter: True only if the strip looks like it holds printed text."""
    from PIL import Image
    import numpy as np
    a = np.asarray(Image.open(path).convert("L").crop(GLYPH_BOX)).astype(int)
    return int(((a < 95).sum(axis=0) >= 4).sum()) >= 8


def mean_luma(path):
    """Mean luminance of the whole frame (0-255). Cheap whole-frame pre-filter."""
    from PIL import Image
    import numpy as np
    return float(np.asarray(Image.open(path).convert("L")).mean())


def _visual_feature(path, box, ds=(20, 20)):
    """Coarse RGB thumbnail of a region, for state-change comparison."""
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("RGB").crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
    return np.asarray(im.resize(ds, Image.Resampling.BOX)).astype(float)


def _white_fraction(path, box, threshold=200):
    """Fraction of near-white pixels in a region (bright overlay lines)."""
    from PIL import Image
    import numpy as np
    im = Image.open(path).convert("RGB").crop((box[0], box[1], box[0] + box[2], box[1] + box[3]))
    a = np.asarray(im).astype(int)
    return float(((a[:, :, 0] > threshold) & (a[:, :, 1] > threshold) & (a[:, :, 2] > threshold)).mean())


def _visual_distance(a, b):
    import numpy as np
    return float(np.abs(a - b).mean())


def _hit(text, terms):
    """Whole-token containment; a multi-word term is a contiguous phrase.

    Punctuation is stripped first: labels OCR with trailing marks (e.g. "heart."
    or "flower 于"). A single-word term matches one token; a multi-word term
    (e.g. "rusty lake", "the end") must appear as that contiguous token run, so
    an ending screen is not credited by the two words appearing apart.
    """
    import re
    toks = re.sub(r"[^a-z0-9]+", " ", text).split()
    for term in terms:
        want = term.split()
        if len(want) == 1:
            if want[0] not in toks:
                return False
        else:
            if not any(toks[i:i + len(want)] == want for i in range(len(toks) - len(want) + 1)):
                return False
    return True


def _hit_any(text, alternatives):
    """True if ANY alternative matches. Each alternative is a term list (AND).

    Used where the same item prints under different OCR spellings, e.g. the
    Seasons pill the game labels "prozac" (OCR sometimes "prozdc").
    """
    return any(_hit(text, terms) for terms in alternatives)


REPO_ROOT = Path(__file__).resolve().parent.parent
# Rollouts are recorded under the workspace's runs/ directory, which is NOT the
# repo's own (gitignored, empty) runs/. Search a few roots so a spec's
# repo-relative template path resolves regardless of CWD or checkout layout.
# Template refs are written as "runs/<run>/<frame>.png", so the base is the
# directory that CONTAINS runs/ -- the workspace, not the runs/ dir itself.
RUNS_BASE_CANDIDATES = (
    os.environ.get("LAKEBENCH_RUNS_BASE"),
    str(REPO_ROOT.parent.parent),
    str(REPO_ROOT),
)


def resolve_template(ref):
    """Resolve a spec's visual-template path.

    Specs store workspace-relative paths (e.g. "runs/<run>/0114-after.png"). These
    are resolved against the workspace base, not the CWD: resolving against CWD
    silently breaks whenever the judge is invoked outside the repo.
    """
    p = Path(ref)
    if p.is_absolute():
        return p
    for base in RUNS_BASE_CANDIDATES:
        if not base:
            continue
        candidate = Path(base) / p
        if candidate.is_file():
            return candidate
    return p


def verify_run_frames(run):
    """Require a complete, sequential, hash-matched after-frame log."""
    run = Path(run)
    log = run / 'steps.jsonl'
    if not log.is_file():
        raise ValueError(f'{run}: missing steps.jsonl; cannot verify after-frames')
    rows = [json.loads(line) for line in log.read_text().splitlines() if line.strip()]
    if any(row.get('decision_recorded') and row.get('executed') and not row.get('after') for row in rows):
        raise ValueError(f'{run}: an executed decision has no after-frame')
    recorded = [row for row in rows if row.get('after')]
    frames = sorted(run.glob('*-after.png'))
    if not recorded or len(frames) != len(recorded):
        raise ValueError(f'{run}: {len(frames)} after-frames but {len(recorded)} recorded after-images')
    for index, (row, frame) in enumerate(zip(recorded, frames)):
        expected = f'{index:04d}-after.png'
        if row.get('step') != index or row['after'] != expected or frame.name != expected:
            raise ValueError(f'{run}: nonsequential or mismatched after-frame at step {index}')
        recorded_hash = row.get('after_sha256')
        if not isinstance(recorded_hash, str) or len(recorded_hash) != 64:
            raise ValueError(f'{run}: missing after_sha256 at step {index}')
        actual = hashlib.sha256(frame.read_bytes()).hexdigest()
        if actual != recorded_hash:
            raise ValueError(f'{frame}: after-frame SHA-256 mismatch at step {index}')
    return len(frames)


def judge(run, spec, stride=1):
    """OCR each frame once, then test every milestone against its text."""
    run = Path(run)
    frames = sorted(run.glob("*-after.png"))[::stride]
    # Which milestones need band vs full text?
    needs_band = any(m["kind"] == "label" for m in spec["milestones"])
    needs_full = any(m["kind"] == "full" for m in spec["milestones"])
    # Lazy, memoised text per frame: full-frame OCR is expensive and a `full`
    # milestone usually matches near the end of the run, so computing it for
    # every frame up front dominates the runtime (and made 1,000-frame runs
    # exceed the job time limit). Semantics are unchanged -- each frame is
    # still OCR'd at most once per cache.
    band_cache: dict[int, str] = {}
    full_cache: dict[int, str] = {}

    def band_at(i: int) -> str:
        if i not in band_cache:
            # Whole-frame OCR, filtered to large (item-label) glyphs. A fixed
            # crop cannot follow the game's varying label position.
            band_cache[i] = label_text(frames[i])
        return band_cache[i]

    def full_at(i: int) -> str:
        if i not in full_cache:
            full_cache[i] = full_text(frames[i])
        return full_cache[i]
    visual_templates = spec.get("visual_templates", {})
    results = {}
    for m in spec["milestones"]:
        kind = m["kind"]
        if kind == "visual_parts":
            parts = m["parts"]
            required = m["required"]
            if not parts or not 1 <= required <= len(parts):
                raise ValueError(f"Invalid visual_parts rule for {m['id']}")
            templates = []
            for part in parts:
                box = part["region"]
                ref = resolve_template(part["template"])
                templates.append((box, tuple(part.get("grid", (20, 20))),
                                  float(part["threshold"]),
                                  _visual_feature(ref, box, tuple(part.get("grid", (20, 20))))))
            got = None
            for frame in frames:
                matches = sum(_visual_distance(_visual_feature(frame, box, grid), template) <= threshold
                              for box, grid, threshold, template in templates)
                if matches >= required:
                    got = int(frame.name[:4])
                    break
            results[m["id"]] = {"status": "achieved" if got is not None else "not_achieved",
                                **({"first_step": got} if got is not None else {})}
            continue
        if kind == "visual":
            box = m["region"]; thr = m["threshold"]
            tpl_refs = visual_templates.get(m["id"], [])
            if isinstance(tpl_refs, str):
                tpl_refs = [tpl_refs]
            tpls = [_visual_feature(resolve_template(fp), box, tuple(m.get("grid", (20, 20)))) for fp in tpl_refs]
            got = None
            if tpls:
                for p in frames:
                    fv = _visual_feature(p, box, tuple(m.get("grid", (20, 20))))
                    if min(_visual_distance(fv, t) for t in tpls) <= thr:
                        got = int(p.name[:4]); break
            results[m["id"]] = {"status": "achieved" if got is not None else "not_achieved",
                                **({"first_step": got} if got is not None else {})}
            continue
        if kind == "white_fraction":
            box = m["region"]; thr = m["threshold"]
            got = next((int(p.name[:4]) for p in frames if _white_fraction(p, box) >= thr), None)
            results[m["id"]] = {"status": "achieved" if got is not None else "not_achieved",
                                **({"first_step": got} if got is not None else {})}
            continue
        if kind == "not_supported":
            results[m["id"]] = {"status": "unsupported", "reason": m.get("reason", "")}
            continue
        text_at = band_at if kind == "label" else full_at
        if kind == "label" and m.get("fallback_region"):
            box = m["fallback_region"]
            text_at = lambda i, box=box: band_at(i) + " " + label_region_text(frames[i], box)
        # `after_step` restricts the search to frames at/after that step: an
        # earlier appearance of the same token is a different object (e.g. the
        # floor "small key" before the sunflower key). Searching only the later window is the correct read;
        # discarding the milestone on an earlier match would report a real
        # achievement as not_achieved.
        after = m.get("after_step") or 0
        idx = [i for i, p in enumerate(frames) if int(p.name[:4]) >= after]
        # A `full` milestone may declare `max_mean_luma`. Whole-frame OCR costs
        # ~1s per frame, so scanning 1,000 frames exhausts a job's time budget.
        # End cards and launch menus are dark screens; ordinary gameplay frames
        # are bright. Filtering on mean luma is a cheap pre-check that preserves
        # the result while cutting the OCR count from 1,000 to a handful.
        if kind == "full" and m.get("max_mean_luma") is not None:
            cap = float(m["max_mean_luma"])
            idx = [i for i in idx if mean_luma(frames[i]) <= cap]
        if kind == "label" and m.get("visual_context"):
            context = m["visual_context"]
            box = context["region"]
            grid = tuple(context.get("grid", (20, 20)))
            template = _visual_feature(resolve_template(context["template"]), box, grid)
            threshold = float(context["threshold"])
            idx = [i for i in idx
                   if _visual_distance(_visual_feature(frames[i], box, grid), template) <= threshold]
        def allowed_text(i: int) -> bool:
            # Some large menu/recipe text contains an item token without the
            # corresponding reward. Keep the exclusion local to that milestone.
            excluded = m.get("exclude_match")
            return not excluded or not _hit(text_at(i), excluded)
        if m.get("match_all"):
            # conjunction: every term must appear at some frame; first_step is the
            # last term's first appearance (when the set is complete).
            firsts = []
            for term in m["match_all"]:
                hit = next((int(frames[i].name[:4]) for i in idx
                            if term in text_at(i).split() and allowed_text(i)), None)
                firsts.append(hit)
            got = max(firsts) if all(f is not None for f in firsts) else None
        elif m.get("match_any"):
            # alternatives: any one spelling/expression counts (OCR variants).
            got = next((int(frames[i].name[:4]) for i in idx
                        if _hit_any(text_at(i), m["match_any"]) and allowed_text(i)), None)
        else:
            got = next((int(frames[i].name[:4]) for i in idx
                        if _hit(text_at(i), m["match"]) and allowed_text(i)), None)
        results[m["id"]] = {"status": "achieved" if got is not None else "not_achieved",
                            **({"first_step": got} if got is not None else {})}
    achieved = sum(1 for v in results.values() if v["status"] == "achieved")
    supported = sum(1 for v in results.values() if v["status"] != "unsupported")
    return {"run": str(run), "game": spec["game"], "rubric_id": spec["rubric_id"],
            "rubric_version": spec["rubric_version"], "frames": len(frames), "stride": stride,
            "milestones_reached": achieved, "milestones_supported": supported,
            "milestones_total": len(spec["milestones"]), "milestones": results}


def spec_for_game(game_key):
    from . import games
    g = games.lookup(game_key)
    if not g.outcome_spec:
        raise SystemExit(f"{game_key}: no outcome-judge spec registered")
    path = Path(__file__).resolve().parent.parent / g.outcome_spec
    if not path.is_file():
        raise SystemExit(f"{game_key}: spec missing at {g.outcome_spec}")
    return json.loads(path.read_text())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--spec", type=Path)
    ap.add_argument("--game", help="registry key; resolves the spec automatically")
    ap.add_argument("--run", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--stride", type=int, default=1)
    a = ap.parse_args()
    if a.spec:
        spec = json.loads(a.spec.read_text())
    elif a.game:
        spec = spec_for_game(a.game)
    else:
        raise SystemExit("pass --spec or --game")
    verify_run_frames(a.run)
    result = judge(a.run, spec, a.stride)
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("milestones_reached", "milestones_supported", "milestones_total")}))
    for mid, v in result["milestones"].items():
        print(f"  {mid:24s} {v['status']}" + (f" @ {v.get('first_step')}" if v.get("first_step") else ""))


if __name__ == "__main__":
    main()
