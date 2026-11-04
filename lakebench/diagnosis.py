"""Summarise the six-skill profile from stored judgements for one run."""
import json
from pathlib import Path
from statistics import mean

from . import judge_pipeline

DIMENSIONS = ('interface_control', 'state_tracking', 'clue_integration',
              'exploration_planning', 'error_recovery', 'verification_stopping')


def report(run):
    run = Path(run).resolve()
    verdicts = judge_pipeline.load_verdicts(run)
    if not verdicts:
        raise SystemExit(
            f'Error: no judge verdicts for {run}. Run `lakebench grade {run} --judge` first.')
    return {'run': str(run), **profile_from_verdicts(verdicts)}


def profile_from_verdicts(verdicts):
    """Aggregate per-dimension means from validated or stored verdicts."""
    events = [e for v in verdicts for e in v.get('events', [])]
    profile = {}
    for dimension in DIMENSIONS:
        scores = [e['score'] for e in events
                  if e['dimension'] == dimension and e.get('puzzle_key') != 'unassigned']
        profile[dimension] = {'scored': len(scores),
                              'mean_0_4': round(mean(scores), 2) if scores else None,
                              'diagnostic_score_0_100': round(25 * mean(scores), 1) if scores else None,
                              'not_scorable': not scores}
    return {'judge_packets': len(verdicts), 'events': len(events),
            'profile': profile,
            'note': 'Mean over scored opportunities, excluding events the judge left unassigned '
                    'to a puzzle. Not a whole-game ability estimate.'}
