import copy
import importlib.util
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'validation/collection-c2-20261015'))
import diagnostic32 as diagnostic


def fixture(root):
    prefix = root / 'prefix.png'
    prefix.write_bytes(b'prefix-observation')
    detector = root / 'detector.json'
    detector.write_text('{}')
    checkpoint = {'accepted': True, 'independent_adjudication': False, 'fresh_reference_repetitions': 2,
                  'checkpoint_regions': [[0, 0, 1, 1]], 'checkpoint_hashes': ['checkpoint'],
                  'first_scene_regions': ['initial'], 'success_regions': [[1, 1, 1, 1]],
                  'success_hashes': ['positive'], 'negative_success_hashes': ['negative'],
                  'prefix_observations': [{'path': prefix.name, 'sha256': diagnostic.digest(prefix)}],
                  'objective': 'Local objective', 'reminder': 'Already observed', 'subgoal': 'Next subgoal',
                  'reference_evidence_sha256': 'review', 'landmarks': [[350, 185], [450, 185]]}
    checkpoint.update(detector_path=str(detector), detector_sha256=diagnostic.digest(detector),
        success_threshold=.25, checkpoint_threshold=.25,
        detector_validation={'maximum_cross_positive_distance': 0,
                             'minimum_negative_success_distance': 1, 'minimum_wrong_checkpoint_distance': 1})
    return {'id': diagnostic.BATCH, 'assignments': diagnostic.assignments(),
            'execution_order': [row['id'] for row in diagnostic.assignments()],
            'decision_limit': 100, 'settle_ms': 750, 'max_output_tokens': 16384, 'history': 12,
            'effort': 'low', 'request_timeout': 600, 'pool_usd': '1.25', 'total_usd': '40',
            'max_extra_attempts': 20, 'models': {name: {'id': model, 'provider': provider}
                for name, (model, provider) in diagnostic.MODELS.items()},
            'checkpoints': {game: copy.deepcopy(checkpoint) for game in diagnostic.GAMES},
            'implementation_hashes': {'prefix.png': diagnostic.digest(prefix)}}


class DiagnosticProtocolTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.manifest = fixture(self.root)
        self.assignment = self.manifest['assignments'][0]
        self.png = b'\x89PNG\r\n\x1a\n' + b'\x00' * 8 + struct.pack('>II', 800, 480)

    def tearDown(self):
        self.temporary.cleanup()

    def contract(self):
        protocol, approval = self.root / 'protocol.json', self.root / 'approval.json'
        diagnostic.write_json(protocol, self.manifest)
        diagnostic.write_json(approval, {'approved': True, 'id': diagnostic.BATCH,
            'protocol_sha256': diagnostic.digest(protocol), 'episodes': 32,
            'owner_authorization': 'start with the 32-probe pilot on the server.',
            'total_usd': '40', 'execution_environment': 'cluster_slurm', 'ledger_path': str(self.root / 'ledger.sqlite')})
        return diagnostic.DiagnosticContract(protocol, approval, self.assignment['id'], self.root, self.root)

    def messages(self, condition='baseline', used=0):
        assignment = self.assignment | {'condition': condition}
        return diagnostic.messages_for(self.manifest, assignment, self.png, [], '', used, evidence_root=self.root)

    def test_exact_32_assignment_matrix(self):
        rows = diagnostic.assignments()
        self.assertEqual(len(rows), 32)
        self.assertEqual(len({row['id'] for row in rows}), 32)
        self.assertEqual({row['repetition'] for row in rows}, {1, 2})
        diagnostic.checked_manifest(self.manifest)

    def test_changed_scope_and_runtime_rejected(self):
        for key, value in [('decision_limit', 200), ('effort', 'high'), ('settle_ms', 0),
                           ('max_output_tokens', 4096), ('pool_usd', '100'), ('assignments', [])]:
            changed = self.manifest | {key: value}
            with self.subTest(key=key), self.assertRaises(ValueError):
                diagnostic.checked_manifest(changed)

    def test_checkpoint_requires_actual_acceptance_and_negative_checks(self):
        for key, value in [('accepted', False), ('fresh_reference_repetitions', 1),
                           ('checkpoint_hashes', []), ('negative_success_hashes', ['positive'])]:
            changed = copy.deepcopy(self.manifest)
            changed['checkpoints']['lake'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                diagnostic.checked_manifest(changed)

    def test_prefix_exposure_is_identical_between_conditions(self):
        for condition in diagnostic.CONDITIONS:
            self.assertEqual(self.messages(condition)[1]['content'][1:], self.messages()[1]['content'][1:])
        self.assertEqual(len(self.messages(used=1)[1]['content']), 2)

    def test_assistance_is_isolated(self):
        states = {condition: json.loads(self.messages(condition)[1]['content'][0]['text'])
                  for condition in diagnostic.CONDITIONS}
        self.assertNotIn('controlled_assistance', states['baseline'])
        self.assertEqual(states['reminder']['controlled_assistance'], 'Already observed')
        self.assertEqual(states['subgoal']['controlled_assistance'], 'Next subgoal')
        self.assertIn('does not choose a correct target', states['execution']['controlled_assistance'])

    def test_actual_payload_roundtrip_and_injection_rejection(self):
        from lakebench.core import feedback_request_payload
        contract = self.contract()
        args = contract.args('unused')
        payload = feedback_request_payload(args.model, self.messages(), 16384, 'low', args.provider_only)
        contract.validate_request(payload, 0, 100)
        for key, value in [('model', 'other'), ('max_output_tokens', 4096), ('reasoning', {'effort': 'high'})]:
            with self.subTest(key=key), self.assertRaises(PermissionError):
                contract.validate_request(payload | {key: value}, 0, 100)
        changed = copy.deepcopy(payload)
        changed['input'][0]['content'] += '\nHidden solution'
        with self.assertRaises(PermissionError):
            contract.validate_request(changed, 0, 100)

    def test_counters_and_screenshot_shape_are_enforced(self):
        from lakebench.core import feedback_request_payload
        contract = self.contract()
        args = contract.args('unused')
        payload = feedback_request_payload(args.model, self.messages(), 16384, 'low', args.provider_only)
        for used, remaining in [(100, 0), (True, 99), (0, 99)]:
            with self.assertRaises(PermissionError):
                contract.validate_request(payload, used, remaining)
        self.png = b'not a PNG'
        with self.assertRaises(PermissionError):
            contract.validate_request(feedback_request_payload(args.model, self.messages(), 16384, 'low', args.provider_only), 0, 100)

    def test_prefix_tampering_stops_before_inference(self):
        (self.root / 'prefix.png').write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.messages()

    def test_approval_and_source_are_bound(self):
        contract = self.contract()
        (self.root / 'approval.json').write_text('{}')
        with self.assertRaises(PermissionError):
            contract.check_approval()

    def test_snap_is_bounded_not_target_selection(self):
        from lakebench.core import Action
        action = Action(kind='click', x=358, y=185, end_x=None, end_y=None, key=None,
                        milliseconds=100, note='test', memory='')
        changed, record = diagnostic.assisted_action(action, 'execution', [[350, 185], [450, 185]])
        self.assertEqual((changed.x, changed.y), (350, 185))
        self.assertEqual(record['proposed']['x'], 358)
        self.assertEqual(action.x, 358)
        for condition in ('baseline', 'reminder', 'subgoal'):
            self.assertEqual(diagnostic.assisted_action(action, condition, [[350, 185]]), (action, None))
        far = action.model_copy(update={'x': 400})
        self.assertEqual(diagnostic.assisted_action(far, 'execution', [[350, 185], [450, 185]]), (far, None))

    def test_invalid_coordinates_and_other_action_kinds_not_repaired(self):
        from lakebench.core import Action
        action = Action(kind='click', x=-1, y=2, end_x=None, end_y=None, key=None,
                        milliseconds=100, note='test', memory='')
        self.assertEqual(diagnostic.assisted_action(action, 'execution', [[0, 0]]), (action, None))
        terminal = action.model_copy(update={'kind': 'done'})
        self.assertEqual(diagnostic.assisted_action(terminal, 'execution', [[0, 0]]), (terminal, None))

    def test_success_requires_positive_pixel_evidence(self):
        from diagnostic32_images import feature_distance
        self.assertEqual(feature_distance([128] * 210, [128] * 210), 0)
        self.assertGreater(feature_distance([255] * 210, [128] * 210), .25)

    def test_separate_ledger_pool_and_dispatch_gate(self):
        from lakebench.retrying import RequestAccounting
        from lakebench.spending import SpendLedger
        contract = self.contract()
        ledger = SpendLedger.create(self.root / 'ledger.sqlite', contract.sha256, '40',
                                   {row['id']: '1.25' for row in diagnostic.assignments()})
        accounting = RequestAccounting(ledger, contract.pool, '.2')
        with patch.dict(os.environ, {'LAKEBENCH_SLURM_JOB_ID': '123'}):
            contract.validate_dispatch(accounting)
        with patch.dict(os.environ, {'LAKEBENCH_SLURM_JOB_ID': ''}), self.assertRaises(PermissionError):
            contract.validate_dispatch(accounting)

    def run_fixture(self, outputs, success=False):
        import io
        import launch_diagnostic32 as launch
        from lakebench.spending import SpendLedger
        contract = self.contract()
        ledger = SpendLedger.create(self.root / 'ledger.sqlite', contract.sha256, '40',
                                   {row['id']: '1.25' for row in diagnostic.assignments()})
        page, context, browser = MagicMock(), MagicMock(), MagicMock()

        def screenshot(path=None, **kwargs):
            if path:
                Path(path).write_bytes(self.png)
            return self.png

        page.screenshot.side_effect = screenshot
        engine = MagicMock()
        engine.__enter__.return_value.chromium.launch.return_value = browser
        client = MagicMock()
        client.__enter__.return_value = client
        returned = []

        def create(**kwargs):
            index = len(returned)
            text = outputs[min(index, len(outputs) - 1)]
            response = SimpleNamespace(id=f'offline-{index}', status='completed', output_text=text,
                model=diagnostic.MODELS['deepseek'][0], output=[], error=None, incomplete_details=None,
                usage=SimpleNamespace(model_dump=lambda: {'cost': 0.00001}))
            response.model_dump = lambda **kwargs: {'id': response.id, 'status': response.status,
                                                  'output_text': text, 'usage': {'cost': 0.00001}}
            returned.append(kwargs)
            return SimpleNamespace(parse=lambda: response, headers={})

        client.responses.with_raw_response.create.side_effect = create
        options = SimpleNamespace(output=self.root / 'trials', env_file=self.root / 'no-secrets', first_request_gate=None)
        with patch.dict(os.environ, {'LAKEBENCH_SLURM_JOB_ID': '123', 'OPENROUTER_API_KEY': 'offline-test-only'}), \
             patch.object(launch, 'load_api_key'), patch.object(launch, 'sync_playwright', return_value=engine), \
             patch.object(launch, 'prepare_checkpoint', return_value=(context, page, [], None)), \
             patch.object(launch, 'check_endpoint', return_value={'offline': True}), \
             patch.object(launch.urllib.request, 'urlopen', return_value=io.BytesIO(b'{}')), \
             patch.object(launch, 'evaluate_success', return_value={'matched': success, 'distance': 0 if success else 1}), \
             patch.object(launch, 'OpenAI', return_value=client):
            launch.run_episode(options, contract, ledger)
            with self.assertRaises(PermissionError):
                launch.run_episode(options, contract, ledger)
        folder = options.output / contract.identity
        return json.loads((folder / 'summary.json').read_text()), returned, ledger, folder

    def test_real_runner_seals_completed_empty_response(self):
        summary, returned, ledger, folder = self.run_fixture([''])
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (1, 0))
        self.assertEqual(summary['phase'], 'model_no_action')
        self.assertEqual(len(returned), 1)
        self.assertTrue((folder / 'responses/0000-raw.json').exists())
        self.assertEqual(ledger.snapshot()['held_nano_usd'], 0)

    def test_real_runner_does_not_accept_unverified_done(self):
        action = {'kind': 'done', 'x': None, 'y': None, 'end_x': None, 'end_y': None,
                  'key': None, 'milliseconds': 0, 'note': 'done', 'memory': ''}
        summary, returned, ledger, folder = self.run_fixture([json.dumps(action)])
        self.assertEqual(summary['phase'], 'completion_claim_unverified')
        self.assertFalse(summary['local_success'])
        self.assertEqual(summary['actions_executed'], 0)

    def test_real_runner_counts_invalid_decisions_through_exact_limit(self):
        summary, returned, ledger, folder = self.run_fixture(['not JSON'])
        self.assertEqual(summary['phase'], 'decision_budget')
        self.assertEqual((summary['decisions_received'], summary['actions_executed']), (100, 0))
        self.assertEqual(len(returned), 100)
        self.assertEqual(len((folder / 'steps.jsonl').read_text().splitlines()), 100)

    def test_real_runner_stops_on_local_positive_not_entire_game_claim(self):
        action = {'kind': 'wait', 'x': None, 'y': None, 'end_x': None, 'end_y': None,
                  'key': None, 'milliseconds': 100, 'note': 'wait', 'memory': ''}
        summary, returned, ledger, folder = self.run_fixture([json.dumps(action)], success=True)
        self.assertEqual(summary['phase'], 'local_success')
        self.assertEqual((summary['first_success_decision'], summary['first_success_input']), (1, 1))
        self.assertIsNone(summary['full_game_completion'])

    def test_reused_asset_recorder_handles_query_string(self):
        from lakebench.provenance import game_resource_record
        response = SimpleNamespace(url='https://example.invalid/game.swf?cache=123', status=200, body=lambda: b'game')
        self.assertEqual(game_resource_record(response)['url'], 'https://example.invalid/game.swf')


if __name__ == '__main__':
    unittest.main()
