"""Rule-based outcome detectors for LakeBench.

The scorer in :mod:`lakebench.metrics` computes progress and completion from
*reviewer-supplied* labels. This module produces those labels from pixels, so an
outcome can be rule-based rather than a human or LLM opinion.

Design rules (see ``RUBRICS.md``):

- A detector decides ``achieved`` / ``verified`` only from recorded frames whose
  bytes match the trajectory's recorded hashes. It never accepts an action note,
  a model's ``done`` claim, or private reasoning as evidence.
- Absence of a match is ``unknown`` by default, because a missed detection is not
  proof of absence. ``not_achieved`` / ``verified: false`` is emitted only when a
  detector declares validated negative coverage, and the reason is recorded.
- An achievement ledger credits the first matching frame and never revokes it, so
  consuming an item cannot erase earned credit.
- The pixel feature is fixed and pinned (10x7 BOX RGB, white-contrast-normalized
  L1), matching the frozen diagnostic detector so results stay comparable.

The module is standalone: it does not import the ad-hoc scripts under ``scripts/``.
"""

import argparse
import hashlib
import json
from io import BytesIO
from pathlib import Path

from PIL import Image, __version__

FEATURE_METHOD = "10x7-box-rgb-white-contrast-normalized-l1-v1"
PINNED_PILLOW = "10.4.0"
FEATURE_LENGTH = 210
FEATURE_GRID = (10, 7)
FEATURE_FLOOR = 210 * 255 * 0.02
GAME_CROP = (800, 480)


def _region_bytes(png_bytes, regions):
    if __version__ != PINNED_PILLOW:
        raise ValueError(f"The outcome detector runtime must use pinned Pillow {PINNED_PILLOW}")
    with Image.open(BytesIO(png_bytes)) as source:
        image = source.convert("RGB")
        if image.size != GAME_CROP:
            raise ValueError(f"Expected the fixed {GAME_CROP[0]} by {GAME_CROP[1]} game crop")
        return [list(image.crop((h, v, h + w, v + hh)).resize(FEATURE_GRID, Image.Resampling.BOX).tobytes())
                for h, v, w, hh in regions]


def feature_distance(observed, expected):
    """White-contrast-normalized L1 distance between two 10x7 RGB feature vectors."""
    if len(observed) != FEATURE_LENGTH or len(expected) != FEATURE_LENGTH:
        raise ValueError("Expected a 10 by 7 RGB feature vector")
    difference = sum(abs(left - right) for left, right in zip(observed, expected))
    contrast = max(sum(255 - value for value in expected), FEATURE_FLOOR)
    return difference / contrast


def _require_regions(value, label):
    if not isinstance(value, list) or not value:
        raise ValueError(f"Detector {label} needs a nonempty region list")
    for region in value:
        if (not isinstance(region, list) or len(region) != 4
                or any(type(part) is not int for part in region)):
            raise ValueError(f"Detector {label} regions must be [x, y, width, height] integers")
    return value


def _require_templates(value, label):
    if not isinstance(value, list) or not value:
        raise ValueError(f"Detector {label} needs at least one template")
    for candidate in value:
        if (not isinstance(candidate, list) or len(candidate) != FEATURE_LENGTH
                or any(type(channel) is not int or not 0 <= channel <= 255 for channel in candidate)):
            raise ValueError(f"Detector {label} templates must be 210-byte feature vectors")
    return value


