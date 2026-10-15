import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import urllib.error

from lakebench.slurm_bridge import scheduler_bridge
from lakebench.slurm_recovery import scheduler_terminal_evidence


class SlurmBridgeTests(unittest.TestCase):
    def test_live_queries_are_scoped_authenticated_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory).resolve()
            source = project / 'runs/trial/run'
            evidence = {'source': str(source), 'job_id': '123', 'project': str(project),
                        'kind': 'live_slurm_terminal_query_and_original_stdout',
                        'scheduler_state': 'TIMEOUT', 'squeue_rows_for_job': []}
            with patch('lakebench.slurm_bridge.local_scheduler_terminal_evidence', return_value=evidence) as query:
                with scheduler_bridge(source, '123', project) as environment:
                    with patch.dict(os.environ, environment):
                        self.assertEqual(scheduler_terminal_evidence(source, '123', project), evidence)
                        self.assertEqual(scheduler_terminal_evidence(source, '123', project), evidence)
                        self.assertEqual(query.call_count, 2)
                        with self.assertRaises(urllib.error.HTTPError):
                            scheduler_terminal_evidence(source, '124', project)
                        self.assertEqual(query.call_count, 2)
                    with patch.dict(os.environ, environment | {'LAKEBENCH_SLURM_BRIDGE_TOKEN': 'wrong'}):
                        with self.assertRaises(urllib.error.HTTPError):
                            scheduler_terminal_evidence(source, '123', project)
                    query.side_effect = ValueError('Still running')
                    with patch.dict(os.environ, environment):
                        with self.assertRaises(urllib.error.HTTPError):
                            scheduler_terminal_evidence(source, '123', project)
                with patch.dict(os.environ, environment):
                    with self.assertRaises(urllib.error.URLError):
                        scheduler_terminal_evidence(source, '123', project)

    def test_non_loopback_or_partial_configuration_is_rejected(self):
        for environment in [{'LAKEBENCH_SLURM_BRIDGE': 'http://example.invalid/terminal', 'LAKEBENCH_SLURM_BRIDGE_TOKEN': 'token'},
                            {'LAKEBENCH_SLURM_BRIDGE_TOKEN': 'token'}]:
            with patch.dict(os.environ, environment, clear=True), self.assertRaises(ValueError):
                scheduler_terminal_evidence('/runs/source', '123', '/')


if __name__ == '__main__':
    unittest.main()
