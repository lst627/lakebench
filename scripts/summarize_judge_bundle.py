"""Summarize a judge bundle into the post's three tables, reproducibly.

Emits, per case:
  * outcome  -> "N of M milestones" from distinct outcome_suggestions, plus ending
  * process  -> six event-weighted means (0-4), excluding `unassigned` events
  * coverage -> judged packets / decisions, and rejections

Reads only stored verdicts; no API calls. Usage:
    python scripts/summarize_judge_bundle.py --bundle <bundle-webp> --reviewer <id> [--output out.json]
"""
import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

DIMENSIONS = ('interface_control', 'state_tracking', 'clue_integration',
              'exploration_planning', 'error_recovery', 'verification_stopping')


def load_verdicts(bundle, reviewer):
    out = []
    for path in sorted((bundle / 'reviews' / reviewer).glob('*.json')):
        record = json.loads(path.read_text())
        out.append(record['verdict'] if 'verdict' in record else record)
    return out


def summarize(bundle, reviewer):
    bundle = Path(bundle).resolve()
    manifest = json.loads((bundle / 'manifest.json').read_text())
    verdicts = load_verdicts(bundle, reviewer)
    by_case = defaultdict(list)
    for v in verdicts:
        by_case[v['case_id']].append(v)

    cases = []
    for case in manifest['cases']:
        cid = case['case_id']
        vs = by_case.get(cid, [])
        rubric_meta = case['outcome_rubric']
        total_milestones = rubric_meta['milestone_count']

        # outcome: distinct milestones the judge positively suggested
        reached = {}
        for v in vs:
            for s in v.get('outcome_suggestions', []):
                reached.setdefault(s['milestone_id'], s['decision'])
        ending = any(v.get('ending_visible') is True for v in vs)

        # process: event-weighted mean per dimension, excluding unassigned
        dims = {}
        for d in DIMENSIONS:
            scores = [e['score'] for v in vs for e in v.get('events', [])
                      if e['dimension'] == d and e.get('puzzle_key') != 'unassigned']
            dims[d] = {'mean_0_4': round(mean(scores), 2) if scores else None,
                       'scored_opportunities': len(scores)}

        # coverage: distinct core decisions reviewed / returned
        reviewed = set()
        for v in vs:
            pid = v['packet_id']
            pkt = next(p for p in manifest['packets'] if p['packet_id'] == pid)
            reviewed |= set(range(pkt['core_start'], pkt['core_end'] + 1))
        returned = case['stats']['returned_decisions']

        cases.append({
            'source_id': case['source_id'], 'game': case['game'],
            'player_model': case['conditions'].get('model'),
            'outcome': {'milestones_reached': len(reached), 'milestones_total': total_milestones,
                        'milestone_ids': sorted(reached), 'ending_visible': ending},
            'process': dims,
            'coverage': {'verdicts': len(vs), 'packets': sum(1 for p in manifest['packets'] if p['case_id'] == cid),
                         'core_decisions_reviewed': len(reviewed), 'returned_decisions': returned,
                         'fraction': round(len(reviewed) / returned, 4) if returned else None},
        })
    return {'bundle': str(bundle), 'reviewer': reviewer, 'cases': cases}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bundle', type=Path, required=True)
    ap.add_argument('--reviewer', required=True)
    ap.add_argument('--output', type=Path)
    a = ap.parse_args()
    r = summarize(a.bundle, a.reviewer)
    text = json.dumps(r, indent=2, allow_nan=False)
    if a.output:
        a.output.write_text(text + '\n')
        print(a.output)
    else:
        print(text)


if __name__ == '__main__':
    main()
