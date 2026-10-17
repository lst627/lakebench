import copy
from datetime import datetime
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import Mock, patch
import zlib

import httpx2

from lakebench.calibration_smoke import SmokeTransport
from lakebench.collection import approved_contract, collection_pools, device_window_open, verify_environment
from lakebench.core import feedback_request_payload, request_messages
from lakebench.protocol import TrialContract, validate_manifest
from lakebench.retrying import RequestAccounting
from lakebench.spending import BudgetExceeded, SpendLedger


ROOT = Path(__file__).resolve().parents[1]


class CollectionTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.manifest = json.loads((ROOT / 'experiments/lake-arles-c2-1000.json').read_text())
        self.protocol = self.root / 'protocol.json'
        self.protocol.write_text(json.dumps(self.manifest))
        self.approval = self.root / 'approval.json'
        self.approval.write_text(json.dumps({'approved': True, 'batch_id': self.manifest['id'],
            'protocol_sha256': hashlib.sha256(self.protocol.read_bytes()).hexdigest(),
            'per_run_cap_usd': 100, 'run_count': 4, 'ledger_path': str(self.root / 'ledger.sqlite')}))
        self.contract = approved_contract(self.protocol, self.approval, self.manifest['models'][0]['id'], 'the-lake')
        pools = {name: amount / 1_000_000_000 for name, amount in collection_pools(self.manifest).items()}
        self.ledger = SpendLedger.create(self.root / 'ledger.sqlite', self.contract.sha256, 400, pools)
        self.accounting = RequestAccounting(self.ledger, self.contract.pool, '.2', request_timeout=600)

    def payload(self):
        def chunk(kind, contents):
            return struct.pack('>I', len(contents)) + kind + contents + struct.pack('>I', zlib.crc32(kind + contents))
        image = (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 800, 480, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(bytes(801 * 480))) + chunk(b'IEND', b''))
        messages = request_messages(image, {'width': 800, 'height': 480}, [], '', 'notes',
            {'actions_used': 0, 'actions_remaining': 1000}, explicit_action_schema=True)
        runtime = self.contract.args('unused')
        return feedback_request_payload(runtime.model, messages, runtime.max_output_tokens, runtime.effort, runtime.provider_only)

    def test_exact_four_cells_compile_and_keep_one_thousand_steps(self):
        pools = collection_pools(self.manifest)
        self.assertEqual(len(pools), 4)
        self.assertEqual(sum(pools.values()), 400_000_000_000)
        for model in self.manifest['models']:
            for game in self.manifest['games']:
                contract = approved_contract(self.protocol, self.approval, model['id'], game['id'])
                accounting = RequestAccounting(self.ledger, contract.pool, '.2', request_timeout=600)
                contract.validate_runtime(contract.args('unused'), accounting)
                self.assertEqual(contract.args('unused').steps, 1000)
                self.assertEqual(contract.args('unused').estimated_cost_budget, 100)

    def test_no_separate_smoke_or_retry_funds(self):
        with self.assertRaises(ValueError):
            TrialContract.compile(self.protocol, self.contract.model_id, 'the-lake', phase='smoke')
        changed = copy.deepcopy(self.manifest)
        changed['spending_proposal_not_approval']['retry_reserve_usd'] = 1
        with self.assertRaises(ValueError):
            validate_manifest(changed)

    def test_scope_and_provider_changes_are_rejected(self):
        changed = copy.deepcopy(self.manifest)
        changed['models'][0]['provider_only'] = 'deepinfra/bf16'
        with self.assertRaises(PermissionError):
            collection_pools(changed)
        with self.assertRaises(ValueError):
            approved_contract(self.protocol, self.approval, self.contract.model_id, 'the-mill')

    def test_protocol_or_approval_drift_is_rejected(self):
        self.approval.write_text(self.approval.read_text() + '\n')
        with self.assertRaises(PermissionError):
            self.contract.check_approval()
        self.protocol.write_text(self.protocol.read_text() + '\n')
        with self.assertRaises(ValueError):
            self.contract.args('unused')

    def test_one_cell_cannot_borrow_another_cells_allowance(self):
        self.ledger.reserve(self.contract.pool, 'fixture:0', 0, 'a' * 64, 100)
        with self.assertRaises(BudgetExceeded):
            self.ledger.reserve(self.contract.pool, 'fixture:1', 0, 'b' * 64, '.2')
        other_pool = next(pool for pool in collection_pools(self.manifest) if pool != self.contract.pool)
        self.ledger.reserve(other_pool, 'fixture:0', 0, 'c' * 64, '.2')

    def test_dispatch_needs_a_matching_reservation_and_cannot_repeat(self):
        handler = Mock(return_value=httpx2.Response(200, json={}))
        transport = SmokeTransport(self.contract, self.accounting, httpx2.MockTransport(handler))
        payload = self.payload()
        wire = copy.deepcopy(payload)
        wire.update(wire.pop('extra_body'))
        request = httpx2.Request('POST', 'https://openrouter.ai/api/v1/responses', json=wire)
        with patch('lakebench.collection.device_window_open', return_value=True):
            with self.assertRaises(PermissionError):
                transport.handle_request(request)
            handler.assert_not_called()
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
            self.ledger.reserve(self.contract.pool, 'fixture:0', 0, digest, '.2')
            transport.handle_request(request)
            with self.assertRaises(PermissionError):
                transport.handle_request(request)
            handler.assert_called_once()

    def test_device_shutdown_window_is_enforced(self):
        for hour, minute, expected in ((0, 39, True), (0, 40, False), (1, 0, False), (9, 59, False), (10, 0, True), (23, 59, True)):
            self.assertEqual(device_window_open(datetime(2026, 10, 15, hour, minute)), expected)
        with patch('lakebench.collection.device_window_open', return_value=False):
            with self.assertRaises(InterruptedError):
                self.contract.validate_dispatch(self.accounting)

    def test_initial_build_and_fresh_environment_are_required(self):
        output = self.root / 'cell'
        folder = output / 'run'
        folder.mkdir(parents=True)
        game = self.manifest['games'][0]
        environment = {'url': game['url'], 'setup': 'launch-console', 'fresh_context': True,
            'resumed_from': None, 'browser_version': '153.0.8010.12',
            'game_resources': [{'status': 200, 'sha256': game['swf_sha256']}]}
        (folder / 'environment.json').write_text(json.dumps(environment))
        (folder / 'initial.png').write_bytes(b'fixture-only-not-game-evidence')
        verify_environment(output, self.contract)
        self.assertTrue((folder / 'start-review.json').exists())
        environment['fresh_context'] = False
        (folder / 'environment.json').write_text(json.dumps(environment))
        with self.assertRaises(PermissionError):
            verify_environment(output, self.contract)


if __name__ == '__main__':
    unittest.main()