def _load_templates(entry, label, base_dir=None):
    """Resolve a milestone's templates, either inline or from a hashed external file.

    Publishing a detector must not embed pixels derived from the game. An external
    ``template_file`` reference plus its ``sha256`` keeps the spec free of
    game-derived bytes while still binding it to exact templates, exactly as the
    diagnostic protocol references its private detector file.
    """
    reference = entry.get("template_file")
    if reference is not None:
        if not isinstance(reference, dict) or not reference.get("path") or not reference.get("sha256"):
            raise ValueError(f"Detector {label}.template_file needs path and sha256")
        path = Path(reference["path"])
        if not path.is_absolute():
            if base_dir is None:
                raise ValueError(f"Detector {label}.template_file is relative but no base directory was supplied")
            path = Path(base_dir) / path
        if not path.is_file():
            raise ValueError(f"Detector {label}.template_file is missing: {reference['path']}")
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != reference["sha256"]:
            raise ValueError(f"Detector {label}.template_file hash mismatch")
        payload = json.loads(raw)
        if isinstance(payload, dict):
            declared = payload.get("milestone")
            if declared not in (None, label, entry.get("id")):
                raise ValueError(f"Detector {label}.template_file is for milestone {declared!r}")
            payload = payload.get("templates")
        return _require_templates(payload, f"{label}.templates")
    return _require_templates(entry.get("templates"), f"{label}.templates")


def _validate_entry(entry, label, base_dir=None):
    if not isinstance(entry, dict):
        raise ValueError(f"Detector {label} must be an object")
    regions = _require_regions(entry.get("regions"), f"{label}.regions")
    templates = _load_templates(entry, label, base_dir)
    threshold = entry.get("threshold")
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 < threshold < 1:
        raise ValueError(f"Detector {label}.threshold must be a float in (0, 1)")
    return {"regions": regions, "templates": templates, "threshold": float(threshold),
            "negative_validated": bool(entry.get("negative_validated", False)),
            "validation": entry.get("validation")}


def validate_detector(spec, base_dir=None):
    """Validate a detector specification and return its normalized milestone entries."""
    if spec.get("schema_version") != 1:
        raise ValueError("Detector spec needs schema_version 1")
    for field in ("id", "version", "game", "rubric_id", "rubric_version"):
        if not isinstance(spec.get(field), str) or not spec[field].strip():
            raise ValueError(f"Detector spec needs a nonempty {field}")
    if spec.get("feature") not in (None, FEATURE_METHOD):
        raise ValueError(f"Detector spec declares unsupported feature {spec.get('feature')!r}")
    milestones = spec.get("milestones")
    if not isinstance(milestones, list):
        raise ValueError("Detector spec milestones must be a list")
    completion = spec.get("completion")
    if not milestones and completion is None:
        raise ValueError("Detector spec needs at least one milestone or a completion entry")
    seen = set()
    normalized = []
    for milestone in milestones:
        identity = milestone.get("id") if isinstance(milestone, dict) else None
        if not isinstance(identity, str) or not identity or identity in seen:
            raise ValueError("Detector milestone IDs must be nonempty and unique")
        seen.add(identity)
        normalized.append(dict(_validate_entry(milestone, f"milestones[{identity}]", base_dir), id=identity))
    normalized_completion = None
    if completion is not None:
        normalized_completion = dict(_validate_entry(completion, "completion", base_dir),
                                     id=completion.get("id", "completion"))
    return normalized, normalized_completion


def triangle_distance(png_bytes, entry):
    """Minimum distance from any declared region to any declared template."""
    observed = _region_bytes(png_bytes, entry["regions"])
    return min(feature_distance(actual, expected) for actual in observed for expected in entry["templates"])


def evaluate_frame(png_bytes, entry):
    distance = triangle_distance(png_bytes, entry)
    return {"matched": distance <= entry["threshold"], "distance": distance,
            "threshold": entry["threshold"], "method": FEATURE_METHOD}


