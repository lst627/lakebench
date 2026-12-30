"""Unified command line: rollout, grade, diagnose.

    python -m lakebench rollout  --model astra --game the-lake
    python -m lakebench grade    runs/<id>            [--judge]
    python -m lakebench diagnose runs/<id> [...]
    python -m lakebench list

Credential handling: pass --env-file with OPENROUTER_API_KEY=... (default
./.env). Environment variables take precedence over the file. Rollout and the
optional LLM judge both read the same key.
"""
import argparse
import contextlib
from dataclasses import replace
import json
import os
import sys
from pathlib import Path

from . import games, models


def _add_common(parser):
    parser.add_argument('--model', help='model key: ' + ', '.join(sorted(models.MODELS)))
    parser.add_argument('--game', help='game key: ' + ', '.join(sorted(games.GAMES)))
    parser.add_argument('--env-file', type=Path, default=Path('.env'),
                        help='file containing OPENROUTER_API_KEY (default ./.env)')


def _resolve_model(args):
    model = models.lookup(args.model) if args.model else None
    if model is None:
        raise SystemExit('Error: --model is required (see --list)')
    provider = getattr(args, 'provider_only', None)
    if provider and provider != model.provider_only:
        if not getattr(args, 'allow_provider_override', False):
            raise SystemExit(
                f'Error: {model.key} is pinned to provider {model.provider_only!r}; '
                f'--provider-only {provider!r} would change the evaluated route. '
                'Use --allow-provider-override if you intend a new route.')
        model = replace(model, provider_only=provider)
    return model


def cmd_rollout(args):
    model = _resolve_model(args)
    game = games.lookup(args.game) if args.game else None
    if game is None:
        raise SystemExit('Error: --game is required (see --list)')
    if not os.environ.get('OPENROUTER_API_KEY') and not args.env_file.is_file():
        raise SystemExit(f'Error: no OPENROUTER_API_KEY in environment and {args.env_file} not found')
    if args.token_budget is None:
        # Retained requests can consume substantially more cumulative tokens than
        # stateless requests. Paradigm3 may reduce context via provider compaction;
        # keep its budget explicit in the recorded configuration.
        retained = args.harness in {'paradigm3', 'retain_all_history'} or args.memory == 'retained'
        args.token_budget = 400_000_000 if retained else 20_000_000

    argv = ['run', '--mode', 'model', '--url', game.url,
            '--model', model.model_id, '--provider-only', model.provider_only,
            '--effort', model.effort, '--env-file', str(args.env_file),
            '--condition', 'notes', '--efficient',
            '--invalid-action-policy', 'feedback',
            '--explicit-action-schema', '--token-limit-feedback',
            '--history', '12', '--steps', str(args.steps),
            '--minutes', str(args.minutes), '--token-budget', str(args.token_budget),
            '--max-output-tokens', '16384', '--api-timeout', '600',
            '--width', str(games.VIEWPORT[0]), '--height', str(games.VIEWPORT[1]),
            '--crop', *[str(v) for v in games.CROP],
            '--settle-ms', '750',
            '--setup-console', '--headless', '--setup-target', 'first-scene',
            '--memory', 'retained' if args.harness in {'paradigm3', 'retain_all_history'} else args.memory,
            '--harness', args.harness,
            '--output', str(args.output)]
    if args.memory_images is not None:
        argv += ['--memory-images', str(args.memory_images)]
    if args.estimated_cost_budget is not None:
        argv += ['--estimated-cost-budget', str(args.estimated_cost_budget)]
    if getattr(args, 'resume_run', None) is not None:
        argv += ['--resume-run', str(args.resume_run)]
    if getattr(args, 'resume_storage_from', None) is not None:
        argv += ['--resume-storage-from', str(args.resume_storage_from)]
    if getattr(args, 'replay_delay_cap_ms', None) is not None:
        argv += ['--replay-delay-cap-ms', str(args.replay_delay_cap_ms)]
    print(f'rollout: {model.key} ({model.model_id} via {model.provider_only}) on {game.title}')
    if getattr(args, 'resume_run', None) is not None:
        print('resume: compare the restored image with the source and enter the player confirmation interactively')
        _run_player(argv)
        return
    if not game.launch:
        print('No automated launch sequence is registered for this game; '
              'the setup console will wait for manual launch input.')
        _run_player(argv)
        return
    # Arles's loader timing varies: the two in-game clicks must be tied to
    # observed Continue/Play screens, not sent on a fixed schedule.
    launch_steps = game.launch[:4] if game.key == 'arles' else game.launch
    launch_input = []
    for step in launch_steps:
        if step[0] == 'wait':
            launch_input.append(json.dumps({'kind': 'wait', 'milliseconds': step[1]}))
        elif step[0] == 'click':
            launch_input.append(json.dumps({'kind': 'click', 'x': step[1], 'y': step[2]}))
        else:
            raise SystemExit(f'Error: unknown launch step {step!r} in game registry')
    launch_input.append('arles-fresh' if game.key == 'arles' else 'ready')
    print(f'launch: sending {len(launch_steps)} registered actions, then verified setup')
    _run_player(argv, stdin_text='\n'.join(launch_input) + '\n')


