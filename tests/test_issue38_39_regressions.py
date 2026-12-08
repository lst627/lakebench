"""Saved-launch timing and early Arles fragment regressions."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from lakebench import outcome_judge
from lakebench.__main__ import finish_arles_fresh_setup


class ArlesLaunchRegression(unittest.TestCase):
    def page_with_frames(self, frames):
        page = Mock()
        iterator = iter(frames)
        page.screenshot.side_effect = lambda **kw: next(iterator) if 'clip' in kw else b''
        return page

    def test_play_click_follows_observed_menu(self):
        with TemporaryDirectory() as directory:
            page = self.page_with_frames([b'loader', b'play', b'room'])
            with patch('lakebench.__main__.arles_hardware_notice_visible', return_value=False), \
                 patch('lakebench.__main__.arles_outer_overlay_visible', return_value=False), \
                 patch('lakebench.__main__.arles_continue_visible', side_effect=lambda data: data == b'continue'), \
                 patch('lakebench.__main__.arles_play_menu_visible', side_effect=lambda data: data == b'play'), \
                 patch('lakebench.__main__.arles_first_scene_visible', side_effect=lambda data: data == b'room'), \
                 patch('lakebench.__main__.execute') as execute:
                count = finish_arles_fresh_setup(page, Path(directory),
                                                 {'x': 0, 'y': 0, 'width': 1280, 'height': 900}, 4)
            self.assertEqual(count, 5)
            self.assertEqual([(call.args[1].x, call.args[1].y) for call in execute.call_args_list],
                             [(635, 560)])
            self.assertEqual(len((Path(directory) / 'setup.jsonl').read_text().splitlines()), 1)

    def test_continue_advances_once_only_after_observation(self):
        with TemporaryDirectory() as directory:
            page = self.page_with_frames([b'continue', b'play', b'room'])
            with patch('lakebench.__main__.arles_hardware_notice_visible', return_value=False), \
                 patch('lakebench.__main__.arles_outer_overlay_visible', return_value=False), \
                 patch('lakebench.__main__.arles_continue_visible', side_effect=lambda data: data == b'continue'), \
                 patch('lakebench.__main__.arles_play_menu_visible', side_effect=lambda data: data == b'play'), \
                 patch('lakebench.__main__.arles_first_scene_visible', side_effect=lambda data: data == b'room'), \
                 patch('lakebench.__main__.execute') as execute:
                finish_arles_fresh_setup(page, Path(directory),
                                         {'x': 0, 'y': 0, 'width': 1280, 'height': 900}, 4)
            self.assertEqual([(call.args[1].x, call.args[1].y) for call in execute.call_args_list],
                             [(640, 600), (635, 560)])
            self.assertIn('setup-continue.png',
                          [Path(call.kwargs['path']).name for call in page.screenshot.call_args_list
                           if 'path' in call.kwargs])

    def test_continue_without_play_fails_before_model(self):
        with TemporaryDirectory() as directory:
            page = self.page_with_frames([b'continue'] + [b'loader'] * 90)
            with patch('lakebench.__main__.arles_hardware_notice_visible', return_value=False), \
                 patch('lakebench.__main__.arles_outer_overlay_visible', return_value=False), \
                 patch('lakebench.__main__.arles_continue_visible', side_effect=lambda data: data == b'continue'), \
                 patch('lakebench.__main__.arles_play_menu_visible', return_value=False), \
                 patch('lakebench.__main__.execute') as execute:
                with self.assertRaisesRegex(ValueError, 'verified launch state'):
                    finish_arles_fresh_setup(page, Path(directory),
                                             {'x': 0, 'y': 0, 'width': 1280, 'height': 900}, 4)
            self.assertEqual(execute.call_count, 1)

    def test_outer_overlay_is_clicked_before_rusty_lake_splash(self):
        with TemporaryDirectory() as directory:
            page = self.page_with_frames([b'outer', b'loader', b'notice', b'continue', b'play', b'room'])
            with patch('lakebench.__main__.arles_hardware_notice_visible',
                       side_effect=lambda data: data == b'notice'), \
                 patch('lakebench.__main__.arles_outer_overlay_visible',
                       side_effect=lambda data: data == b'outer'), \
                 patch('lakebench.__main__.arles_continue_visible',
                       side_effect=lambda data: data == b'continue'), \
                 patch('lakebench.__main__.arles_play_menu_visible',
                       side_effect=lambda data: data == b'play'), \
                 patch('lakebench.__main__.arles_first_scene_visible',
                       side_effect=lambda data: data == b'room'), \
                 patch('lakebench.__main__.execute') as execute:
                finish_arles_fresh_setup(page, Path(directory),
                                         {'x': 0, 'y': 0, 'width': 1280, 'height': 900}, 0)
            self.assertEqual([(call.args[1].x, call.args[1].y) for call in execute.call_args_list],
                             [(646, 474), (996, 250), (640, 600), (635, 560)])


class ArlesFragmentRegression(unittest.TestCase):
    def test_first_fragment_at_step_14_is_credited(self):
        spec = outcome_judge.spec_for_game('arles')
        self.assertEqual(spec['version'], '1.0.3')
        spec['milestones'] = [m for m in spec['milestones'] if m['id'] == 'first_fragment']
        with TemporaryDirectory() as directory:
            for step in range(15):
                (Path(directory) / f'{step:04d}-after.png').write_bytes(b'fixture')
            with patch.object(outcome_judge, 'label_text',
                              side_effect=lambda path: 'painting piece' if path.name == '0014-after.png' else ''):
                result = outcome_judge.judge(directory, spec)
        self.assertEqual(result['milestones']['first_fragment'],
                         {'status': 'achieved', 'first_step': 14})


if __name__ == '__main__':
    unittest.main()
