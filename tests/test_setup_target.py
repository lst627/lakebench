from pathlib import Path
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

from lakebench.__main__ import setup_console


class SetupTargetTests(unittest.TestCase):
    def test_first_scene_gate_does_not_execute_puzzle_actions(self):
        with tempfile.TemporaryDirectory() as directory:
            page = Mock()
            draft = json.loads((Path(__file__).resolve().parents[1]/'experiments/efficiency-v4-draft.json').read_text())
            self.assertEqual(draft['player']['setup_target'], 'first-scene')
            with patch('builtins.input',return_value='ready'), patch('builtins.print') as output, \
                    patch('lakebench.__main__.execute') as execute:
                setup_console(page,Path(directory),1280,900,target=draft['player']['setup_target'])
            execute.assert_not_called()
            self.assertIn('fresh first playable scene with empty inventory',output.call_args.args[0])
            self.assertFalse((Path(directory)/'setup.jsonl').exists())

    def test_saved_scene_gate_stays_distinct(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch('builtins.input',return_value='ready'), patch('builtins.print') as output:
                setup_console(Mock(),Path(directory),1280,900,saved_game=True,target='first-scene')
            self.assertIn('restored game scene',output.call_args.args[0])


if __name__ == '__main__':
    unittest.main()