@contextlib.contextmanager
def _stdin_text(text):
    """Temporarily feed setup-console lines without changing the player module."""
    import io
    original = sys.stdin
    sys.stdin = io.StringIO(text)
    try:
        yield
    finally:
        sys.stdin = original


def _run_player(argv, stdin_text=None):
    from .__main__ import main as player_main

    original = sys.argv
    try:
        sys.argv = ['lakebench'] + argv
        if stdin_text is None:
            player_main()
        else:
            with _stdin_text(stdin_text):
                player_main()
    finally:
        sys.argv = original


def cmd_grade(args):
    """Outcome score, plus optional LLM process judgement."""
    from . import grade as grading
    run = Path(args.run).resolve()
    result = grading.grade_run(run, judge=args.judge, env_file=args.env_file,
                               model=args.judge_model, game=args.game,
                               judge_cap=args.judge_cap)
    print(json.dumps(result, indent=2))


def cmd_diagnose(args):
    """Process-skill profile, from stored judgements."""
    from . import diagnosis
    print(json.dumps(diagnosis.report(Path(args.run).resolve()), indent=2))


def cmd_list(args):
    print('player models:')
    for key in sorted(models.MODELS):
        m = models.MODELS[key]
        print(f'  {key:10s} {m.model_id:34s} provider={m.provider_only}')
    print('judges:')
    for key in sorted(models.JUDGES):
        judge = models.JUDGES[key]
        suffix = ' (default)' if key == models.DEFAULT_JUDGE else ''
        print(f'  {key:10s} {judge.model_id:34s} provider={judge.provider_only}{suffix}')
    print('games:')
    for key in sorted(games.GAMES):
        g = games.GAMES[key]
        print(f'  {key:10s} {g.title:26s} reference={g.reference_inputs} inputs')


def build_parser():
    parser = argparse.ArgumentParser(prog='lakebench', description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)

    r = sub.add_parser('rollout', help='play a game with a model and record the trajectory')
    _add_common(r)
    r.add_argument('--steps', type=int, default=1000, help='action budget (default 1000)')
    r.add_argument('--minutes', type=float, default=20000,
                   help='wall-clock play limit; a finite compatibility guard, not an ETA '
                        '(default 20000, matching the C2 protocol)')
    r.add_argument('--token-budget', type=int, default=None,
                   help='stop after this many cumulative tokens. Defaults are per-condition: '
                        '20000000 for stateless, 400000000 for retained; paradigm3 may compact '
                        'its history through OpenRouter')
    r.add_argument('--resume-run', type=Path, default=None,
                   help='continue a prior run. Stateless runs replay their recorded actions; a '
                        'retain_all_history run uses retained-conversation.json; paradigm3 uses '
                        'sinking-star-conversation.json.')
    r.add_argument('--resume-storage-from', type=Path, default=None,
                   help='load an ancestor run episode\'s saved browser storage before replay')
    r.add_argument('--replay-delay-cap-ms', type=int, default=None,
                   help='on resume, cap each replayed model-response delay in milliseconds; '
                        'preserve the original step timings and verify every checkpoint')
    r.add_argument('--estimated-cost-budget', type=float,
                   help='stop when reported spend reaches this many USD')
    r.add_argument('--provider-only', help='override the pinned provider route')
    r.add_argument('--allow-provider-override', action='store_true')
    r.add_argument('--harness', default='stateless',
                   help='harness name: stateless, paradigm3, or retain_all_history. '
                        'The latter two use retained conversation.')
    r.add_argument('--memory', choices=['stateless', 'retained'], default='stateless',
                   help='stateless (default) rebuilds each request from the window+note; '
                        'retained keeps a conversation per episode; paradigm3 can compact history '
                        'through OpenRouter. Encrypted reasoning is retained when provided.')
    r.add_argument('--memory-images', type=int, default=None, metavar='N',
                   help='retained memory: keep screenshots on only the newest N observations')
    r.add_argument('--output', type=Path, default=Path('runs'))
    r.set_defaults(func=cmd_rollout)

    g = sub.add_parser('grade', help='score outcome, and optionally process, for a recorded run')
    g.add_argument('run')
    g.add_argument('--judge', action='store_true', help='also run the LLM process judge')
    g.add_argument('--judge-model',
                   help='judge key from --list, or a registered judge model ID '
                        f'(default {models.DEFAULT_JUDGE})')
    g.add_argument('--game', help='game key, if not inferable from the run')
    g.add_argument('--env-file', type=Path, default=Path('.env'))
    g.add_argument('--judge-cap', type=float, default=None,
                   help='USD cap for --judge. Default sizes the cap to cover every '
                        'packet of the run (>= the legacy $15 floor); a smaller value '
                        'gives partial coverage, reported in the process summary.')
    g.set_defaults(func=cmd_grade)

    d = sub.add_parser('diagnose', help='report the six-skill profile for a judged run')
    d.add_argument('run')
    d.set_defaults(func=cmd_diagnose)

    l = sub.add_parser('list', help='list available models and games')
    l.set_defaults(func=cmd_list)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == '__main__':
    sys.exit(main())