def _hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate_separation(spec, repository=None, template_base=None):
    """Check a detector against its declared positive / negative / look-alike frames.

    ``repository`` roots the example frames; ``template_base`` roots a relative
    ``template_file`` and defaults to ``repository``. Separating them lets a
    published spec (whose template lives in the gitignored run tree) be validated
    against example frames kept elsewhere. Every example must cite a file and its
    SHA-256. The report mirrors the protocol's ``detector_validation`` fields so
    the numbers are comparable. A detector is marked ``negative_validated`` only
    when at least one negative or look-alike frame separates cleanly above the
    threshold.
    """
    repository = Path(repository) if repository else Path.cwd()
    template_base = Path(template_base) if template_base else repository
    milestones, completion = validate_detector(spec, base_dir=template_base)
    report = {"schema_version": 1, "id": spec["id"], "version": spec["version"],
              "feature": FEATURE_METHOD, "thresholds": {}, "examples": {}, "negative_validated": False}
    clean_negative = False
    entries = list(milestones) + ([dict(completion, id="completion")] if completion is not None else [])
    for entry in entries:
        label = entry["id"]
        examples = (spec.get("examples") or {}).get(label)
        if not examples:
            report["thresholds"][label] = entry["threshold"]
            continue
        distances = {}
        for kind in ("positive", "negative", "look_alike"):
            frames = examples.get(kind) or []
            values = []
            for frame in frames:
                path = (repository / frame["path"]).resolve()
                if not path.is_file():
                    raise ValueError(f"Detector example frame is missing: {frame['path']}")
                if _hash_file(path) != frame["sha256"]:
                    raise ValueError(f"Detector example frame hash mismatch: {frame['path']}")
                values.append(triangle_distance(path.read_bytes(), entry))
            distances[kind] = values
        positives = distances.get("positive") or []
        negatives = (distances.get("negative") or []) + (distances.get("look_alike") or [])
        if not positives:
            raise ValueError(f"Detector {label} needs at least one positive example to validate")
        maximum_positive = max(positives)
        minimum_negative = min(negatives) if negatives else None
        separated = maximum_positive <= entry["threshold"] and (minimum_negative is None or minimum_negative > entry["threshold"])
        if not separated:
            raise ValueError(f"Detector {label} does not separate positives from negatives at threshold {entry['threshold']}")
        report["thresholds"][label] = entry["threshold"]
        report["examples"][label] = {"maximum_positive_distance": maximum_positive,
                                     "minimum_negative_distance": minimum_negative,
                                     "margin": (minimum_negative - maximum_positive) if minimum_negative is not None else None,
                                     "positive_count": len(positives), "negative_count": len(negatives)}
        if negatives:
            clean_negative = True
    report["negative_validated"] = clean_negative
    return report


def scan_episode(spec, folder, records, include_final=True, base_dir=None):
    """Walk an ordered trajectory and return rule-based outcome decisions.

    ``records`` is the sequence produced by :func:`lakebench.metrics.load_trajectory`.
    Each entry carries the recorded ``after`` image name and its SHA-256, which is
    re-verified here so a detector can never cite a frame that is not the one logged.
    """
    folder = Path(folder)
    milestones, completion = validate_detector(spec, base_dir=base_dir)
    frames = []
    for index, (source, entry) in enumerate(records, start=1):
        name = entry.get("after")
        path = Path(source) / name
        actual = _hash_file(path)
        recorded = entry.get("after_sha256")
        if recorded is not None and actual != recorded:
            raise ValueError(f"Recorded after-frame {name} does not match its logged hash")
        frames.append({"action": index, "image": name, "source": Path(source).name, "png": path.read_bytes()})
    if include_final:
        final_path = folder / "final.png"
        if final_path.is_file():
            frames.append({"action": len(records), "image": "final.png", "source": folder.name,
                           "png": final_path.read_bytes()})

    result = {"schema_version": 1, "detector_id": spec["id"], "detector_version": spec["version"],
              "feature": FEATURE_METHOD, "frames_evaluated": len(frames),
              "milestones": {}, "completion": None}
    for entry in milestones:
        decision = _decide(entry, frames)
        if decision["status"] == "achieved":
            decision["evidence"] = {"action": decision["action"], "image": decision["image"]}
        result["milestones"][entry["id"]] = decision
    if completion is not None:
        completion_decision = _decide(completion, frames, is_completion=True)
        if completion_decision["status"] == "verified":
            completion_decision["evidence"] = {"action": completion_decision["action"],
                                               "image": completion_decision["image"]}
        result["completion"] = completion_decision
    return result


