"""Derive reviewer-style outcome annotations from judge outcome_suggestions.

This is the reproducible substitute for hand-annotating milestones: the judge
already emits, per packet, `outcome_suggestions` naming a rubric milestone id and
the hash-verified after-frame that evidences it. We roll those up per case into the
annotation schema `metrics.py` consumes.

Distinct from the *published* annotation files, which were frame-level reviews.
Both are recorded with their source so a report can state which it used.

Usage:
    python scripts/annotate_from_judge.py --bundle <bundle-webp> --reviewer <id> \
        --output <run>/outcome-annotations.json
"""
import argparse
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--bundle', type=Path, required=True)
    ap.add_argument('--reviewer', required=True)
    ap.add_argument('--case', help='source_id to annotate (required if bundle has >1 case)')
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--reviewed-through', type=int, required=True)
    a = ap.parse_args()

    bundle = a.bundle.resolve()
    manifest = json.loads((bundle / 'manifest.json').read_text())
    cases = manifest['cases']
    if a.case:
        cases = [c for c in cases if c['source_id'] == a.case]
    if len(cases) != 1:
        raise SystemExit(f'Select exactly one case (found {len(cases)})')

    case = cases[0]
    rubric_path = REPO / 'rubrics' / 'core-five-v1-draft' / f"{case['game']}.json"
    rubric = json.loads(rubric_path.read_text())

    # collect suggestions, first decision wins
    first = {}
    for path in sorted((bundle / 'reviews' / a.reviewer).glob('*.json')):
        record = json.loads(path.read_text())
        verdict = record.get('verdict', record)
        if verdict['case_id'] != case['case_id']:
            continue
        for s in verdict.get('outcome_suggestions', []):
            first.setdefault(s['milestone_id'], s)

    milestones = {}
    for m in rubric['milestones']:
        mid = m['id']
        if mid in first:
            s = first[mid]
            milestones[mid] = {
                'status': 'achieved',
                'evidence': {'action': s['decision'], 'image': f"{s['decision']:04d}-after.png"},
                'reason': f"judge outcome_suggestion: {s['rationale']}",
            }
        else:
            milestones[mid] = {
                'status': 'unknown',
                'reason': 'No judge outcome_suggestion for this milestone; absence is not disproof.',
            }

    annotations = {
        'rubric_id': rubric['id'],
        'rubric_version': rubric['version'],
        'reviewer': f'judge-derived from {a.reviewer} outcome_suggestions (not independent adjudication)',
        'adjudication': 'pending',
        'reviewed_through_action': a.reviewed_through,
        'review_provenance': {'basis': 'judge outcome_suggestions over hash-verified after-frames',
                              'bundle': str(bundle), 'reviewer': a.reviewer},
        'milestones': milestones,
        'completion': {'verified': False,
                       'reason': 'Ending is scored by the rule-based detector, not by suggestions.'},
    }
    a.output.write_text(json.dumps(annotations, indent=2) + '\n')
    achieved = sum(1 for v in milestones.values() if v['status'] == 'achieved')
    print(json.dumps({'case': case['source_id'], 'achieved': achieved,
                      'total': len(milestones), 'output': str(a.output)}, indent=2))


if __name__ == '__main__':
    main()
