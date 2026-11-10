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

import argparse, json
from pathlib import Path

BAND = (330, 8, 790, 72)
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
    """Exact-token containment: every term must appear as a whole token."""
    toks = set(text.replace(",", " ").split())
    return all(t in toks for t in terms)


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
            p = frames[i]
            # Only OCR a frame when its label strip actually holds text; else "".
            band_cache[i] = band_text(p) if has_label_glyphs(p) else ""
        return band_cache[i]

    def full_at(i: int) -> str:
        if i not in full_cache:
            full_cache[i] = full_text(frames[i])
        return full_cache[i]
    visual_templates = spec.get("visual_templates", {})
    results = {}
    for m in spec["milestones"]:
        kind = m["kind"]
        if kind == "visual":
            box = m["region"]; thr = m["threshold"]
            tpl_refs = visual_templates.get(m["id"], [])
            if isinstance(tpl_refs, str):
                tpl_refs = [tpl_refs]
            tpls = [_visual_feature(fp, box, tuple(m.get("grid", (20, 20)))) for fp in tpl_refs]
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
        # `after_step` restricts the search to frames at/after that step: an
        # earlier appearance of the same token is a different object (e.g. the
        # floor "small key" before the sunflower key, or the sugar cube before
        # the black cube). Searching only the later window is the correct read;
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
        if m.get("match_all"):
            # conjunction: every term must appear at some frame; first_step is the
            # last term's first appearance (when the set is complete).
            firsts = []
            for term in m["match_all"]:
                hit = next((int(frames[i].name[:4]) for i in idx if term in text_at(i).split()), None)
                firsts.append(hit)
            got = max(firsts) if all(f is not None for f in firsts) else None
        else:
            got = next((int(frames[i].name[:4]) for i in idx if _hit(text_at(i), m["match"])), None)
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
    result = judge(a.run, spec, a.stride)
    a.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({k: result[k] for k in ("milestones_reached", "milestones_supported", "milestones_total")}))
    for mid, v in result["milestones"].items():
        print(f"  {mid:24s} {v['status']}" + (f" @ {v.get('first_step')}" if v.get("first_step") else ""))


if __name__ == "__main__":
    main()
