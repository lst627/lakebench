from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from lakebench import cli


def args(resume):
    return SimpleNamespace(model='astra', game='the-mill', env_file=Path('/unused'),
        token_budget=1000, harness='stateless', memory='stateless', steps=2,
        minutes=1, output=Path('/tmp/unused-output'), memory_images=None,
        estimated_cost_budget=None, resume_run=Path('/saved/run') if resume else None,
        resume_storage_from=Path('/saved/run') if resume else None)


class ResumeStdinTest(TestCase):
    def test_provider_override_requires_opt_in_and_changes_route(self):
        request = args(False)
        request.provider_only = 'another-provider'
        with self.assertRaisesRegex(SystemExit, 'allow-provider-override'):
            cli._resolve_model(request)
        request.allow_provider_override = True
        with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'offline'}), \
             patch.object(cli, '_run_player') as player:
            cli.cmd_rollout(request)
        argv = player.call_args.args[0]
        self.assertEqual(argv[argv.index('--provider-only') + 1], 'another-provider')

    def test_retained_harness_names_select_retained_memory(self):
        for harness in ('paradigm3', 'retain_all_history'):
            with self.subTest(harness=harness):
                request = args(False)
                request.harness = harness
                with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'offline'}), \
                     patch.object(cli, '_run_player') as player:
                    cli.cmd_rollout(request)
                argv = player.call_args.args[0]
                self.assertEqual(argv[argv.index('--memory') + 1], 'retained')

    def test_resume_keeps_operator_stdin_for_restore_confirmation(self):
        with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'offline'}), \
             patch.object(cli, '_run_player') as player:
            cli.cmd_rollout(args(True))
        argv, kwargs = player.call_args
        self.assertIn('--resume-run', argv[0])
        self.assertNotIn('stdin_text', kwargs)

    def test_resume_forwards_explicit_replay_delay_cap(self):
        request = args(True)
        request.replay_delay_cap_ms = 5000
        with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'offline'}), \
             patch.object(cli, '_run_player') as player:
            cli.cmd_rollout(request)
        argv = player.call_args.args[0]
        self.assertEqual(argv[argv.index('--replay-delay-cap-ms') + 1], '5000')

    def test_fresh_start_still_sends_registered_launch_steps(self):
        with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'offline'}), \
             patch.object(cli, '_run_player') as player:
            cli.cmd_rollout(args(False))
        _, kwargs = player.call_args
        self.assertIn('"kind": "click"', kwargs['stdin_text'])
        self.assertTrue(kwargs['stdin_text'].endswith('ready\n'))

    def test_arles_waits_for_verified_launch_screens(self):
        request = args(False)
        request.game = 'arles'
        with patch.dict('os.environ', {'OPENROUTER_API_KEY': 'offline'}), \
             patch.object(cli, '_run_player') as player:
            cli.cmd_rollout(request)
        _, kwargs = player.call_args
        lines = kwargs['stdin_text'].splitlines()
        self.assertEqual(lines[-1], 'arles-fresh')
        self.assertEqual(len(lines), 5)
        self.assertNotIn('ready', lines)
