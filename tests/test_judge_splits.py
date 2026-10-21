from copy import deepcopy
from unittest.mock import patch
import unittest

import test_judge_corrections as fixtures

from lakebench.judge_corrections import CorrectionSet, corrected_report
from lakebench.judge_evidence import canonical, digest, read_json
from lakebench.judge_inspection import inspect


class SplitCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.base = fixtures.OfflineCorrectionTests()
        self.base.setUp()
        self.addCleanup(self.base.doCleanups)
        self.fixture = self.base.fixture
        self.reviews = self.base.reviews
        self.packet, _, _ = self.fixture.packet(1)
        self.packet_id = self.packet['packet_id']
        self.path = self.reviews / (self.packet_id + '.json')
        record = read_json(self.path)
        event = record['verdict']['events'][0]
        event['end_decision'] = self.packet['core_end']
        event['evidence_refs'] = [frame['ref'] for frame in self.packet['frames']
                                  if frame['decision'] >= self.packet['core_start']]
        self.path.write_bytes(canonical(record))
        self.parent_event = event
        self.parent = deepcopy(self.base.data)
        self.parent['corrections'] = [self.base.correction()]
        self.parent['source_record_set_sha256'] = inspect(self.fixture.bundle, self.reviews)['source_record_set_sha256']
        self.data = deepcopy(self.parent)
        self.data.update(schema_version=2, id='offline-test-v2', parent_correction_set_sha256=digest(canonical(self.parent)))
        self.data['corrections'].append({
            'packet_id': self.packet_id, 'event_index': 0,
            'source_event_sha256': digest(canonical(event)), 'action': 'split',
            'reason': 'Synthetic distinct task opportunities; no real behavioral validity claim.',
            'evidence': self.references(self.packet['core_start'], self.packet['core_end']),
            'segments': [self.segment(3, 'a', 1), self.segment(4, 'b', 3)],
        })

    def references(self, start, end):
        return [{'ref': frame['ref'], 'asset_sha256': frame['sha256']} for frame in self.packet['frames']
                if start <= frame['decision'] <= end]

    def segment(self, decision, group=None, score=None, status='scored'):
        result = {'start_decision': decision, 'end_decision': decision, 'status': status,
                  'reason': 'Synthetic evidence-linked task segment; not an empirical gold judgment.',
                  'evidence': self.references(decision, decision)}
        if status == 'scored':
            result.update(anchor_decision=decision, puzzle_key=group, score=score,
                          ui_attempt_decisions=[decision], ui_success_decisions=[decision] if score == 3 else [])
        return result

    def run_report(self):
        return corrected_report(self.fixture.bundle, self.reviews, self.data, self.parent)

    def test_disjoint_split_preserves_formula_and_originals(self):
        before = {path: path.read_bytes() for path in self.reviews.glob('*.json')}
        result = self.run_report()
        dimension = result['cases'][0]['process_dimensions']['interface_control']
        self.assertEqual(dimension['scored_opportunities'], 3)
        self.assertEqual(dimension['score_0_100'], 62.5)
        self.assertEqual(result['split_parent_events'], 1)
        self.assertEqual(result['split_segment_status_counts'], {'scored': 2})
        self.assertEqual(result['cases'][0]['original_judge_core_decisions'], 4)
        self.assertEqual(before, {path: path.read_bytes() for path in before})
        self.assertTrue(result['inherited_corrections_unchanged'])

    def test_unobservable_segment_is_explicit_not_a_zero(self):
        self.data['corrections'][-1]['segments'][1] = self.segment(4, status='unobservable')
        result = self.run_report()
        dimension = result['cases'][0]['process_dimensions']['interface_control']
        self.assertEqual(dimension['score_0_100'], 50)
        self.assertEqual(dimension['scored_opportunities'], 2)
        self.assertEqual(dimension['split_segment_status_counts'], {'scored': 1, 'unobservable': 1})

    def test_unassigned_child_still_withholds_dimension(self):
        self.data['corrections'][-1]['segments'][1]['puzzle_key'] = 'unassigned'
        result = self.run_report()
        self.assertIsNone(result['cases'][0]['process_dimensions']['interface_control']['score_0_100'])
        self.assertEqual(result['remaining_unassigned_events'][0]['segment_index'], 1)

    def test_parent_is_required_and_hash_checked(self):
        with self.assertRaisesRegex(ValueError, 'parent correction'):
            corrected_report(self.fixture.bundle, self.reviews, self.data)
        changed = deepcopy(self.parent)
        changed['reviewer'] = 'different'
        with self.assertRaisesRegex(ValueError, 'parent correction'):
            corrected_report(self.fixture.bundle, self.reviews, self.data, changed)

    def test_inherited_annotations_cannot_be_silently_changed(self):
        self.data['corrections'][0]['puzzle_key'] = 'b'
        with self.assertRaisesRegex(ValueError, 'preserve every parent'):
            self.run_report()

    def test_gap_or_overlap_is_rejected(self):
        for start, end in ((3, 4), (5, 5)):
            with self.subTest(span=(start, end)):
                changed = deepcopy(self.data)
                changed['corrections'][-1]['segments'][1].update(start_decision=start, end_decision=end, anchor_decision=end)
                with self.assertRaisesRegex(ValueError, 'partition'):
                    corrected_report(self.fixture.bundle, self.reviews, changed, self.parent)

    def test_future_frame_in_child_is_rejected(self):
        self.data['corrections'][-1]['segments'][0]['evidence'].extend(self.references(4, 4))
        with self.assertRaisesRegex(ValueError, 'Future evidence'):
            self.run_report()

    def test_classified_input_outside_child_is_rejected(self):
        self.data['corrections'][-1]['segments'][0]['ui_attempt_decisions'] = [4]
        with self.assertRaisesRegex(ValueError, 'outside the core opportunity'):
            self.run_report()

    def test_unscored_segment_cannot_hide_a_numeric_rating(self):
        self.data['corrections'][-1]['segments'][1]['status'] = 'unobservable'
        with self.assertRaisesRegex(ValueError, 'Unscored segment'):
            self.run_report()

    def test_split_cannot_consume_another_original_anchor(self):
        record = read_json(self.path)
        other = deepcopy(self.parent_event)
        other.update(anchor_decision=4, start_decision=4, end_decision=4,
                     evidence_refs=['d0004_before', 'd0004_after'], ui_attempt_decisions=[4], ui_success_decisions=[4])
        record['verdict']['events'].append(other)
        self.path.write_bytes(canonical(record))
        source_hash = inspect(self.fixture.bundle, self.reviews)['source_record_set_sha256']
        self.parent['source_record_set_sha256'] = source_hash
        self.data.update(source_record_set_sha256=source_hash, parent_correction_set_sha256=digest(canonical(self.parent)))
        with self.assertRaisesRegex(ValueError, 'another original opportunity'):
            self.run_report()

    def test_split_cannot_be_smuggled_into_v1(self):
        changed = deepcopy(self.data)
        changed['schema_version'] = 1
        changed.pop('parent_correction_set_sha256')
        with self.assertRaisesRegex(ValueError, 'schema v2'):
            CorrectionSet.model_validate(changed)

    def test_v1_output_and_api_free_repeatability_are_preserved(self):
        with patch('socket.create_connection', side_effect=AssertionError('Network forbidden')):
            first, second = self.run_report(), self.run_report()
            parent = corrected_report(self.fixture.bundle, self.reviews, self.parent)
        self.assertEqual(first, second)
        self.assertEqual(first['new_external_model_api_calls'], 0)
        self.assertEqual(parent['schema_version'], 1)
        self.assertNotIn('split_parent_events', parent)
        self.assertNotIn('split_segment_status_counts', parent['cases'][0]['process_dimensions']['interface_control'])


if __name__ == '__main__':
    unittest.main()
