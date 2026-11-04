"""Losslessly re-encode bundle frames as WebP so judge requests fit size limits.

The source pixels are unchanged — only the transport encoding. Every conversion
is verified by decoding and comparing bytes before the frame is accepted.
"""
import hashlib
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

from PIL import Image


def _encode_one(item):
    source, target_dir = item
    data = source.read_bytes()
    original = Image.open(BytesIO(data)).convert('RGBA')
    buffer = BytesIO()
    original.save(buffer, format='WEBP', lossless=True, exact=True, method=0)
    encoded = buffer.getvalue()
    decoded = Image.open(BytesIO(encoded)).convert('RGBA')
    if decoded.size != original.size or decoded.tobytes() != original.tobytes():
        raise ValueError(f'lossless verification failed for {source.name}')
    identity = hashlib.sha256(encoded).hexdigest()
    destination = target_dir / (identity + '.webp')
    if not destination.exists():
        destination.write_bytes(encoded)
    return hashlib.sha256(data).hexdigest(), {
        'sha256': identity, 'asset': 'assets/' + destination.name,
        'encoding': 'webp_lossless_rgba_verified_v1',
        'width': original.width, 'height': original.height,
        'source_png_sha256': hashlib.sha256(data).hexdigest()}


def convert(source, output):
    source, output = Path(source), Path(output)
    out = output.resolve()
    out.mkdir(parents=True, mode=0o700)
    for name in ('assets', 'packets', 'reviews'):
        (out / name).mkdir(mode=0o700)
    manifest = (source / 'manifest.json').read_text()
    (out / 'manifest.json').write_text(manifest)
    (out / 'judge-spec.json').write_bytes((source / 'judge-spec.json').read_bytes())

    import json
    bundle = json.loads(manifest)
    assets = sorted((source / 'assets').glob('*.png'))
    with ThreadPoolExecutor(max_workers=4) as pool:
        mapping = dict(pool.map(_encode_one, [(a, out / 'assets') for a in assets]))
    for item in bundle['packets']:
        packet_path = source / 'packets' / (item['packet_id'] + '.json')
        packet = json.loads(packet_path.read_text())
        for frame in packet['frames']:
            frame.update(mapping[frame['sha256']])
        item['sha256'] = hashlib.sha256(
            json.dumps(packet, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
        (out / 'packets' / (item['packet_id'] + '.json')).write_text(json.dumps(packet, indent=2) + '\n')
    (out / 'manifest.json').write_text(json.dumps(bundle, indent=2) + '\n')
    return {'images': len(mapping), 'packets': len(bundle['packets'])}
