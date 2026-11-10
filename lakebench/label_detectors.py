"""OCR-based milestone detectors for LakeBench.

Each milestone is a deterministic predicate over text the game itself prints on
screen. This is robust where pixel templates are not: the label band moves and
the item art shifts, but the printed words are stable across reference and model
runs (verified: "shrimp head" OCRs identically in both).

A detector spec (schema v2) declares, per milestone:
  {"id", "kind": "label_text"|"any_text", "match": ["shrimp", "hedd"], "region": [x,y,w,h]}

`evaluate` runs OCR once per frame on the declared region and tests the predicate.
Missing text -> not matched (never credited). This module imports RapidOCR lazily
so it is optional.
"""
from __future__ import annotations

import json
from pathlib import Path

METHOD = "ocr-rapidocr-onnxruntime-v1"
GAME_CROP = (800, 480)
DEFAULT_BAND = [400, 18, 345, 42]     # the game's printed-label band
FULL = [0, 0, 800, 480]

_OCR = None
_THREADS = None


def _ocr(threads=None):
    """Lazy RapidOCR engine. ``threads`` caps ONNX intra/inter-op threads.

    RapidOCR's default config sets intra_op_num_threads=-1 (use every core), which
    spawns one thread per core and can fail on shared/limited nodes. Pass a small
    number when running in a Slurm allocation.
    """
    global _OCR
    if _OCR is None or (threads is not None and _THREADS != threads):
        from rapidocr_onnxruntime import RapidOCR
        kw = {} if threads is None else {"intra_op_num_threads": threads, "inter_op_num_threads": 1}
        _OCR = RapidOCR(**kw)
        _THREADS = threads
    return _OCR


def _texts(image, region, scale=2):
    box = (region[0], region[1], region[0] + region[2], region[1] + region[3])
    crop = image.crop(box)
    crop = crop.resize((crop.width * scale, crop.height * scale))
    result, _ = _ocr()(crop)
    return " ".join(item[1] for item in (result or [])).lower()


def validate_spec(spec):
    if spec.get("schema_version") != 2:
        raise ValueError("label detector spec needs schema_version 2")
    for field in ("id", "version", "game", "rubric_id", "rubric_version"):
        if not isinstance(spec.get(field), str) or not spec[field].strip():
            raise ValueError(f"spec needs a nonempty {field}")
    if spec.get("feature") not in (None, METHOD):
        raise ValueError(f"unsupported feature {spec.get('feature')!r}")
    seen = set()
    for m in spec.get("milestones", []):
        ident = m.get("id")
        if not isinstance(ident, str) or not ident or ident in seen:
            raise ValueError("milestone ids must be nonempty and unique")
        seen.add(ident)
        if m.get("kind") not in {"label_text", "any_text"}:
            raise ValueError(f"{ident}: kind must be label_text or any_text")
        if m["kind"] == "label_text":
            if not isinstance(m.get("match"), list) or not m["match"]:
                raise ValueError(f"{ident}: label_text needs a nonempty match list")
        region = m.get("region", DEFAULT_BAND)
        if len(region) != 4 or any(type(v) is not int for v in region):
            raise ValueError(f"{ident}: region must be 4 integers")
    return spec["milestones"]


def evaluate_frame(spec, image):
    """Return {milestone_id: bool} for one frame."""
    matches = {}
    for m in spec["milestones"]:
        if m["kind"] == "any_text":
            continue
        text = _texts(image, m.get("region", DEFAULT_BAND))
        matched = any(token.lower() in text for token in m["match"])
        matches[m["id"]] = matched
    return matches


def scan_episode(spec, folder, records, include_final=True):
    from PIL import Image
    from io import BytesIO
    folder = Path(folder)
    first = {}
    for _, entry in records:
        path = folder / entry["after"]
        if not path.is_file():
            continue
        with Image.open(BytesIO(path.read_bytes())) as im:
            for mid, ok in evaluate_frame(spec, im.convert("RGB")).items():
                if ok and mid not in first:
                    first[mid] = entry["step"]
    return first
