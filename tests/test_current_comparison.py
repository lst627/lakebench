import json
from pathlib import Path
import unittest


class CurrentComparisonTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.repository = Path(__file__).resolve().parents[1]
        cls.manifest = json.loads((cls.repository / 'experiments/current-rubric-comparison-v1.json').read_text())
        cls.report = json.loads((cls.repository / 'reports/current-rubric-comparison-2026-10-14.json').read_text())

    def test_same_models_are_targeted_on_both_games(self):
        self.assertEqual(set(self.manifest['target_matrix']['models']),
                         {'deepseek/deepseek-v4.1-flash', 'qwen/qwen3.8-27b'})
        self.assertEqual(set(self.manifest['target_matrix']['games']), {'the-lake', 'arles'})
        self.assertTrue(self.manifest['target_matrix']['paired_games_required'])
        self.assertFalse(self.manifest['player_runs_authorized'])
        self.assertFalse(self.manifest['judge_api_spending_authorized'])

    def test_results_use_only_current_rubrics(self):
        for case in self.report['cases']:
            self.assertTrue(case['outcome_rubric']['id'].startswith('lakebench-core-'))
            self.assertEqual(case['outcomes']['rubric_id'], case['outcome_rubric']['id'])
            self.assertEqual(case['outcomes']['rubric_version'], case['outcome_rubric']['version'])
            self.assertEqual(case['outcomes']['adjudication'], 'pending')
            self.assertNotIn('historical_outcomes_unchanged', case)
        for run in self.manifest['runs']:
            annotation = json.loads((self.repository / run['outcome_annotations']).read_text())
            rubric = json.loads((self.repository / run['draft_outcome_rubric']).read_text())
            self.assertEqual(annotation['rubric_id'], rubric['id'])
            self.assertEqual(set(annotation['milestones']), {item['id'] for item in rubric['milestones']})

    def test_new_outcome_bounds_recompute_from_current_weights(self):
        for case in self.report['cases']:
            milestones = case['outcomes']['milestones']
            total = sum(item['weight'] for item in milestones)
            achieved = sum(item['weight'] for item in milestones if item['status'] == 'achieved')
            unknown = sum(item['weight'] for item in milestones if item['status'] == 'unknown')
            bounds = case['outcomes']['progress_at_review']
            self.assertAlmostEqual(bounds['lower_percent'], 100 * achieved / total)
            self.assertAlmostEqual(bounds['upper_percent'], 100 * (achieved + unknown) / total)
            self.assertFalse(case['outcomes']['completion']['verified'])

    def test_missing_operational_cell_is_not_a_result(self):
        cells = {(case['player_model'], case['game']) for case in self.report['cases']}
        self.assertEqual(len(cells), 3)
        self.assertNotIn(('qwen/qwen3.8-27b', 'the-lake'), cells)
        self.assertEqual(self.manifest['missing_cells'][0]['status'], 'not_scored')
        arles = [case for case in self.report['cases'] if case['game'] == 'arles']
        self.assertEqual({case['efficient_prompt'] for case in arles}, {False, True})
        self.assertFalse(self.report['final_controlled_comparison'])

    def test_sampled_process_coverage_and_terminal_accounting_are_explicit(self):
        self.assertEqual(sum(case['verified_image_hashes'] for case in self.report['cases']), 4334)
        for case in self.report['cases']:
            self.assertFalse(case['full_core_coverage'])
            self.assertLess(case['reviewed_core_decisions'], case['returned_decisions'])
        qwen = next(case for case in self.report['cases'] if case['player_model'] == 'qwen/qwen3.8-27b')
        self.assertEqual((qwen['returned_decisions'], qwen['executed_inputs']), (167, 166))
        self.assertEqual(qwen['reviewed_core_decisions'], 31)
        self.assertEqual(qwen['process_dimensions']['verification_stopping']['scored_opportunities'], 1)
        self.assertEqual(qwen['process_dimensions']['verification_stopping']['diagnostic_score_0_100'], 0)


if __name__ == '__main__':
    unittest.main()
