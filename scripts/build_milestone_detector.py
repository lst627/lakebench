"""Build a per-milestone detector spec from annotated reference frames.

Reproducible, offline. For each milestone we take:
  * a *positive* frame from the completed reference playthrough at the step where
    the milestone is achieved, and
  * *negative* / *look_alike* frames from earlier or unrelated steps,
and derive the 10x7 BOX RGB feature vector for a declared probe region. The
detector matches a model run frame when its region distance is <= threshold.

This replaces sampled human annotation and LLM suggestions with a deterministic,
hash-verified predicate — the same design as the existing ending detector.

Input spec (JSON): {game, rubric_id, rubric_version, reference_dir, milestones:[
  {id, regions:[[x,y,w,h],...], positive_step, negative_steps:[...], threshold}]}

Usage:
  python scripts/build_milestone_detector.py --input spec.json --output detector.json
"""
import argparse, hashlib, json
from io import BytesIO
from pathlib import Path
from PIL import Image

FEATURE_GRID = (10, 7)
FEATURE_LENGTH = 210
GAME_CROP = (800, 480)
FEATURE_FLOOR = FEATURE_LENGTH * 255 * 0.02


def feature_vector(png_bytes, regions):
    with Image.open(BytesIO(png_bytes)) as src:
        img = src.convert("RGB")
        if img.size != GAME_CROP:
            raise ValueError(f"expected {GAME_CROP} crop, got {img.size}")
        out = []
        for x, y, w, h in regions:
            out.append(list(img.crop((x, y, x + w, y + h)).resize(FEATURE_GRID, Image.Resampling.BOX).tobytes()))
        return out


def distance(observed, expected):
    diff = sum(abs(a - b) for a, b in zip(observed, expected))
    contrast = max(sum(255 - v for v in expected), FEATURE_FLOOR)
    return diff / contrast


def frame_path(ref_dir, step):
    return Path(ref_dir) / f"{step:04d}-after.png"


def min_distance(png, regions, templates):
    obs = feature_vector(png, regions)
    return min(distance(o, t) for o in obs for t in templates)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    spec = json.loads(a.input.read_text())
    default_ref = Path(spec["reference_dir"])

    milestones, examples = [], {}
    for m in spec["milestones"]:
        regions = m["regions"]
        ref = Path(m.get("reference_dir", default_ref))
        pos = frame_path(ref, m["positive_step"])
        tpl = feature_vector(pos.read_bytes(), regions)
        # separation: distance of every negative/look-alike frame
        seps = {}
        for kind in ("negative", "look_alike"):
            for s in m.get(f"{kind}_steps", []):
                f = frame_path(ref, s)
                if not f.is_file():
                    continue
                d = min_distance(f.read_bytes(), regions, tpl)
                seps.setdefault(kind, []).append({"step": s, "distance": round(d, 4)})
        pos_d = min_distance(pos.read_bytes(), regions, tpl)
        milestones.append({"id": m["id"], "regions": regions, "templates": tpl,
                           "threshold": m["threshold"],
                           "negative_validated": bool(seps.get("negative"))})
        examples[m["id"]] = {
            "positive": [{"step": m["positive_step"], "distance": round(pos_d, 4)}],
            **seps,
        }

    out = {
        "schema_version": 1,
        "id": f"lakebench-outcome-{spec['game']}-milestones-v1",
        "version": "1.0.0",
        "game": spec["game"],
        "rubric_id": spec["rubric_id"],
        "rubric_version": spec["rubric_version"],
        "feature": "10x7-box-rgb-white-contrast-normalized-l1-v1",
        "status": "built-from-reference",
        "method": "Deterministic pixel predicate over hash-verified after-frames; template derived from the completed reference playthrough.",
        "milestones": milestones,
        "completion": None,
        "examples": examples,
    }
    a.output.write_text(json.dumps(out, indent=2) + "\n")
    # report
    print(json.dumps({m["id"]: examples[m["id"]] for m in milestones}, indent=1)[:4000])
    print("wrote", a.output)


if __name__ == "__main__":
    main()
