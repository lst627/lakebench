"""Losslessly re-encode bundle frames as WebP so judge requests fit size limits.

The source pixels are unchanged — only the transport encoding. Every conversion
is verified by decoding and comparing bytes before the frame is accepted.
"""
import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path

from PIL import Image

from .judge_evidence import canonical, safe_file


def validate_transport_bundle(output, manifest_path=None):
    """Verify every declared packet and WebP asset before paid judging/resume."""
    output = Path(output).resolve()
    manifest_path = Path(manifest_path or output / 'manifest.json')
    if not manifest_path.is_file():
        raise ValueError(f'{output}: missing completed transport manifest')
    manifest = json.loads(manifest_path.read_text())
    packets = manifest.get('packets')
    if not isinstance(packets, list) or not packets:
        raise ValueError(f'{output}: empty or invalid transport packet list')
    packet_ids = [item.get('packet_id') for item in packets]
    if any(not isinstance(pid, str) or not pid or Path(pid).name != pid for pid in packet_ids):
        raise ValueError(f'{output}: invalid packet ID')
    if len(set(packet_ids)) != len(packet_ids):
        raise ValueError(f'{output}: duplicate packet ID')
    expected_packets = {f'{pid}.json' for pid in packet_ids}
    if {p.name for p in (output / 'packets').glob('*.json')} != expected_packets:
        raise ValueError(f'{output}: incomplete transport packet directory')
    spec = json.loads(safe_file(output, 'judge-spec.json').read_text())
    if hashlib.sha256(canonical(spec)).hexdigest() != manifest.get('spec_sha256'):
        raise ValueError(f'{output}: judge specification digest mismatch')
    checked_assets = {}
    for item in packets:
        pid = item['packet_id']
        packet = json.loads(safe_file(output, f'packets/{pid}.json').read_text())
        if hashlib.sha256(canonical(packet)).hexdigest() != item.get('sha256'):
            raise ValueError(f'{output}: packet {pid} digest mismatch')
        if packet.get('spec_sha256') != manifest['spec_sha256']:
            raise ValueError(f'{output}: packet {pid} spec mismatch')
        frames = packet.get('frames')
        if not isinstance(frames, list) or not frames:
            raise ValueError(f'{output}: packet {pid} has no frames')
        for frame in frames:
            asset = frame.get('asset')
            if (not isinstance(asset, str) or not asset.startswith('assets/')
                    or not asset.endswith('.webp')
                    or frame.get('encoding') != 'webp_lossless_rgba_verified_v1'):
                raise ValueError(f'{output}: packet {pid} has non-WebP frame')
            expected_hash = frame.get('sha256')
            if not isinstance(expected_hash, str) or len(expected_hash) != 64:
                raise ValueError(f'{output}: packet {pid} has invalid asset digest')
            source_hash = frame.get('source_png_sha256')
            if not isinstance(source_hash, str) or len(source_hash) != 64:
                raise ValueError(f'{output}: packet {pid} lacks source PNG provenance')
            if any(type(frame.get(key)) is not int or frame[key] <= 0 for key in ('width', 'height')):
                raise ValueError(f'{output}: packet {pid} has invalid image dimensions')
            if asset not in checked_assets:
                checked_assets[asset] = hashlib.sha256(safe_file(output, asset).read_bytes()).hexdigest()
            if checked_assets[asset] != expected_hash:
                raise ValueError(f'{output}: packet {pid} asset digest mismatch')
    return {'packets': len(packets), 'assets': len(checked_assets)}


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
    (out / 'judge-spec.json').write_bytes((source / 'judge-spec.json').read_bytes())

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
    pending = out / 'manifest.pending.json'
    pending.write_text(json.dumps(bundle, indent=2) + '\n')
    validate_transport_bundle(out, pending)
    os.replace(pending, out / 'manifest.json')
    return {'images': len(mapping), 'packets': len(bundle['packets'])}
