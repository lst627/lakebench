"""Persist returned SDK responses before settlement or game input."""
import hashlib
import json
import os


def record_returned_response(folder, step, request_id, payload, response):
    if type(step) is not int or step < 0:
        raise ValueError('Invalid journal step')
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False)
    record = {'schema_version':1, 'phase':'returned_before_execution', 'request_id':request_id,
        'request_sha256':hashlib.sha256(canonical.encode()).hexdigest(),
        'response':response.model_dump(mode='json')}
    path = folder / f'{step:04d}-returned-response.json'
    with path.open('x') as output:
        json.dump(record, output, indent=2, allow_nan=False)
        output.write('\n')
        output.flush()
        os.fsync(output.fileno())
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
