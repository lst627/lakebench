"""Inspect a recorded run's ending and optional annotations; judge its process."""
import json
from pathlib import Path

from . import games
from .judge_evidence import read_json


def run_outcome_detector(run, game_key, repository=None):
    """Apply a game's rule-based detector, when one is registered.

    Only completion is detected today; milestone labels stay reviewer
    annotations. A detector that has no spec for this game, or that cannot read
    the recording, returns a recorded reason rather than inventing a score.
    """
    repository = Path(repository or Path(__file__).resolve().parent.parent)
    spec_path = repository / 'rubrics' / 'core-five-v1-draft' / f'outcome-detector-{game_key}.json'
    if not spec_path.is_file():
        return {'status': 'not_implemented_for_game', 'detector': None}
    from . import outcome_detectors
    from .metrics import load_trajectory

    spec = read_json(spec_path)
    initial, records = load_trajectory(Path(run))
    scan = outcome_detectors.scan_episode(spec, Path(run), records, base_dir=repository)
    completion = scan.get('completion')
    return {'status': 'scan_completed', 'detector': f"{spec['id']}@{spec['version']}",
            'frames_evaluated': scan['frames_evaluated'],
            'completion_verified': (completion or {}).get('status') == 'verified',
            'completion_status': (completion or {}).get('status', 'not_covered'),
            'milestones': 'reviewer annotations only; this detector covers completion'}


def infer_game(run):
    """Guess the game from the run's own launch URL."""
    config = run / 'config.json'
    if config.is_file():
        url = read_json(config).get('url', '')
        for key, game in games.GAMES.items():
            if url == game.url:
                return key
    return None


def grade_run(run, judge=False, env_file=Path('.env'), model=None, game=None, sender=None, judge_cap=None):
    run = Path(run).resolve()
    summary_path = run / 'summary.json'
    if not summary_path.is_file():
        raise SystemExit(f'Error: {run} has no summary.json — is this a completed run?')
    summary = read_json(summary_path)
    game_key = game or infer_game(run)

    result = {'run': str(run), 'game': game_key, 'status': summary.get('status'),
              'decisions': summary.get('decisions_received'),
              'executed_inputs': summary.get('actions_executed'),
              'recorded_cost_usd': summary.get('estimated_cost_usd')}

    if game_key:
        try:
            result['outcome_detector'] = run_outcome_detector(run, game_key)
        except (ValueError, OSError) as error:
            result['outcome_detector'] = {'status': 'detector_failed', 'reason': str(error)[:500]}
    else:
        result['outcome_detector'] = {'status': 'unknown_game'}

    annotations = run / 'outcome-annotations.json'
    if annotations.is_file():
        result['outcome_annotations'] = str(annotations)
        result['note'] = ('Outcome annotations are reviewer supplied. For the current '
                          'deterministic milestone score, run lakebench.outcome_judge.')
    else:
        result['outcome_annotations'] = None
        result['note'] = ('No reviewer annotations found. For the current deterministic '
                          'milestone score, run lakebench.outcome_judge.')

    if judge:
        from . import judge_pipeline
        result['process'] = judge_pipeline.judge_run(
            run, env_file=env_file, judge_model=model, game=game_key, sender=sender,
            cap_usd=judge_cap)
    return result
