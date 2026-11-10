"""Summarise the six-skill profile from stored judgements for one run."""
import json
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
            covered = 0
            for v in verdicts:
                covered = max(covered, int(v.get('core_end') or 0))
            if not covered:  # fall back to packet-id parsing
                import re
                for v in verdicts:
                    m = re.search(r'-d(\d{4})-(\d{4})', str(v.get('packet_id', '')))
                    if m:
                        covered = max(covered, int(m.group(2)))
            if covered:
                result['coverage'] = {'decisions_covered': min(covered, decisions),
                                      'decisions_total': decisions,
                                      'fraction': round(min(covered, decisions) / decisions, 4),
                                      'full': covered >= decisions,
                                      'warning': (None if covered >= decisions else
                                                  'Partial coverage: means cover only the judged '
                                                  'prefix of the run and are biased toward that phase.')}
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
