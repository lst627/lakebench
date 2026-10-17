"""Create a pixel-verified lossless transport copy without changing source evidence."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from io import BytesIO
import json
from pathlib import Path

from PIL import Image


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode_image(arguments):
    source, target = arguments
    data = source.read_bytes()
    original = Image.open(BytesIO(data)).convert('RGBA')
    buffer = BytesIO()
    original.save(buffer, format='WEBP', lossless=True, exact=True, method=0)
    encoded = buffer.getvalue()
    decoded = Image.open(BytesIO(encoded)).convert('RGBA')
    if decoded.size != original.size or decoded.tobytes() != original.tobytes():
        raise ValueError('Lossless pixel verification failed for ' + source.name)
    identity = digest(encoded)
    destination = target / (identity + '.webp')
    if not destination.exists():
        destination.write_bytes(encoded)
    return digest(data), {'sha256': identity, 'asset': 'assets/' + destination.name,
                          'encoding': 'webp_lossless_rgba_verified_v1',
                          'width': original.width, 'height': original.height,
                          'source_png_sha256': digest(data), 'source_bytes': len(data),
                          'transport_bytes': len(encoded)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    options = parser.parse_args()
    options.output.mkdir(mode=0o700)
    for name in ('assets', 'packets', 'reviews'):
        (options.output / name).mkdir(mode=0o700)
    manifest = json.loads((options.source / 'manifest.json').read_text())
    (options.output / 'judge-spec.json').write_bytes((options.source / 'judge-spec.json').read_bytes())
    sources = sorted((options.source / 'assets').glob('*.png'))
    with ThreadPoolExecutor(max_workers=4) as executor:
        mapping = dict(executor.map(encode_image, [(source, options.output / 'assets') for source in sources]))
    for item in manifest['packets']:
        packet = json.loads((options.source / 'packets' / (item['packet_id'] + '.json')).read_text())
        for frame in packet['frames']:
            transformed = mapping[frame['sha256']]
            frame.update({key: value for key, value in transformed.items()
                          if key not in ('source_bytes', 'transport_bytes')})
        item['sha256'] = digest(json.dumps(packet, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())
        (options.output / 'packets' / (item['packet_id'] + '.json')).write_text(json.dumps(packet, indent=2) + '\n')
    manifest['lossless_transport'] = {
        'method': 'webp_lossless_rgba_verified_v1', 'verified_images': len(mapping),
        'source_bundle_sha256': digest((options.source / 'manifest.json').read_bytes()),
        'source_bytes': sum(item['source_bytes'] for item in mapping.values()),
        'transport_bytes_before_deduplication': sum(item['transport_bytes'] for item in mapping.values())}
    (options.output / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    print(json.dumps(manifest['lossless_transport']), flush=True)


if __name__ == '__main__':
    main()
