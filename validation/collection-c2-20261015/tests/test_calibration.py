import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lakebench.__main__ import run
from lakebench.calibration import CalibrationContract, calibration_args
from lakebench.protocol import validate_manifest
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger


class CalibrationTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'proposal.json'
        self.proposal = json.loads((Path(__file__).resolve().parents[1] /
            'experiments/calibration-c1-proposal.json').read_text())
        self.path.write_text(json.dumps(self.proposal))

    def compile(self, **kwargs):
        return calibration_args(self.path, self.proposal['models'][0]['id'],
                                self.proposal['games'][0]['id'], 'unused', **kwargs)

    def contract(self, phase='primary'):
        return CalibrationContract.compile(self.path, self.proposal['models'][0]['id'],
                                           self.proposal['games'][0]['id'], phase)

    def test_bound_contract_matches_adapter_for_all_cells_and_smoke(self):
        for model in self.proposal['models']:
            for game in self.proposal['games']:
                contract = CalibrationContract.compile(self.path, model['id'], game['id'])
                self.assertEqual(vars(contract.args('unused')),
                    vars(calibration_args(self.path, model['id'], game['id'], 'unused')))
                self.assertEqual(contract.metadata()['stage'], 'cheap_model_calibration')
                self.assertFalse(contract.metadata()['paid_execution_authorized'])
        self.assertEqual(vars(self.contract('smoke').args('unused')), vars(self.compile(smoke=True)))

    def test_contract_checks_existing_accounting_and_runtime_before_client_creation(self):
        contract = self.contract('smoke')
        pools = {name:amount / 1_000_000_000 for name, amount in validate_manifest(contract.manifest()).items()}
        self.assertEqual(sum(pools.values()), 20)
        ledger = SpendLedger.create(Path(self.directory.name) / 'ledger.sqlite', contract.sha256, 20, pools)
        accounting = RequestAccounting(ledger, contract.pool, '.2')
        args = contract.args('unused')
        contract.validate_runtime(args, accounting)
        args.token_budget = 100000
        with patch('lakebench.__main__.create_client') as client, self.assertRaisesRegex(ValueError, 'Runtime arguments'):
            run(args, accounting=accounting, contract=contract)
        client.assert_not_called()
        self.assertEqual(ledger.snapshot()['attempts'], [])
        with self.assertRaisesRegex(ValueError, 'matching protocol-bound'):
            contract.validate_runtime(contract.args('unused'), None)
        accounting.request_timeout = 1
        with self.assertRaisesRegex(ValueError, 'timeout differs'):
            contract.validate_runtime(contract.args('unused'), accounting)

    def test_contract_source_drift_is_rejected(self):
        contract = self.contract()
        self.path.write_text(self.path.read_text() + '\n')
        with self.assertRaisesRegex(ValueError, 'changed after compilation'):
            contract.args('unused')

    def test_contract_rejects_undeclared_matrix_funding_and_retries(self):
        mutations = [('matrix', 'trials', 7), ('matrix', 'repetitions', 2),
            ('development_spending_only', 'total_cap_usd', 21),
            ('recovery', 'transport_retries_per_unreturned_decision', 3)]
        for section, key, value in mutations:
            proposal = copy.deepcopy(self.proposal)
            proposal[section][key] = value
            self.path.write_text(json.dumps(proposal))
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.contract()

    def test_all_six_cells_have_explicit_episode_settings(self):
        cells = []
        for model in self.proposal['models']:
            for game in self.proposal['games']:
                args = calibration_args(self.path, model['id'], game['id'], 'unused')
                self.assertEqual((args.model, args.provider_only, args.effort),
                                 (model['id'], model['provider_only'], model['effort']))
                self.assertEqual(args.url, game['url'])
                self.assertEqual((args.steps, args.max_output_tokens, args.api_timeout), (1000, 16384, 600))
                self.assertIsNone(args.token_budget)
                self.assertEqual((args.minutes, args.history, args.settle_ms), (420, 12, 750))
                self.assertTrue(args.efficient)
                self.assertEqual(args.estimated_cost_budget, model['trial_cap_usd'])
                self.assertTrue(args.setup_console)
                self.assertFalse(args.skip_setup)
                self.assertEqual(args.setup_target, 'first-scene')
                cells.append((args.model, args.url))
        self.assertEqual(len(set(cells)), 6)
        self.assertFalse(self.proposal['paid_execution_authorized'])

    def test_smoke_has_its_own_ceiling_and_cap(self):
        args = self.compile(smoke=True)
        self.assertEqual((args.steps, args.estimated_cost_budget), (25, 1))
        with self.assertRaisesRegex(ValueError, 'smoke cell'):
            calibration_args(self.path, self.proposal['models'][1]['id'],
                             self.proposal['games'][0]['id'], 'unused', smoke=True)

    def test_unknown_models_and_games_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Undeclared'):
            calibration_args(self.path, 'not-declared', 'the-lake', 'unused')
        with self.assertRaisesRegex(ValueError, 'Undeclared'):
            calibration_args(self.path, self.proposal['models'][0]['id'], 'not-declared', 'unused')

    def test_missing_unknown_and_unsafe_settings_fail_closed(self):
        for mutation in ('missing', 'unknown', 'counters', 'crop', 'boolean'):
            proposal = copy.deepcopy(self.proposal)
            settings = proposal['settings']
            if mutation == 'missing':
                del settings['total_token_cutoff']
            elif mutation == 'unknown':
                settings['temperature'] = 0
            elif mutation == 'counters':
                settings['visible_cumulative_counters'] = []
            elif mutation == 'crop':
                settings['crop'] = [1000, 0, 800, 480]
            else:
                settings['efficient'] = 1
            self.path.write_text(json.dumps(proposal))
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.compile()

    def test_duplicate_keys_fail_closed(self):
        self.path.write_text('{"schema_version":1,"schema_version":1}')
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            self.compile()
