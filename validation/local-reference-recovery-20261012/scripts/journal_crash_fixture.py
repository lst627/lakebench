"""Kill a mock-response worker after settlement and verify persisted evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import struct
import subprocess
import sys
from unittest.mock import patch
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx2

from lakebench.config import create_client
from lakebench.core import feedback_request_payload, request_messages
from lakebench.journaling import record_returned_response
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger, money_units


def fixture_png():
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!IIBBBBB', 1, 1, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(b'\x00\x00')) + chunk(b'IEND', b''))


def child(output):
    import time

    output.mkdir(parents=True, exist_ok=False)
    ledger = SpendLedger.create(output / 'ledger.sqlite', 'a' * 64, 1, {'fixture':1})
    accounting = RequestAccounting(ledger, 'fixture', '.2')
    messages = request_messages(fixture_png(), {'width':1, 'height':1}, [], '', 'notes',
        {'actions_used':0, 'actions_remaining':2}, explicit_action_schema=True)
    payload = feedback_request_payload('offline/fixture', messages, 128, 'low', 'offline-provider')
    action = {'kind':'wait', 'x':None, 'y':None, 'end_x':None, 'end_y':None,
              'key':None, 'milliseconds':0, 'note':'offline fixture', 'memory':''}

    def handler(request):
        wire = json.loads(request.content)
        if wire['model'] != 'offline/fixture' or wire['provider']['allow_fallbacks']:
            raise AssertionError('Unexpected fixture request')
        return httpx2.Response(200, json={'id':'resp_crash_fixture', 'object':'response', 'created_at':0,
            'status':'completed', 'model':'offline/fixture',
            'output':[{'id':'message_fixture', 'type':'message', 'role':'assistant', 'status':'completed',
                'content':[{'type':'output_text', 'text':json.dumps(action), 'annotations':[]}]}],
            'usage':{'input_tokens':5, 'output_tokens':2, 'total_tokens':7, 'cost':.03}})

    with patch.dict(os.environ, {'OPENROUTER_API_KEY':'offline-only'}), \
            patch.object(httpx2.HTTPTransport, 'handle_request', side_effect=AssertionError('Live network forbidden')):
        with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
            response = accounting.request(client, payload, 'crash-fixture:0', time.monotonic() + 20,
                on_response=lambda returned: record_returned_response(output, 0, 'crash-fixture:0', payload, returned))
            if response.id != 'resp_crash_fixture':
                raise AssertionError('Unexpected response identity')
            os.kill(os.getpid(), signal.SIGKILL)


def run_fixture(output):
    output = Path(output).resolve()
    if output.exists():
        raise ValueError('Preserve existing fixture output; use a new diagnostic path')
    process = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--child', '--output', str(output)],
        cwd=ROOT, capture_output=True, text=True, timeout=30)
    if process.returncode != -signal.SIGKILL:
        raise RuntimeError(f'Fixture child did not end with expected SIGKILL: {process.returncode}; {process.stderr[-1500:]}')
    journal_path = output / '0000-returned-response.json'
    journal = json.loads(journal_path.read_text())
    ledger = SpendLedger(output / 'ledger.sqlite', 'a' * 64).snapshot()
    attempt = ledger['attempts'][0]
    passed = (len(ledger['attempts']) == 1 and journal['request_id'] == attempt['request_id']
        and journal['request_sha256'] == attempt['request_sha256']
        and journal['response']['id'] == attempt['evidence'] == 'resp_crash_fixture'
        and journal['response']['usage']['total_tokens'] == 7
        and attempt['actual'] == money_units('.03') and ledger['held_nano_usd'] == 0)
    report = {'passed':passed, 'scope':'Response-journal persistence after one child SIGKILL; not browser-state recovery',
        'live_model_calls':0, 'mock_sdk_responses':1, 'child_returncode':process.returncode,
        'journal_sha256':hashlib.sha256(journal_path.read_bytes()).hexdigest(),
        'request_sha256':journal['request_sha256'], 'simulated_total_tokens':7,
        'simulated_cost_nano_usd':attempt['actual'], 'normalized_response_log_present':(output / 'responses.jsonl').exists()}
    (output / 'crash-fixture-result.json').write_text(json.dumps(report, indent=2) + '\n')
    if not passed:
        raise AssertionError('Hard-kill fixture evidence mismatch')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--child', action='store_true')
    args = parser.parse_args()
    if args.child:
        child(args.output)
    else:
        print(json.dumps(run_fixture(args.output), indent=2))


if __name__ == '__main__':
    main()
