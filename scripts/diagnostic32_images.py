"""Screenshot-only local detectors with explicit rendering-variation tolerance."""
import hashlib
from io import BytesIO
import json
from pathlib import Path

from PIL import Image, __version__


def region_features(png, regions):
    if __version__ != '10.4.0':
        raise ValueError('The diagnostic image runtime must use pinned Pillow 10.4.0')
    with Image.open(BytesIO(png)) as source:
        image = source.convert('RGB')
        if image.size != (800, 480):
            raise ValueError('Expected the fixed 800 by 480 game crop')
        return [list(image.crop((horizontal, vertical, horizontal + width, vertical + height))
                     .resize((10, 7), Image.Resampling.BOX).tobytes())
                for horizontal, vertical, width, height in regions]


def feature_distance(observed, expected):
    if len(observed) != 210 or len(expected) != 210:
        raise ValueError('Expected a 10 by 7 RGB feature vector')
    difference = sum(abs(left - right) for left, right in zip(observed, expected))
    contrast = max(sum(255 - value for value in expected), 210 * 255 * .02)
    return difference / contrast


def templates(checkpoint):
    path = Path(checkpoint['detector_path'])
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != checkpoint['detector_sha256']:
        raise ValueError('Frozen detector template changed')
    return json.loads(raw)


def checkpoint_distance(png, checkpoint, stage):
    observed = region_features(png, checkpoint['checkpoint_regions'])
    return min(max(feature_distance(actual, expected) for actual, expected in zip(observed, candidate))
               for candidate in templates(checkpoint)[stage])


def evaluate_success(png, checkpoint):
    observed = region_features(png, checkpoint['success_regions'])
    distance = min(feature_distance(actual, expected) for actual in observed
                   for expected in templates(checkpoint)['success'])
    return {'matched': distance <= checkpoint['success_threshold'], 'distance': distance,
            'threshold': checkpoint['success_threshold'], 'method': '10x7-box-rgb-white-contrast-normalized-l1-v1'}
