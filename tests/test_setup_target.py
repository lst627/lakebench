from pathlib import Path
from io import BytesIO
import json
import tempfile
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from lakebench.__main__ import arles_first_scene_visible, first_scene_visible, mill_first_scene_visible, setup_console


def arles_room_image():
    image = Image.new('RGB', (800, 480), (0, 0, 0))
    for y in (70, 140, 205, 275, 345, 410):
        image.putpixel((750, y), (255, 255, 255))
    image.putpixel((540, 330), (68, 130, 160))
    output = BytesIO()
    image.save(output, format='PNG')
    return output.getvalue()


class SetupTargetTests(unittest.TestCase):
    def test_arles_ready_requires_playable_room(self):
        room = arles_room_image()
        splash = BytesIO()
        Image.new('RGB', (800, 480), (0, 0, 0)).save(splash, format='PNG')
        self.assertTrue(arles_first_scene_visible(room))
        self.assertTrue(first_scene_visible('arles', room))
        self.assertFalse(arles_first_scene_visible(splash.getvalue()))
        self.assertFalse(first_scene_visible('arles', splash.getvalue()))
        with tempfile.TemporaryDirectory() as directory:
            page = Mock()
            page.screenshot.return_value = splash.getvalue()
            with patch('builtins.input', return_value='ready'):
                with self.assertRaisesRegex(ValueError, 'first playable room'):
                    setup_console(page, Path(directory), 1280, 900,
                                  target='first-scene', game_key='arles')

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

    def test_mill_ready_rejects_unverified_scene(self):
        with tempfile.TemporaryDirectory() as directory:
            page = Mock()
            blank = BytesIO()
            Image.new('RGB', (800, 480), 'white').save(blank, format='PNG')
            page.screenshot.return_value = blank.getvalue()
            self.assertFalse(mill_first_scene_visible(blank.getvalue()))
            with patch('builtins.input', return_value='ready'):
                with self.assertRaisesRegex(ValueError, 'Mill setup is not'):
                    setup_console(page, Path(directory), 1280, 900,
                                  target='first-scene', game_key='the-mill')


if __name__ == '__main__':
    unittest.main()
