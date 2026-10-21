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
from diagnostic32_setup_retry import run


class ZeroRequestRetryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.identity = 'lake-deepseek-baseline-r1'
        (self.root / 'protocol.json').write_text(json.dumps({'execution_order': [self.identity]}))
        connection = sqlite3.connect(self.root / 'ledger.sqlite')
        connection.execute('CREATE TABLE attempts (pool TEXT)')
        connection.close()

    def tearDown(self):
        self.temporary.cleanup()

    def summary(self, phase='operational_error', decisions=0):
        folder = self.root / 'trials' / self.identity
        folder.mkdir(parents=True)
        (folder / 'summary.json').write_text(json.dumps({'phase': phase, 'decisions_received': decisions,
            'actions_executed': 0, 'ended_utc': '2026-10-18T00:00:00Z', 'slurm_job': '123'}))
        return folder

    def test_fresh_assignment_executes_once(self):
        with patch('diagnostic32_setup_retry.subprocess.run', return_value=SimpleNamespace(returncode=0)) as invoke:
            run(self.root, self.root, 0)
        self.assertEqual(invoke.call_count, 1)

    def test_any_model_request_forbids_restart_even_without_decision(self):
        connection = sqlite3.connect(self.root / 'ledger.sqlite')
        connection.execute('INSERT INTO attempts VALUES (?)', (self.identity,))
        connection.commit()
        connection.close()
        with patch('diagnostic32_setup_retry.subprocess.run') as invoke, self.assertRaises(PermissionError):
            run(self.root, self.root, 0)
        invoke.assert_not_called()

    def test_live_or_unfinished_setup_is_not_duplicated(self):
        (self.root / 'trials' / self.identity).mkdir(parents=True)
        with self.assertRaises(PermissionError):
            run(self.root, self.root, 0)

    def test_genuine_terminal_is_not_retried(self):
        self.summary('model_no_action', 1)
        with self.assertRaises(PermissionError):
            run(self.root, self.root, 0)

    def test_zero_request_failure_is_preserved_before_retry(self):
        folder = self.summary()
        with patch.dict(os.environ, {'SLURM_JOB_ID': '123'}), \
             patch('diagnostic32_setup_retry.subprocess.run', return_value=SimpleNamespace(returncode=0)):
            run(self.root, self.root, 0)
        self.assertFalse(folder.exists())
        self.assertEqual(len(list((self.root / 'precall-setups').glob('*'))), 1)
        self.assertEqual(json.loads((self.root / 'precall-retries.jsonl').read_text())['model_calls'], 0)

    def test_three_setup_attempts_are_a_hard_bound(self):
        archive = self.root / 'precall-setups'
        archive.mkdir()
        for number in range(3):
            (archive / f'{self.identity}-{number}').mkdir()
        with patch('diagnostic32_setup_retry.subprocess.run') as invoke, self.assertRaises(RuntimeError):
            run(self.root, self.root, 0)
        invoke.assert_not_called()