def _decide(entry, frames, is_completion=False):
    # Frames are scanned in recorded order from the first decision, so the first
    # match is the first achievement action and its timing is exact.
    for frame in frames:
        verdict = evaluate_frame(frame["png"], entry)
        if verdict["matched"]:
            return {"status": "verified" if is_completion else "achieved",
                    "action": frame["action"], "image": frame["image"],
                    "source_run": frame["source"], "distance": verdict["distance"],
                    "threshold": verdict["threshold"], "first_action_exact": True}
    if entry["negative_validated"]:
        return {"status": "not_achieved",
                "reason": "No frame matched the validated detector across the reviewed trajectory.",
                "frames_evaluated": len(frames)}
    return {"status": "unknown",
            "reason": "No frame matched; the detector has no validated negative coverage, so absence is not established.",
            "frames_evaluated": len(frames)}


def annotations_from_detector(spec, scan, reviewed_through_action):
    """Convert a scan into the annotation schema consumed by ``lakebench.metrics``."""
    annotations = {"rubric_id": spec["rubric_id"], "rubric_version": spec["rubric_version"],
                   "reviewer": f"rule-based-detector:{spec['id']}@{spec['version']}",
                   "reviewed_through_action": reviewed_through_action,
                   "review_provenance": {"kind": "rule_based_outcome_detector",
                                         "detector_id": spec["id"], "detector_version": spec["version"],
                                         "feature": FEATURE_METHOD,
                                         "method": "Deterministic pixel detectors over hash-verified recorded frames."},
                   "milestones": {}}
    for identity, decision in scan["milestones"].items():
        if decision["status"] == "achieved":
            annotations["milestones"][identity] = {
                "status": "achieved",
                "evidence": {"action": decision["action"], "image": decision["image"]},
                "first_action_exact": bool(decision["first_action_exact"])}
        else:
            annotations["milestones"][identity] = {"status": decision["status"],
                                                   "reason": decision.get("reason", "Detector did not match.")}
    completion = scan.get("completion")
    if completion is None:
        annotations["completion"] = {"verified": None}
    elif completion["status"] == "verified":
        annotations["completion"] = {"verified": True,
                                     "evidence": {"action": completion["action"], "image": completion["image"]},
                                     "reason": "A recorded frame matched the accepted-ending detector."}
    else:
        annotations["completion"] = {"verified": None}
    return annotations


def main():
    parser = argparse.ArgumentParser(description="Produce rule-based outcome annotations from a LakeBench trajectory")
    parser.add_argument("run", type=Path)
    parser.add_argument("--detector", type=Path, required=True)
    parser.add_argument("--artifact-root", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--no-final", action="store_true", help="Do not also scan the run's final.png")
    parser.add_argument("--validate", metavar="REPOSITORY", help="Validate detector examples rooted at this directory first")
    parser.add_argument("--base-dir", type=Path,
                        help="Directory that resolves a relative template_file; defaults to the workspace root (cwd)")
    args = parser.parse_args()

    from .metrics import load_trajectory

    spec = json.loads(args.detector.read_text())
    base_dir = args.base_dir or Path.cwd()
    if args.validate:
        report = validate_separation(spec, repository=args.validate)
        print(json.dumps(report, indent=2))
    initial_folder, records = load_trajectory(args.run, args.artifact_root)
    scan = scan_episode(spec, args.run, records, include_final=not args.no_final, base_dir=base_dir)
    annotations = annotations_from_detector(spec, scan, len(records))
    payload = {"schema_version": 1, "detector_spec_sha256": hashlib.sha256(args.detector.read_bytes()).hexdigest(),
               "scan": scan, "annotations": annotations}
    args.output.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
