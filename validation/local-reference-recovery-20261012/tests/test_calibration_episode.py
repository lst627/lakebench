import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import httpx2

from lakebench.__main__ import run
from lakebench.calibration import CalibrationContract
from lakebench.config import create_client
from lakebench.core import EFFICIENCY_INSTRUCTION
from lakebench.protocol import validate_manifest
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger, money_units


ROOT = Path(__file__).resolve().parents[1]


class CalibrationEpisodeTests(unittest.TestCase):
    def test_c1_smoke_uses_bound_settings_and_counts_invalid_wait_and_terminal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            proposal = json.loads((ROOT / 'experiments/calibration-c1-proposal.json').read_text())
            proposal['games'][0]['url'] = (ROOT / 'tests/fixture.html').as_uri()
            path = root / 'offline-c1.json'
            path.write_text(json.dumps(proposal))
            smoke = proposal['smoke']
            contract = CalibrationContract.compile(path, smoke['model'], smoke['game'], 'smoke')
            pools = {name:amount / 1_000_000_000 for name, amount in validate_manifest(contract.manifest()).items()}
            ledger = SpendLedger.create(root / 'ledger.sqlite', contract.sha256, 20, pools)
            accounting = RequestAccounting(ledger, contract.pool, '.2')
            accounting.sleep = Mock()
            args = contract.args(root / 'runs')
            captured = []

            def handler(request):
                captured.append(json.loads(request.content))
                attempt = len(captured)
                if attempt == 1:
                    return httpx2.Response(502, json={'error':{'message':'offline fixture outage', 'code':502}})
                if attempt > 4:
                    raise AssertionError('Unexpected request after terminal decision')
                action = {'kind':{2:'click', 3:'wait', 4:'done'}[attempt],
                    'x':None, 'y':None, 'end_x':None, 'end_y':None, 'key':None,
                    'milliseconds':0, 'note':'offline fixture', 'memory':'fixture notes'}
                return httpx2.Response(200, json={'id':f'fixture-{attempt}', 'object':'response',
                    'created_at':0, 'status':'completed', 'model':args.model,
                    'output':[{'id':f'message-{attempt}', 'type':'message', 'role':'assistant', 'status':'completed',
                        'content':[{'type':'output_text', 'text':json.dumps(action), 'annotations':[]}]}],
                    'usage':{'input_tokens':5, 'output_tokens':2, 'total_tokens':7, 'cost':.03}})

            with patch.dict(os.environ, {'OPENROUTER_API_KEY':'offline-only'}), \
                    patch('builtins.input', return_value='ready'), \
                    patch.object(httpx2.HTTPTransport, 'handle_request', side_effect=AssertionError('Live network forbidden')):
                with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                    with patch('lakebench.__main__.create_client', return_value=client):
                        receipt = run(args, accounting=accounting, contract=contract)

            folder = Path(receipt.source)
            summary = json.loads((folder / 'summary.json').read_text())
            self.assertEqual((summary['decisions_received'], summary['actions_executed'], summary['invalid_actions']), (3, 1, 1))
            self.assertEqual(summary['status'], 'completion_claim_unverified')
            self.assertEqual(summary['total_tokens'], 21)
            self.assertAlmostEqual(summary['estimated_cost_usd'], .09)
            self.assertEqual(len(captured), 4)
            self.assertEqual(captured[0], captured[1])
            self.assertEqual(json.loads((folder / 'protocol-contract.json').read_text()), contract.metadata())
            config = json.loads((folder / 'config.json').read_text())
            self.assertIsNone(config['token_budget'])
            self.assertEqual((config['steps'], config['setup_target']), (25, 'first-scene'))
            for body, used in zip(captured, (0, 0, 1, 2)):
                state = json.loads(body['input'][1]['content'][0]['text'])
                self.assertEqual((state['actions_used'], state['actions_remaining']), (used, 25 - used))
                self.assertIn(EFFICIENCY_INSTRUCTION, body['input'][0]['content'])
                self.assertEqual(body['provider']['only'], [args.provider_only])
                self.assertFalse(body['provider']['allow_fallbacks'])
                self.assertEqual(body['max_output_tokens'], 16384)
            accounting.sleep.assert_called_once_with(5)
            snapshot = ledger.snapshot()
            self.assertEqual(len(snapshot['attempts']), 4)
            self.assertEqual(snapshot['held_nano_usd'], money_units('.2'))
            self.assertEqual(snapshot['settled_nano_usd'], money_units('.09'))
