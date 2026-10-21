import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import diagnostic32_retry_wave as retry


class RetryWaveTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.identity = sorted(retry.ALLOWED)[0]
        (self.root / 'protocol.json').write_text(json.dumps({'execution_order': [self.identity, 'office-qwen-baseline-r1']}))
        self.digest = retry.digest(self.root / 'protocol.json')
        self.protocol_patch = patch.object(retry, 'PROTOCOL', self.digest)
        self.protocol_patch.start()
        self.worker = self.root / 'cluster_diagnostic32_ready.sbatch'
        self.worker.write_text('exit 0\n')
        self.wave = self.root / 'wave.json'
        self.authorization = {'id': 'seven-slot-retry-20261019', 'base_protocol_sha256': self.digest,
            'owner_request': 'retry', 'assignment_ids': sorted(retry.ALLOWED), 'max_new_setup_attempts': 3,
            'worker_script': self.worker.name, 'implementation_sha256': {self.worker.name: retry.digest(self.worker)}}
        self.wave.write_text(json.dumps(self.authorization))
        with sqlite3.connect(self.root / 'ledger.sqlite') as database:
            database.execute('CREATE TABLE policy (digest TEXT, cap INTEGER, extra_limit INTEGER, halted INTEGER)')
            database.execute('INSERT INTO policy VALUES (?,40000000000,20,0)', (self.digest,))
            database.execute('CREATE TABLE attempts (pool TEXT)')
        (self.root / 'precall-setups').mkdir()

    def tearDown(self):
        self.protocol_patch.stop()
        self.temporary.cleanup()

    def invoke(self):
        with patch.dict(os.environ, {'SLURM_JOB_ID': '123'}):
            return retry.run(self.root, self.wave, 0)

    def test_exact_scope_and_changed_authorization_rejected(self):
        for key, value in [('owner_request', 'start more models'), ('assignment_ids', []), ('max_new_setup_attempts', 4),
                           ('worker_script', 'unrelated.sbatch')]:
            self.wave.write_text(json.dumps(self.authorization | {key: value}))
            with self.subTest(key=key), self.assertRaises(PermissionError):
                self.invoke()

    def test_changed_worker_rejected(self):
        self.worker.write_text('changed\n')
        with self.assertRaises(PermissionError):
            self.invoke()

    def test_different_assignment_rejected(self):
        with self.assertRaises(PermissionError):
            retry.run(self.root, self.wave, 1)

    def test_existing_request_forbids_fresh_retry(self):
        with sqlite3.connect(self.root / 'ledger.sqlite') as database:
            database.execute('INSERT INTO attempts VALUES (?)', (self.identity,))
        with patch.object(retry.subprocess, 'run') as execute, self.assertRaises(PermissionError):
            self.invoke()
        execute.assert_not_called()

    def test_existing_folder_forbids_duplicate(self):
        (self.root / 'trials' / self.identity).mkdir(parents=True)
        with self.assertRaises(PermissionError):
            self.invoke()

    def test_success_does_not_restart_and_claim_is_exclusive(self):
        with patch.object(retry.subprocess, 'run', return_value=SimpleNamespace(returncode=0)) as execute:
            self.invoke()
            with self.assertRaises(FileExistsError):
                self.invoke()
        self.assertEqual(execute.call_count, 1)

    def test_three_zero_request_failures_preserved_without_budget_reset(self):
        def fail(command):
            folder = self.root / 'trials' / self.identity
            folder.mkdir(parents=True)
            (folder / 'summary.json').write_text(json.dumps({'phase': 'operational_error',
                'decisions_received': 0, 'actions_executed': 0, 'ended_utc': '2026-10-20T00:00:00Z'}))
            return SimpleNamespace(returncode=1)
        with patch.object(retry.subprocess, 'run', side_effect=fail) as execute, self.assertRaises(RuntimeError):
            self.invoke()
        self.assertEqual(execute.call_count, 3)
        self.assertEqual(len(list((self.root / 'precall-setups').iterdir())), 3)
        self.assertEqual(retry.request_count(self.root, self.identity), 0)

    def test_post_request_failure_is_not_restarted_or_archived(self):
        def fail(command):
            (self.root / 'trials' / self.identity).mkdir(parents=True)
            with sqlite3.connect(self.root / 'ledger.sqlite') as database:
                database.execute('INSERT INTO attempts VALUES (?)', (self.identity,))
            return SimpleNamespace(returncode=1)
        with patch.object(retry.subprocess, 'run', side_effect=fail) as execute, self.assertRaises(RuntimeError):
            self.invoke()
        self.assertEqual(execute.call_count, 1)
        self.assertTrue((self.root / 'trials' / self.identity).exists())
        self.assertEqual(len(list((self.root / 'precall-setups').iterdir())), 0)

    def test_budget_policy_changes_are_rejected(self):
        with sqlite3.connect(self.root / 'ledger.sqlite') as database:
            database.execute('UPDATE policy SET cap=50000000000')
        with self.assertRaises(PermissionError):
            self.invoke()
