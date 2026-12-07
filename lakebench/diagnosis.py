"""Summarise the six-skill profile from stored judgements for one run."""
import json
import re
from pathlib import Path
from statistics import mean

from . import judge_pipeline
from .judge_evidence import read_json

DIMENSIONS = ('interface_control', 'state_tracking', 'clue_integration',
              'exploration_planning', 'error_recovery', 'verification_stopping')


def report(run):
    run = Path(run).resolve()
    verdicts = judge_pipeline.load_verdicts(run)
    if not verdicts:
        raise SystemExit(
            f'Error: no judge verdicts for {run}. Run `lakebench grade {run} --judge` first.')
    result = {'run': str(run), **profile_from_verdicts(verdicts)}
    # Report coverage so a partial judge pass is never read as whole-game.
    summary_path = run / 'summary.json'
    if summary_path.is_file():
        decisions = read_json(summary_path).get('decisions_received')
        if isinstance(decisions, int) and decisions > 0:
            intervals = []
            for verdict in verdicts:
                start, end = verdict.get('core_start'), verdict.get('core_end')
                if not isinstance(start, int) or not isinstance(end, int):
                    match = re.search(r'-d(\d{4})-(\d{4})', str(verdict.get('packet_id', '')))
                    if match:
                        start, end = map(int, match.groups())
                if isinstance(start, int) and isinstance(end, int) and 1 <= start <= end:
                    intervals.append((start, min(end, decisions)))
            covered = set()
            for start, end in intervals:
                covered.update(range(start, end + 1))
            if intervals:
                count = len(covered)
                missing = []
                gap_start = None
                for decision in range(1, decisions + 2):
                    if decision <= decisions and decision not in covered:
                        if gap_start is None:
                            gap_start = decision
                    elif gap_start is not None:
                        missing.append([gap_start, decision - 1])
                        gap_start = None
                result['coverage'] = {'decisions_covered': count,
                                      'unjudged_decision_ranges': missing,
                                      'decisions_total': decisions,
                                      'fraction': round(count / decisions, 4),
                                      'full': count == decisions,
                                      'warning': (None if count == decisions else
                                                  'Partial coverage: means exclude unjudged decisions.')}
    return result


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
