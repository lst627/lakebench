from copy import deepcopy
from unittest.mock import patch
import unittest

import test_judge as fixtures

from lakebench.judge import report, save_review
from lakebench.judge_corrections import CorrectionSet, corrected_report, dimension_summary
from lakebench.judge_evidence import canonical, digest, read_json, write_json
from lakebench.judge_inspection import inspect


class OfflineCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.JudgeTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.manifest = self.fixture.prepare()
        for index in range(len(self.manifest['packets'])):
            verdict = self.fixture.verdict(index)
            if index == 0:
                verdict['events'][0]['puzzle_key'] = 'unassigned'
            save_review(self.fixture.bundle, verdict, 'original', 'human', 'not_blinded')
        self.reviews = self.fixture.bundle / 'reviews/original'
        self.inspection = inspect(self.fixture.bundle, self.reviews)
        self.packet, _, _ = self.fixture.packet(0)
        self.packet_id = self.packet['packet_id']
        self.record = read_json(self.reviews / (self.packet_id + '.json'))
        self.event = self.record['verdict']['events'][0]
        self.data = {
            'schema_version': 1, 'id': 'offline-test', 'reviewer': 'synthetic-test',
            'method': 'human', 'blinding': 'not_blinded', 'independent_adjudication': False,
            'review_scope': 'Synthetic fixtures only; no behavioral validity claim.',
            'bundle_manifest_sha256': self.inspection['bundle_manifest_sha256'],
            'judge_spec_sha256': self.manifest['spec_sha256'],
            'source_record_set_sha256': self.inspection['source_record_set_sha256'],
            'corrections': [],
        }

    def correction(self, **updates):
        frames = {frame['ref']: frame for frame in self.packet['frames']}
        result = {
            'packet_id': self.packet_id, 'event_index': 0,
            'source_event_sha256': digest(canonical(self.event)),
            'action': 'revise', 'puzzle_key': 'a',
            'reason': 'Synthetic evidence-linked grouping fixture, not a semantic gold label.',
            'evidence': [{'ref': reference, 'asset_sha256': frames[reference]['sha256']}
                         for reference in self.event['evidence_refs']],
        }
        result.update(updates)
        return result

    def run_report(self):
        return corrected_report(self.fixture.bundle, self.reviews, self.data)

    def test_supported_grouping_uses_existing_aggregation(self):
        self.data['corrections'] = [self.correction()]
        result = self.run_report()
        dimension = result['cases'][0]['process_dimensions']['interface_control']
        self.assertEqual(dimension['score_0_100'], 75)
        self.assertEqual(dimension['scored_opportunities'], 2)
        self.assertEqual(result['remaining_unassigned_events'], [])
        self.assertEqual(result['cases'][0]['offline_corrected_events'], 1)
        self.assertEqual(result['cases'][0]['original_judge_core_decisions'], 4)

    def test_unknown_group_stays_null_and_matches_original_report(self):
        result = self.run_report()
        original = report(self.fixture.bundle, 'original')
        for dimension, value in result['cases'][0]['process_dimensions'].items():
            self.assertEqual(value['score_0_100'], original['cases'][0]['process_dimensions'][dimension]['diagnostic_score_0_100'])
        self.assertEqual(len(result['remaining_unassigned_events']), 1)

    def test_explicit_zero_rating_is_not_treated_as_missing(self):
        self.data['corrections'] = [self.correction(score=0)]
        result = self.run_report()
        self.assertEqual(result['cases'][0]['process_dimensions']['interface_control']['score_0_100'], 37.5)
        self.assertEqual(result['corrections'][0]['before']['score'], 3)
        self.assertEqual(result['corrections'][0]['after']['score'], 0)
        self.assertEqual(read_json(self.reviews / (self.packet_id + '.json')), self.record)

    def test_withdrawal_keeps_unknown_explicit_not_zero(self):
        self.data['corrections'] = [self.correction(action='withdraw', puzzle_key=None, status='unobservable')]
        result = self.run_report()
        dimension = result['cases'][0]['process_dimensions']['interface_control']
        self.assertEqual(dimension['score_0_100'], 75)
        self.assertEqual(dimension['withdrawn_unobservable'], 1)
        self.assertEqual(dimension['scored_opportunities'], 1)
        self.assertEqual(dimension['window_status_counts'], {'unobservable': 1, 'scored': 1})

    def test_empty_dimension_is_not_perfect(self):
        value = self.run_report()['cases'][0]['process_dimensions']['clue_integration']
        self.assertIsNone(value['score_0_100'])
        self.assertIn('no_scored_opportunities', value['withheld_reasons'])

    def test_equal_puzzle_weight_not_event_weight(self):
        from collections import Counter
        events = [{'puzzle_key': 'a', 'score': 0}, {'puzzle_key': 'a', 'score': 0}, {'puzzle_key': 'b', 'score': 4}]
        self.assertEqual(dimension_summary(events, True, Counter())['score_0_100'], 50)
        self.assertIsNone(dimension_summary(events, False, Counter())['score_0_100'])

    def test_frozen_source_bindings_are_required(self):
        for key in ('bundle_manifest_sha256', 'judge_spec_sha256', 'source_record_set_sha256'):
            with self.subTest(key=key):
                changed = deepcopy(self.data)
                changed[key] = '0' * 64
                with self.assertRaisesRegex(ValueError, 'different source'):
                    corrected_report(self.fixture.bundle, self.reviews, changed)

    def test_duplicate_event_edit_is_rejected(self):
        self.data['corrections'] = [self.correction(), self.correction()]
        with self.assertRaisesRegex(ValueError, 'Duplicate correction'):
            self.run_report()

    def test_changed_event_hash_is_rejected(self):
        self.data['corrections'] = [self.correction(source_event_sha256='0' * 64)]
        with self.assertRaisesRegex(ValueError, 'event hash'):
            self.run_report()

    def test_changed_original_record_is_rejected(self):
        changed = deepcopy(self.record)
        changed['verdict']['events'][0]['rationale'] = 'Changed source annotation after the correction set was bound.'
        (self.reviews / (self.packet_id + '.json')).write_bytes(canonical(changed))
        with self.assertRaisesRegex(ValueError, 'different source'):
            self.run_report()

    def test_invented_group_or_evidence_is_rejected(self):
        self.data['corrections'] = [self.correction(puzzle_key='made_up_group')]
        with self.assertRaisesRegex(ValueError, 'undeclared puzzle'):
            self.run_report()
        correction = self.correction()
        correction['evidence'][0]['asset_sha256'] = '0' * 64
        self.data['corrections'] = [correction]
        with self.assertRaisesRegex(ValueError, 'fabricated or mismatched'):
            self.run_report()

    def test_future_evidence_is_rejected(self):
        correction = self.correction()
        later = next(frame for frame in self.packet['frames'] if frame['decision'] > self.event['end_decision'])
        correction['evidence'].append({'ref': later['ref'], 'asset_sha256': later['sha256']})
        self.data['corrections'] = [correction]
        with self.assertRaisesRegex(ValueError, 'Future evidence'):
            self.run_report()

    def test_invalid_scores_or_operation_fields_are_rejected(self):
        for correction in (self.correction(score=True), self.correction(score=5),
                           self.correction(action='withdraw'), self.correction(status='no_opportunity')):
            with self.subTest(correction=correction):
                with self.assertRaises(ValueError):
                    CorrectionSet.model_validate({**self.data, 'corrections': [correction]})

    def test_no_network_no_overwrite_and_no_raw_reasoning_export(self):
        self.data['corrections'] = [self.correction()]
        before = {path: path.read_bytes() for path in self.reviews.glob('*.json')}
        with patch('socket.create_connection', side_effect=AssertionError('Network forbidden')):
            first, second = self.run_report(), self.run_report()
        self.assertEqual(first, second)
        self.assertEqual(before, {path: path.read_bytes() for path in before})
        self.assertEqual(first['new_external_model_api_calls'], 0)
        serialized = canonical(first).decode()
        self.assertNotIn('Synthetic fixture changes its pixel', serialized)
        self.assertNotIn('public_action_note', serialized)
        output = self.fixture.root / 'derived.json'
        write_json(output, first)
        write_json(output, second)
        with self.assertRaises(FileExistsError):
            write_json(output, {'different': True})


if __name__ == '__main__':
    unittest.main()
