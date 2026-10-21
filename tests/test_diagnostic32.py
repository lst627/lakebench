from pathlib import Path
import importlib.util
import subprocess
import sys
import unittest


class FrozenDiagnosticChecks(unittest.TestCase):
    @unittest.skipUnless(importlib.util.find_spec('PIL'), 'Install requirements-diagnostic32.txt for diagnostic runner checks')
    def test_diagnostic_contract_against_isolated_c2_runtime(self):
        root = Path(__file__).resolve().parents[1]
        result = subprocess.run([sys.executable, '-B', 'tests/diagnostic32_checks.py', '-v'],
                                cwd=root, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('Ran 18 tests', result.stderr)
