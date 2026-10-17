import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from scripts.resume_c2 import StorageRecoveryPermit, local_terminal_evidence, prepare_local_recovery


class StorageRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.source = self.root / 'trial' / 'source'
        self.source.mkdir(parents=True)
        self.config = {'mode': 'model', 'model': 'qwen/qwen3.8-27b', 'steps': 1000,
            'minutes': 20000, 'token_budget': None, 'estimated_cost_budget': 100,
            'output': 'original', 'resume_run': None, 'resume_storage_from': None}
        self.summary = {'status': 'interrupted', 'termination_signal': 'SIGTERM',
            'decisions_received': 696, 'actions_executed': 692}
        (self.source / 'config.json').write_text(json.dumps(self.config))
        (self.source / 'summary.json').write_text(json.dumps(self.summary))
        (self.source / 'checkpoint.json').write_text(json.dumps({'decisions_received': 696, 'actions_executed': 692}))
        (self.source / 'browser-storage.json').write_text(json.dumps({'cookies': [], 'origins': []}))
        self.log = self.root / 'worker.log'
        self.log.write_text('Status: interrupted. Artifacts: ' + str(self.source) + '\n')
        self.workers = self.root / 'workers.json'
        self.worker = {'cell': 'qwen-lake', 'unit': 'lakebench-c2-qwen-lake-20261015',
            'output': str(self.source.parent), 'log': str(self.log)}
        self.workers.write_text(json.dumps({'workers': [self.worker]}))
        self.plan = {'remaining': {'decisions': 304, 'tokens': None, 'play_seconds': 1185808.86,
            'estimated_cost_nano_usd': 99188815300}}
        self.permit = StorageRecoveryPermit(SimpleNamespace(source=str(self.source)), json.dumps(self.plan),
            hashlib.sha256((self.source / 'browser-storage.json').read_bytes()).hexdigest(),
            hashlib.sha256((self.source / 'checkpoint.json').read_bytes()).hexdigest())

    def test_saved_state_resume_preserves_remaining_budgets(self):
        args = self.permit.args(self.root / 'resumed')
        self.assertEqual(args.steps, 304)
        self.assertEqual(args.estimated_cost_budget, 99.1888153)
        self.assertIsNone(args.token_budget)
        self.assertEqual(args.minutes, self.plan['remaining']['play_seconds'] / 60)
        self.assertEqual(args.resume_run, str(self.source))
        self.assertEqual(args.resume_storage_from, str(self.source))
        self.assertEqual(args.model, self.config['model'])

    def test_storage_mutation_is_rejected(self):
        (self.source / 'browser-storage.json').write_text('{}')
        with self.assertRaises(ValueError):
            self.permit.args('unused')

    def test_checkpoint_mutation_is_rejected(self):
        (self.source / 'checkpoint.json').write_text('{}')
        with self.assertRaises(ValueError):
            self.permit.verify_storage()

    def test_checkpoint_must_match_terminal_counts(self):
        self.summary['actions_executed'] = 690
        (self.source / 'summary.json').write_text(json.dumps(self.summary))
        with self.assertRaises(ValueError):
            self.permit.verify_storage()

    def test_live_stopped_service_is_required(self):
        with patch('scripts.resume_c2.subprocess.run', return_value=SimpleNamespace(stdout='ActiveState=inactive\nSubState=dead\nMainPID=0\n')) as query:
            evidence = local_terminal_evidence(self.source, self.workers)
        self.assertEqual(evidence['kind'], 'live_systemd_terminal_query_and_original_stdout')
        self.assertIn('systemctl', query.call_args.args[0])
        with patch('scripts.resume_c2.subprocess.run', return_value=SimpleNamespace(stdout='ActiveState=active\nSubState=running\nMainPID=99\n')):
            with self.assertRaises(PermissionError):
                local_terminal_evidence(self.source, self.workers)

    def test_genuine_terminal_result_is_not_a_resume_candidate(self):
        self.summary['status'] = 'completion_claim_unverified'
        (self.source / 'summary.json').write_text(json.dumps(self.summary))
        with patch('scripts.resume_c2.subprocess.run', return_value=SimpleNamespace(stdout='ActiveState=inactive\nSubState=dead\nMainPID=0\n')):
            with self.assertRaises(PermissionError):
                local_terminal_evidence(self.source, self.workers)

    def test_completed_lake_cell_is_excluded(self):
        self.worker['cell'] = 'deepseek-lake'
        self.workers.write_text(json.dumps({'workers': [self.worker]}))
        with self.assertRaises(PermissionError):
            local_terminal_evidence(self.source, self.workers)

    def test_source_changes_during_terminal_query_are_rejected(self):
        with patch('scripts.resume_c2.episode_artifact_digest', side_effect=['before', 'after']), \
                patch('scripts.resume_c2.local_terminal_evidence', return_value={'kind': 'fixture'}):
            with self.assertRaises(ValueError):
                prepare_local_recovery(self.source, None, self.workers)


if __name__ == '__main__':
    unittest.main()
else:
    del StorageRecoveryTests

    class StorageRecoverySubprocessTests(unittest.TestCase):
        def test_recovery_guards_in_isolated_process(self):
            result = subprocess.run([sys.executable, str(Path(__file__).resolve())],
                cwd=Path(__file__).resolve().parents[1], text=True, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('Ran 8 tests', result.stderr)
