from pathlib import Path
import unittest

from lakebench.resume import recovery_args


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.config = {'mode':'model', 'model':'deepseek/test', 'resume_run':None,
            'invalid_action_policy':'feedback', 'steps':1000, 'token_budget':10000,
            'minutes':420, 'estimated_cost_budget':8, 'condition':'notes',
            'provider_only':'deepinfra/fp8', 'effort':'low', 'efficient':False,
            'history':12, 'max_output_tokens':16384, 'crop':[240,229,800,480]}
        self.summary = {'status':'error', 'decisions_received':499, 'total_tokens':1000,
                        'play_seconds':6000, 'estimated_cost_usd':.25}

    def test_remaining_budgets_and_player_settings(self):
        result = recovery_args(Path('/tmp/source'), Path('/tmp/new'), self.config, self.summary)
        self.assertEqual((result.steps, result.token_budget, result.minutes, result.estimated_cost_budget),
                         (501, 9000, 320, 7.75))
        for key in ('model','provider_only','effort','condition','efficient','history','max_output_tokens','crop'):
            self.assertEqual(getattr(result,key), self.config[key])
        self.assertEqual(result.resume_run, '/tmp/source')
        self.assertTrue(result.setup_console)
        self.assertFalse(result.skip_setup)
        self.assertEqual(self.config['steps'], 1000)

    def test_refuse_model_stops_unknown_cost_or_exhausted_budget(self):
        for updates in ({'status':'blocked'}, {'status':'action_budget'}, {'decisions_received':1000},
                        {'decisions_received':-1}, {'estimated_cost_usd':None},
                        {'estimated_cost_usd':float('nan')}, {'total_tokens':10000}, {'play_seconds':25200},
                        {'total_tokens':-1}, {'play_seconds':-1}, {'play_seconds':float('nan')}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                recovery_args(Path('/tmp/source'), Path('/tmp/new'), self.config, self.summary | updates)
        for updates in ({'model':'gpt/example'}, {'resume_run':'/tmp/ancestor'}, {'invalid_action_policy':'stop'}):
            with self.subTest(updates=updates), self.assertRaises(ValueError):
                recovery_args(Path('/tmp/source'), Path('/tmp/new'), self.config | updates, self.summary)


if __name__ == '__main__':
    unittest.main()
