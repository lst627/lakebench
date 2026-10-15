from pathlib import Path
import contextlib
import io
import json
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from scripts.cluster_status import main, read_json, scheduler_query


class ClusterStatusTests(unittest.TestCase):
    def report(self, live, accounting):
        with tempfile.TemporaryDirectory() as directory:
            manifest=Path(directory)/'jobs.json'
            manifest.write_text(json.dumps({'jobs':[{'id':'offline-status-fixture','job_id':'123'}]}))
            output=io.StringIO()
            with patch('sys.argv',['cluster_status','--manifest',str(manifest)]), \
                    patch('scripts.cluster_status.subprocess.run',side_effect=[live,accounting]), \
                    contextlib.redirect_stdout(output):
                main()
            return json.loads(output.getvalue())

    def test_terminal_requires_successful_live_and_accounting_queries(self):
        empty=SimpleNamespace(returncode=0,stdout='')
        terminal=SimpleNamespace(returncode=0,stdout='123|COMPLETED|00:01:00|0:0\n')
        valid=self.report(empty,terminal)
        self.assertTrue(valid['all_scheduler_terminal'])
        for failure in (SimpleNamespace(returncode=1,stdout=''),
                        subprocess.TimeoutExpired('squeue',30),OSError('unavailable')):
            result=self.report(failure,terminal)
            self.assertFalse(result['all_scheduler_terminal'])
            self.assertFalse(result['jobs'][0]['scheduler_terminal'])
            self.assertIn('squeue',result['jobs'][0]['scheduler_observation_warnings'])
        result=self.report(empty,SimpleNamespace(returncode=1,stdout=terminal.stdout))
        self.assertFalse(result['all_scheduler_terminal'])
        self.assertEqual(result['jobs'][0]['scheduler_state'],'UNKNOWN')

    def test_live_job_overrides_terminal_accounting_record(self):
        result=self.report(SimpleNamespace(returncode=0,stdout='123|RUNNING|1:00|n3000\n'),
                           SimpleNamespace(returncode=0,stdout='123|PREEMPTED|00:01:00|0:0\n'))
        self.assertFalse(result['all_scheduler_terminal'])
        self.assertEqual(result['jobs'][0]['scheduler_state'],'RUNNING')

    def test_unrelated_array_jobs_do_not_invalidate_queue_absence(self):
        result=self.report(SimpleNamespace(returncode=0,stdout='456_[1-10:2%3]|PENDING|0:00|Priority\n'),
                           SimpleNamespace(returncode=0,stdout='123|COMPLETED|00:01:00|0:0\n'))
        self.assertTrue(result['all_scheduler_terminal'])

    def test_ambiguous_or_malformed_queries_never_prove_termination(self):
        terminal=SimpleNamespace(returncode=0,stdout='123|COMPLETED|00:01:00|0:0\n')
        for text in ('unexpected output', '123|\n', '123|RUNNING|1:00|n3000\n123|PENDING|0:00|Priority\n'):
            result=self.report(SimpleNamespace(returncode=0,stdout=text),terminal)
            self.assertFalse(result['all_scheduler_terminal'])
        result=self.report(SimpleNamespace(returncode=0,stdout=''),
                           SimpleNamespace(returncode=0,stdout=terminal.stdout*2))
        self.assertFalse(result['all_scheduler_terminal'])

    def test_empty_manifest_does_not_query_unrelated_jobs(self):
        with tempfile.TemporaryDirectory() as directory:
            manifest=Path(directory)/'jobs.json'
            manifest.write_text('{"jobs":[]}')
            with patch('sys.argv',['cluster_status','--manifest',str(manifest)]), \
                    patch('scripts.cluster_status.subprocess.run') as query, self.assertRaises(ValueError):
                main()
            query.assert_not_called()

    def test_scheduler_commands_are_bounded(self):
        with patch('scripts.cluster_status.subprocess.run',return_value=SimpleNamespace(returncode=0,stdout='')) as query:
            self.assertEqual(scheduler_query(['squeue']),({},None))
        self.assertEqual(query.call_args.kwargs['timeout'],30)

    def test_partial_metadata_is_an_observation_warning_not_a_job_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'progress.json'
            path.write_text('{')
            data, warning=read_json(path)
            self.assertIsNone(data)
            self.assertEqual(warning,'JSONDecodeError')
            path.write_text('{"status":"running"}')
            self.assertEqual(read_json(path),({'status':'running'},None))


if __name__=='__main__':
    unittest.main()
