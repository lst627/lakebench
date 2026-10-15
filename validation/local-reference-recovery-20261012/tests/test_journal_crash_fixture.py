from pathlib import Path
import signal
import tempfile
import unittest

from scripts.journal_crash_fixture import run_fixture


@unittest.skipUnless(hasattr(signal, 'SIGKILL'), 'Requires POSIX process signals')
class JournalCrashFixtureTests(unittest.TestCase):
    def test_mock_sdk_response_and_settlement_survive_child_sigkill(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'fixture'
            report = run_fixture(output)
            self.assertTrue(report['passed'])
            self.assertEqual(report['live_model_calls'], 0)
            self.assertEqual(report['mock_sdk_responses'], 1)
            self.assertFalse(report['normalized_response_log_present'])
            with self.assertRaises(ValueError):
                run_fixture(output)
