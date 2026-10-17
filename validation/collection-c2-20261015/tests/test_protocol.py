import base64
import copy
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch
import zlib

import httpx2

from lakebench.__main__ import run
from lakebench.config import create_client
from lakebench.core import feedback_request_payload, request_messages
from lakebench.episode_recovery import prepare_recovery
from lakebench.protocol import TrialContract, validate_manifest
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger


ROOT = Path(__file__).resolve().parents[1]


def screenshot():
    def chunk(kind, data):
        return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 800, 480, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(801 * 480))) + chunk(b'IEND', b''))


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.draft = json.loads((ROOT / 'experiments/efficiency-v4-draft.json').read_text())
        self.path = self.root / 'protocol.json'
        self.save()

    def save(self):
        self.path.write_text(json.dumps(self.draft))

    def contract(self, phase='primary'):
        return TrialContract.compile(self.path, self.draft['models'][0]['id'], self.draft['games'][0]['id'], phase)

    def accounting(self, contract):
        pools = {name: value / 1_000_000_000 for name, value in validate_manifest(self.draft).items()}
        ledger = SpendLedger.create(self.root / 'ledger.sqlite', contract.sha256,
                                    self.draft['spending_proposal_not_approval']['total_cap_usd'], pools)
        return RequestAccounting(ledger, contract.pool, '.2')

    def payload(self, contract, used=0):
        args = contract.args('unused')
        messages = request_messages(screenshot(), dict(zip(('x', 'y', 'width', 'height'), args.crop)), [], '', args.condition,
                                    {'actions_used': used, 'actions_remaining': args.steps - used},
                                    explicit_action_schema=args.explicit_action_schema)
        return feedback_request_payload(args.model, messages, args.max_output_tokens, args.effort, args.provider_only)

    def test_actual_matrix_compiles_without_legacy_defaults(self):
        pools = validate_manifest(self.draft)
        self.assertEqual(sum(pools.values()), 220_000_000_000)
        cells = []
        for model in self.draft['models']:
            for game in self.draft['games']:
                contract = TrialContract.compile(self.path, model['id'], game['id'])
                args = contract.args('runs')
                self.assertTrue(args.efficient)
                self.assertEqual((args.steps, args.max_output_tokens, args.api_timeout), (1000, 16384, 600))
                self.assertIsNone(args.token_budget)
                self.assertEqual(args.url, game['url'])
                self.assertEqual(args.provider_only, model['provider_only'])
                self.assertTrue(args.setup_console)
                self.assertFalse(args.skip_setup)
                self.assertEqual(args.setup_target, 'first-scene')
                cells.append(contract.pool)
        self.assertEqual(len(set(cells)), 12)
        smoke = self.contract('smoke').args('runs')
        self.assertEqual((smoke.steps, smoke.estimated_cost_budget), (25, 1))

    def test_each_compiled_cell_matches_actual_sdk_wire(self):
        for model in self.draft['models']:
            for game in self.draft['games']:
                contract = TrialContract.compile(self.path, model['id'], game['id'])
                captured = []

                def handler(request):
                    self.assertEqual(str(request.url), 'https://openrouter.ai/api/v1/responses')
                    self.assertEqual(request.method, 'POST')
                    captured.append(json.loads(request.content))
                    return httpx2.Response(200, json={'id': 'fixture', 'object': 'response', 'created_at': 0,
                        'status': 'completed', 'model': model['id'], 'output': []})

                payload = self.payload(contract, 999)
                contract.validate_request(payload, 999, 1)
                with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}):
                    with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                        client.responses.create(**payload)
                body = captured[0]
                self.assertEqual(body['input'], payload['input'])
                self.assertEqual(body['provider'], payload['extra_body']['provider'])
                self.assertEqual(body['model'], model['id'])
                self.assertEqual(body['reasoning'], {'effort': model['effort']})
                self.assertFalse(body['store'])
                self.assertEqual(body['max_output_tokens'], 16384)
                self.assertEqual(base64.b64decode(body['input'][1]['content'][1]['image_url'].split(',')[1]), screenshot())

    def test_missing_settings_unknown_fields_and_changed_file_are_rejected(self):
        contract = self.contract()
        self.path.write_text(self.path.read_text() + '\n')
        with self.assertRaisesRegex(ValueError, 'changed after compilation'):
            contract.args('runs')
        self.save()
        for mutation in ('missing', 'unknown', 'efficient'):
            changed = copy.deepcopy(self.draft)
            if mutation == 'missing':
                del changed['player']['token_budget_per_trial']
            elif mutation == 'unknown':
                changed['player']['temperature'] = .1
            else:
                changed['player']['efficient'] = False
            with self.assertRaises(ValueError):
                validate_manifest(changed)

    def test_undeclared_cells_and_duplicate_json_keys_are_rejected(self):
        with self.assertRaises(ValueError):
            TrialContract.compile(self.path, 'latest', self.draft['games'][0]['id'])
        with self.assertRaises(ValueError):
            TrialContract.compile(self.path, self.draft['models'][2]['id'], self.draft['games'][0]['id'], 'smoke')
        self.path.write_text('{"schema_version":1,"schema_version":2}')
        with self.assertRaisesRegex(ValueError, 'Duplicate protocol key'):
            self.contract()

    def test_runtime_drift_stops_before_client_creation(self):
        contract = self.contract()
        accounting = self.accounting(contract)
        args = contract.args(self.root / 'runs')
        args.efficient = False
        with patch('lakebench.__main__.create_client') as client, self.assertRaisesRegex(ValueError, 'Runtime arguments'):
            run(args, accounting=accounting, contract=contract)
        client.assert_not_called()
        self.assertEqual(accounting.ledger.snapshot()['attempts'], [])

    def test_request_guard_rejects_prompt_provider_schema_and_counter_drift(self):
        contract = self.contract()
        original = self.payload(contract)
        altered = []
        for key, value in [('model', 'other-model'), ('max_output_tokens', 1), ('store', True)]:
            altered.append(original | {key: value})
        prompt = copy.deepcopy(original)
        prompt['input'][0]['content'] = 'Complete the game.'
        altered.append(prompt)
        provider = copy.deepcopy(original)
        provider['extra_body']['provider']['allow_fallbacks'] = True
        altered.append(provider)
        schema = copy.deepcopy(original)
        schema['text']['format']['strict'] = False
        altered.append(schema)
        counter = copy.deepcopy(original)
        state = json.loads(counter['input'][1]['content'][0]['text'])
        state['actions_used'] = True
        counter['input'][1]['content'][0]['text'] = json.dumps(state)
        altered.append(counter)
        for payload in altered:
            with self.assertRaises(ValueError):
                contract.validate_request(payload, 0, 1000)

    def test_compiled_episode_uses_bound_settings_and_no_token_default(self):
        self.draft['games'][0]['url'] = (ROOT / 'tests/fixture.html').as_uri()
        self.save()
        contract = self.contract('smoke')
        accounting = self.accounting(contract)
        args = contract.args(self.root / 'runs')
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            action = {'kind': 'done', 'x': None, 'y': None, 'end_x': None, 'end_y': None, 'key': None,
                      'milliseconds': 0, 'note': 'fixture claim, not verified completion', 'memory': ''}
            return httpx2.Response(200, json={'id': 'fixture', 'object': 'response', 'created_at': 0,
                'status': 'completed', 'model': args.model,
                'output': [{'id': 'message', 'type': 'message', 'role': 'assistant', 'status': 'completed',
                            'content': [{'type': 'output_text', 'text': json.dumps(action), 'annotations': []}]}],
                'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2, 'cost': .001}})

        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}), patch('builtins.input', return_value='ready'):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch('lakebench.__main__.create_client', return_value=client):
                    receipt = run(args, accounting=accounting, contract=contract)
        folder = Path(receipt.source)
        self.assertEqual(len(captured), 1)
        self.assertEqual(json.loads((folder / 'protocol-contract.json').read_text())['protocol_sha256'], contract.sha256)
        self.assertIsNone(json.loads((folder / 'config.json').read_text())['token_budget'])
        self.assertEqual(json.loads((folder / 'summary.json').read_text())['decisions_received'], 1)

    def test_wrong_funding_or_timeout_is_rejected(self):
        contract = self.contract()
        pools = {name: value / 1_000_000_000 for name, value in validate_manifest(self.draft).items()}
        wrong = SpendLedger.create(self.root / 'wrong.sqlite', contract.sha256, 221, pools)
        with self.assertRaisesRegex(ValueError, 'Ledger funding'):
            contract.validate_runtime(contract.args('runs'), RequestAccounting(wrong, contract.pool, '.2'))
        accounting = self.accounting(contract)
        accounting.request_timeout = 601
        with self.assertRaisesRegex(ValueError, 'timeout differs'):
            contract.validate_runtime(contract.args('runs'), accounting)

    def test_payload_drift_in_episode_is_rejected_before_dispatch_or_reservation(self):
        self.draft['games'][0]['url'] = (ROOT / 'tests/fixture.html').as_uri()
        self.save()
        contract = self.contract('smoke')
        accounting = self.accounting(contract)
        args = contract.args(self.root / 'runs')
        handler = Mock()

        def corrupted_payload(*parameters, **keywords):
            payload = feedback_request_payload(*parameters, **keywords)
            payload['input'][0]['content'] = 'Complete the game.'
            return payload

        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}), patch('builtins.input', return_value='ready'):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch('lakebench.__main__.create_client', return_value=client), \
                        patch('lakebench.core.feedback_request_payload', side_effect=corrupted_payload), \
                        self.assertRaisesRegex(ValueError, 'Actual request differs'):
                    run(args, accounting=accounting, contract=contract)
        handler.assert_not_called()
        self.assertEqual(accounting.ledger.snapshot()['attempts'], [])

    def test_protocol_binding_and_disabled_token_cutoff_survive_resume(self):
        self.draft['games'][0]['url'] = (ROOT / 'tests/fixture.html').as_uri()
        self.save()
        contract = self.contract('smoke')
        accounting = self.accounting(contract)
        args = contract.args(self.root / 'runs')
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            action = {'kind': 'wait' if len(captured) == 1 else 'done', 'x': None, 'y': None, 'end_x': None,
                      'end_y': None, 'key': None, 'milliseconds': 0, 'note': 'offline', 'memory': ''}
            return httpx2.Response(200, json={'id': f'fixture-{len(captured)}', 'object': 'response', 'created_at': 0,
                'status': 'completed', 'model': args.model,
                'output': [{'id': 'message', 'type': 'message', 'role': 'assistant', 'status': 'completed',
                            'content': [{'type': 'output_text', 'text': json.dumps(action), 'annotations': []}]}],
                'usage': {'input_tokens': 1, 'output_tokens': 1, 'total_tokens': 2, 'cost': .001}})

        message_calls = []

        def interrupt_before_second_request(*parameters, **keywords):
            message_calls.append(True)
            if len(message_calls) == 2:
                raise KeyboardInterrupt
            return request_messages(*parameters, **keywords)

        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}), patch('builtins.input', return_value='ready'):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch('lakebench.__main__.create_client', return_value=client), \
                        patch('lakebench.__main__.request_messages', side_effect=interrupt_before_second_request):
                    receipt = run(args, accounting=accounting, contract=contract)
        permit = prepare_recovery(receipt, accounting)
        resumed_args = permit.args(self.root / 'runs')
        self.assertIsNone(resumed_args.token_budget)
        self.assertEqual(resumed_args.steps, 24)
        with self.assertRaisesRegex(ValueError, 'original trial contract'):
            run(resumed_args, accounting=accounting, recovery_permit=permit)
        with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}), patch('builtins.input', return_value='continue'):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch('lakebench.__main__.create_client', return_value=client):
                    resumed = run(resumed_args, accounting=accounting, recovery_permit=permit, contract=contract)
        self.assertEqual(len(captured), 2)
        state = json.loads(captured[1]['input'][1]['content'][0]['text'])
        self.assertEqual((state['actions_used'], state['actions_remaining']), (1, 24))
        summary = json.loads((Path(resumed.source) / 'summary.json').read_text())
        self.assertEqual(summary['cumulative']['total_tokens'], 4)
