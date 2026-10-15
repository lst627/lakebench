import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest

from lakebench.audit import audit_run
from lakebench.termination import TerminationRequested, check_termination, termination_guard


class TerminationTests(unittest.TestCase):
    def test_signal_requests_unwind_and_restores_original_handler(self):
        previous = signal.getsignal(signal.SIGTERM)
        with self.assertRaises(TerminationRequested):
            with termination_guard() as state:
                os.kill(os.getpid(), signal.SIGTERM)
                check_termination(state)
        self.assertEqual(state['signal'], 'SIGTERM')
        self.assertIs(signal.getsignal(signal.SIGTERM), previous)

    def test_cleanup_is_not_interrupted_and_duplicate_signals_are_recorded_once(self):
        previous = signal.getsignal(signal.SIGTERM)
        with termination_guard() as state:
            state['cleanup'] = True
            os.kill(os.getpid(), signal.SIGTERM)
            os.kill(os.getpid(), signal.SIGTERM)
            self.assertEqual(state['signal'], 'SIGTERM')
        self.assertIs(signal.getsignal(signal.SIGTERM), previous)

    def test_real_process_termination_preserves_manual_prefix_and_final_evidence(self):
        root = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / 'runs'
            process = subprocess.Popen([sys.executable, '-u', '-m', 'lakebench', 'run',
                '--mode', 'manual', '--url', (root / 'tests/fixture.html').as_uri(),
                '--headless', '--skip-setup', '--crop', '100', '80', '600', '400',
                '--width', '900', '--height', '600', '--steps', '12', '--minutes', '2',
                '--output', str(output)], cwd=root, stdin=subprocess.PIPE,
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            try:
                process.stdin.write('{"kind":"wait","milliseconds":0}\n')
                process.stdin.flush()
                deadline = time.monotonic() + 30
                folder = None
                while time.monotonic() < deadline and process.poll() is None:
                    completed = list(output.glob('*/steps.jsonl'))
                    if completed and completed[0].stat().st_size:
                        folder = completed[0].parent
                        break
                    time.sleep(.05)
                if folder is None:
                    self.fail('Fixture never acknowledged its first action before the bounded deadline')
                process.terminate()
                process.wait(timeout=30)
                stdout, stderr = process.communicate(timeout=30)
                self.assertEqual(process.returncode, 0, stdout + stderr)
                summary = json.loads((folder / 'summary.json').read_text())
                self.assertEqual(summary['status'], 'interrupted')
                self.assertEqual(summary['termination_signal'], 'SIGTERM')
                self.assertEqual(summary['actions_executed'], 1)
                self.assertTrue((folder / 'final.png').is_file())
                self.assertTrue((folder / 'checkpoint.json').is_file())
                self.assertTrue(audit_run(folder)['integrity_verified'])
            finally:
                if process.poll() is None:
                    process.kill()
                process.communicate()
