import json
from unittest.mock import patch
import unittest

import test_judge as fixtures

from lakebench.judge import save_review
from lakebench.judge_evidence import read_json
from lakebench.judge_inspection import inspect


class SavedJudgmentInspectionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.JudgeTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.manifest = self.fixture.prepare()
        for index in range(len(self.manifest['packets'])):
            verdict = self.fixture.verdict(index)
            if index == 0:
                verdict['events'][0]['puzzle_key'] = 'unassigned'
            save_review(self.fixture.bundle, verdict, 'existing', 'human', 'not_blinded')
        self.reviews = self.fixture.bundle / 'reviews/existing'

    def test_counts_coverage_and_evidence_bound_worklist(self):
        result = inspect(self.fixture.bundle, self.reviews)
        self.assertTrue(result['all_declared_packets_present'])
        self.assertTrue(result['cases'][0]['full_core_coverage'])
        self.assertEqual(result['verified_core_before_after_references'], 8)
        self.assertEqual(len(result['pending_group_review']), 1)
        item = result['pending_group_review'][0]
        self.assertEqual(item['dimension'], 'interface_control')
        self.assertEqual(len(item['source_event_sha256']), 64)
        self.assertEqual(len(item['evidence']), 2)

    def test_deterministic_read_only_and_no_network(self):
        before = {path: path.read_bytes() for path in self.reviews.glob('*.json')}
        with patch('socket.create_connection', side_effect=AssertionError('Network forbidden')):
            first = inspect(self.fixture.bundle, self.reviews)
            second = inspect(self.fixture.bundle, self.reviews)
        self.assertEqual(first, second)
        self.assertEqual(before, {path: path.read_bytes() for path in before})
        self.assertEqual(first['external_model_api_calls'], 0)
        self.assertFalse(first['scores_recomputed'])
        self.assertFalse(first['semantic_labels_changed'])

    def test_partial_review_is_not_reported_complete(self):
        next(self.reviews.glob('*.json')).unlink()
        result = inspect(self.fixture.bundle, self.reviews)
        self.assertFalse(result['all_declared_packets_present'])
        self.assertFalse(result['cases'][0]['full_core_coverage'])

    def test_unexpected_duplicate_file_is_rejected(self):
        source = next(self.reviews.glob('*.json'))
        (self.reviews / 'duplicate.json').write_bytes(source.read_bytes())
        with self.assertRaisesRegex(ValueError, 'identity'):
            inspect(self.fixture.bundle, self.reviews)

    def test_tampered_image_is_rejected(self):
        packet = read_json(self.fixture.bundle / 'packets' / (self.manifest['packets'][0]['packet_id'] + '.json'))
        (self.fixture.bundle / packet['frames'][0]['asset']).write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'image'):
            inspect(self.fixture.bundle, self.reviews)

    def test_output_excludes_judge_rationales_and_player_notes(self):
        result = json.dumps(inspect(self.fixture.bundle, self.reviews))
        for forbidden in ('PRIVATE_REASONING_SENTINEL', 'PRIVATE_MEMORY_SENTINEL',
                          'rationale', 'public_action_note', 'Synthetic fixture changes'):
            self.assertNotIn(forbidden, result)


if __name__ == '__main__':
    unittest.main()
