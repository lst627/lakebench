"""The direct outcome CLI must reject incomplete or altered recorded frames."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from lakebench import outcome_judge


class OutcomeJudgeIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.run = Path(self.temporary.name) / 'run'
        self.run.mkdir()
        self.output = Path(self.temporary.name) / 'score.json'
        self.rows = []
        for step in range(2):
            name = f'{step:04d}-after.png'
            data = f'frame {step}'.encode()
            (self.run / name).write_bytes(data)
            self.rows.append({'step': step, 'after': name,
                              'after_sha256': hashlib.sha256(data).hexdigest()})
        self.write_log()

    def write_log(self):
        (self.run / 'steps.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in self.rows))

    def run_cli(self):
        result = {'milestones_reached': 0, 'milestones_supported': 0,
                  'milestones_total': 0, 'milestones': {}}
        argv = ['outcome_judge', '--game', 'the-lake', '--run', str(self.run),
                '--output', str(self.output)]
        with patch('sys.argv', argv), patch.object(outcome_judge, 'judge', return_value=result) as scorer:
            outcome_judge.main()
        return scorer

    def test_valid_log_reaches_scorer(self):
        self.assertEqual(outcome_judge.verify_run_frames(self.run), 2)
        self.run_cli().assert_called_once()
        self.assertTrue(self.output.is_file())

    def test_tampered_frame_is_rejected_before_output(self):
        (self.run / '0001-after.png').write_bytes(b'tampered')
        with self.assertRaisesRegex(ValueError, 'SHA-256 mismatch'):
            self.run_cli()
        self.assertFalse(self.output.exists())

    def test_missing_or_extra_frame_is_rejected(self):
        (self.run / '0001-after.png').unlink()
        with self.assertRaisesRegex(ValueError, 'after-frames'):
            self.run_cli()
        self.assertFalse(self.output.exists())

    def test_skipped_step_is_rejected(self):
        self.rows[1]['step'] = 2
        self.write_log()
        with self.assertRaisesRegex(ValueError, 'nonsequential'):
            self.run_cli()
        self.assertFalse(self.output.exists())


if __name__ == '__main__':
    unittest.main()
