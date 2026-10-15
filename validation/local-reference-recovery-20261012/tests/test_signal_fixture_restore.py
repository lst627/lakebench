from pathlib import Path
import unittest

from scripts.restore_signal_fixture import ROOT, fixture_recovery_args


class SignalFixtureRestoreTests(unittest.TestCase):
    def setUp(self):
        self.config = {'mode':'manual', 'model':None, 'resume_run':None,
            'url':(ROOT / 'tests/fixture.html').as_uri(), 'steps':12, 'minutes':3,
            'token_budget':100000, 'crop':[100,80,600,400], 'settle_ms':750}
        self.summary = {'status':'interrupted', 'termination_signal':'SIGTERM',
            'actions_executed':1, 'play_seconds':80, 'total_tokens':0, 'estimated_cost_usd':0}

    def test_remaining_budgets_and_original_settings_are_preserved(self):
        args = fixture_recovery_args(Path('/tmp/source'), Path('/tmp/output'), self.config, self.summary)
        self.assertEqual(args.steps, 11)
        self.assertAlmostEqual(args.minutes * 60, 100)
        for key in ('url', 'mode', 'model', 'token_budget', 'crop', 'settle_ms'):
            self.assertEqual(getattr(args, key), self.config[key])
        self.assertIsNone(args.resume_storage_from)

    def test_real_games_models_and_invalid_prefixes_are_rejected(self):
        for change in ({'mode':'model'}, {'model':'any-model'}, {'url':'https://example.org/game'}, {'resume_run':'ancestor'}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                fixture_recovery_args(Path('/tmp/source'), Path('/tmp/output'), self.config | change, self.summary)
        for change in ({'status':'blocked'}, {'actions_executed':12}, {'actions_executed':True},
                       {'play_seconds':180}, {'play_seconds':float('nan')}, {'total_tokens':1}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                fixture_recovery_args(Path('/tmp/source'), Path('/tmp/output'), self.config, self.summary | change)
