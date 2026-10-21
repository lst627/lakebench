from copy import deepcopy
import unittest

from lakebench.comparison import summarize_cases


class PilotComparisonTests(unittest.TestCase):
    def setUp(self):
        self.cases = [{'id':benchmark+'-'+model+'-'+game,'benchmark':benchmark,'game':game,'model':model,
                       'decisions':1000,'completion':{'verified':False}}
                      for benchmark in ['local','comparator'] for model in ['model-one','model-two'] for game in ['first','second']]

    def test_early_terminal_keeps_original_denominator(self):
        self.cases[0]['decisions'] = 767
        result = summarize_cases(self.cases)
        for benchmark in result['benchmarks']:
            self.assertEqual(benchmark['episodes'],4)
            self.assertTrue(all(row['assigned_episodes']==4 for row in benchmark['outcomes_by_budget']))
        self.assertIsNone(result['cross_game_milestone_average'])
        self.assertFalse(result['can_establish_benchmark_wide_difficulty_order'])

    def test_unknown_is_not_a_failed_episode(self):
        self.cases[0]['completion']['verified'] = None
        selected = next(row for row in summarize_cases(self.cases)['benchmarks'] if row['benchmark']=='local')
        self.assertEqual(selected['outcomes_by_budget'][-1]['success_rate_lower'],0)
        self.assertEqual(selected['outcomes_by_budget'][-1]['success_rate_upper'],.25)

    def test_positive_ending_uses_first_verified_decision(self):
        self.cases[0]['decisions'] = 180
        self.cases[0]['completion'] = {'verified':True,'actions_to_verified_completion':180}
        selected = next(row for row in summarize_cases(self.cases)['benchmarks'] if row['benchmark']=='local')
        self.assertEqual([row['reviewed_successes'] for row in selected['outcomes_by_budget']],[0,1,1,1])

    def test_missing_or_duplicate_cells_are_rejected(self):
        with self.assertRaises(ValueError):
            summarize_cases(self.cases[:-1])
        with self.assertRaises(ValueError):
            summarize_cases(self.cases+[deepcopy(self.cases[0])])

    def test_ending_outside_recorded_episode_is_rejected(self):
        self.cases[0]['decisions'] = 100
        self.cases[0]['completion'] = {'verified':True,'actions_to_verified_completion':150}
        with self.assertRaises(ValueError):
            summarize_cases(self.cases)

    def test_model_variants_are_not_merged(self):
        self.cases[0]['model'] = 'model-one-other-variant'
        with self.assertRaises(ValueError):
            summarize_cases(self.cases)

    def test_non_boolean_completion_and_invalid_counts_are_rejected(self):
        self.cases[0]['completion']['verified'] = 'false'
        with self.assertRaises(ValueError):
            summarize_cases(self.cases)
        self.cases[0]['completion']['verified'] = False
        self.cases[0]['decisions'] = 1001
        with self.assertRaises(ValueError):
            summarize_cases(self.cases)
