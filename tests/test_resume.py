from pathlib import Path
import unittest

from lakebench.resume import recovery_args
from lakebench.__main__ import replay_delay_ms


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.config = {'mode':'model', 'model':'deepseek/deepseek-v4.1-flash', 'resume_run':None,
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

    def test_registered_astra_run_is_recoverable_after_infrastructure_stop(self):
        import json, tempfile
        from pathlib import Path as P
        with tempfile.TemporaryDirectory() as directory:
            source = P(directory)
            # a returned transient failure as the final decision
            (source / 'responses.jsonl').write_text('\n'.join([
                json.dumps({'step': 0, 'status': 'completed', 'usage': {'cost': .03}}),
                json.dumps({'step': 1, 'status': 'failed',
                            'response_error': {'code': 'server_error', 'message': 'overloaded',
                                               'misalignment': None},
                            'usage': {}}),
            ]) + '\n')
            config = self.config | {'model': 'openai/gpt-6-astra', 'provider_only': 'openai'}
            summary = self.summary | {'status': 'model_no_action', 'estimated_cost_usd': None,
                                     'decisions_received': 2, 'total_tokens': 100}
            result = recovery_args(source, P('/tmp/new'), config, summary)
            # ceiling preserved from the journal, not the null aggregate
            self.assertAlmostEqual(result.estimated_cost_budget, 8 - .03)
            self.assertEqual(result.steps, 998)
            self.assertEqual(result.model, 'openai/gpt-6-astra')

    def test_model_stop_without_infrastructure_failure_is_not_recoverable(self):
        import json, tempfile
        from pathlib import Path as P
        with tempfile.TemporaryDirectory() as directory:
            source = P(directory)
            (source / 'responses.jsonl').write_text(
                json.dumps({'step': 0, 'status': 'failed',
                            'response_error': {'code': 'server_error', 'message': 'x'},
                            'usage': {}}) + '\n')
            summary = self.summary | {'status': 'model_no_action', 'estimated_cost_usd': None}
            with self.assertRaises(ValueError):
                recovery_args(source, P('/tmp/new'), self.config, summary)


class ReplayDelayTests(unittest.TestCase):
    def test_default_preserves_source_timing(self):
        self.assertEqual(replay_delay_ms(42.5), (42500.0, 0.0))

    def test_explicit_cap_records_omitted_time(self):
        self.assertEqual(replay_delay_ms(42.5, 5000), (5000, 37.5))
        self.assertEqual(replay_delay_ms(2, 5000), (2000.0, 0.0))

    def test_invalid_recorded_delay_is_rejected(self):
        for value in (-1, float('nan'), float('inf')):
            with self.subTest(value=value), self.assertRaises(ValueError):
                replay_delay_ms(value, 5000)


if __name__ == '__main__':
    unittest.main()
