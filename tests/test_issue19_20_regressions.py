"""Regression checks for partial verdict coverage and right-first Arles progress."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from lakebench import diagnosis, outcome_judge
from lakebench.__main__ import destructive_arles_reset
from lakebench.core import Action
from lakebench.games import GAMES
from lakebench.feedback import finish_feedback_turn


class CoverageRegression(TestCase):
    def test_rejected_interior_windows_are_not_full_coverage(self):
        with TemporaryDirectory() as temporary:
            run = Path(temporary)
            (run / 'summary.json').write_text(json.dumps({'decisions_received': 24}))
            verdicts = [
                {'packet_id': 'run-d0001-0008', 'core_start': 1, 'core_end': 8, 'events': []},
                {'packet_id': 'run-d0017-0024', 'events': []},
            ]
            with patch.object(diagnosis.judge_pipeline, 'load_verdicts', return_value=verdicts):
                coverage = diagnosis.report(run)['coverage']
            self.assertEqual(coverage['decisions_covered'], 16)
            self.assertFalse(coverage['full'])
            self.assertEqual(coverage['unjudged_decision_ranges'], [[9, 16]])
            self.assertEqual(coverage['fraction'], 0.6667)


class ArlesPaintingRegression(TestCase):
    def test_right_first_and_left_first_frames(self):
        root = Path(__file__).resolve().parents[3]
        references = root / 'runs/local-arles-guided-reference-v1/20261013T032845Z-ee977ab9'
        right_first = root / 'experiments/issue20-arles-0393-after.png'
        if not references.joinpath('0114-after.png').is_file() or not right_first.is_file():
            self.skipTest('Local audited reference frames unavailable')
        spec = outcome_judge.spec_for_game('arles')
        spec['milestones'] = [m for m in spec['milestones']
                              if m['id'] in ('first_painting_restored', 'both_paintings_restored')]
        for source, expected in (
            (references / '0114-after.png', (True, False)),
            (right_first, (True, False)),
            (references / '0154-after.png', (True, True)),
        ):
            with TemporaryDirectory() as temporary:
                (Path(temporary) / '0000-after.png').write_bytes(source.read_bytes())
                result = outcome_judge.judge(temporary, spec)
                actual = tuple(result['milestones'][key]['status'] == 'achieved'
                               for key in ('first_painting_restored', 'both_paintings_restored'))
                self.assertEqual(actual, expected, source.name)


class ArlesResetRegression(TestCase):
    def test_saved_reset_confirmation_is_blocked_but_title_is_not(self):
        root = Path(__file__).resolve().parents[3]
        source = root / 'experiments/visual-diagnosis-2026-11-30'
        confirmation = source / 'issue21-arles-reset-confirmation.png'
        title = source / 'issue21-arles-post-reset-title.png'
        if not confirmation.is_file() or not title.is_file():
            self.skipTest('Local audited reset frames unavailable')
        action = Action.model_validate({'kind': 'click', 'x': 320, 'y': 280,
                                        'end_x': None, 'end_y': None, 'key': None,
                                        'milliseconds': 0, 'note': 'confirm', 'memory': ''})
        self.assertTrue(destructive_arles_reset(confirmation.read_bytes(), action, GAMES['arles'].url))
        self.assertFalse(destructive_arles_reset(title.read_bytes(), action, GAMES['arles'].url))

    def test_reset_guard_rejects_without_game_input(self):
        action = Action.model_validate({'kind': 'click', 'x': 320, 'y': 280,
                                        'end_x': None, 'end_y': None, 'key': None,
                                        'milliseconds': 0, 'note': 'confirm', 'memory': ''})
        page = Mock()
        entry = {'step': 0}
        record = {'validation_error': 'Destructive Arles Reset Game confirmation blocked',
                  'validation_error_kind': 'destructive_reset'}
        with patch('lakebench.feedback.execute') as execute:
            feedback, terminal = finish_feedback_turn(
                page, action, record, entry,
                {'x': 240, 'y': 229, 'width': 800, 'height': 480},
                0, lambda _: b'unchanged')
        execute.assert_not_called()
        self.assertFalse(entry['executed'])
        self.assertEqual(feedback['code'], 'destructive_reset')
        self.assertIsNone(terminal)
