import getpass
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lakebench.slurm_recovery import scheduler_terminal_evidence


class SlurmRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.project = Path(self.directory.name)
        self.source = self.project / 'runs/trial/20261012T000000Z-fixture'
        self.source.mkdir(parents=True)
        self.log = self.project / 'logs/trial-123.log'
        self.log.parent.mkdir()
        self.log.write_text(f'Run: {self.source}\nStatus: interrupted\n')
        self.row = f'123|{getpass.getuser()}|TIMEOUT|{self.project}|{self.project}/logs/trial-%j.log\n'

    def observe(self, queue='', accounting=None):
        with patch('lakebench.slurm_recovery.subprocess.run', side_effect=[
                SimpleNamespace(stdout=queue), SimpleNamespace(stdout=self.row if accounting is None else accounting)]):
            return scheduler_terminal_evidence(self.source, '123', self.project)

    def test_terminal_job_is_bound_to_source_and_expanded_stdout(self):
        evidence = self.observe()
        self.assertEqual(evidence['scheduler_state'], 'TIMEOUT')
        self.assertEqual(evidence['source'], str(self.source))
        self.assertEqual(evidence['stdout'], str(self.log))
        self.assertEqual(evidence['squeue_rows_for_job'], [])

    def test_live_missing_ambiguous_or_malformed_observations_fail_closed(self):
        for queue, accounting in [('123|RUNNING\n', self.row), ('bad row', self.row),
                                  ('', ''), ('', self.row * 2), ('', self.row.replace('TIMEOUT', 'REQUEUED')),
                                  ('', self.row.replace('TIMEOUT', 'RUNNING')),
                                  ('', self.row.replace(getpass.getuser(), 'another-user', 1)),
                                  ('', self.row.replace(str(self.project) + '|', '/another-project|'))]:
            with self.subTest(queue=queue, accounting=accounting), self.assertRaises(ValueError):
                self.observe(queue, accounting)
        for error in [subprocess.TimeoutExpired('squeue', 30), subprocess.CalledProcessError(1, 'squeue')]:
            with patch('lakebench.slurm_recovery.subprocess.run', side_effect=error):
                with self.assertRaises(type(error)):
                    scheduler_terminal_evidence(self.source, '123', self.project)

    def test_wrong_source_and_duplicate_run_logs_are_rejected(self):
        for content in ['Run: /another/run\n', f'Run: {self.source}\nRun: {self.source}\n', '']:
            self.log.write_text(content)
            with self.assertRaisesRegex(ValueError, 'original scheduler job log'):
                self.observe()
        with self.assertRaises(ValueError):
            scheduler_terminal_evidence('/outside/runs/run', '123', self.project)


if __name__ == '__main__':
    unittest.main()
