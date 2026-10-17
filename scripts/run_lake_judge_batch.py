"""Validate two priced judgments before continuing the approved full Lake pass."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path

from lakebench.judge import report
from lakebench.judge_api import run_approved
from lakebench.judge_evidence import read_json, write_json
from lakebench.judge_policy import revise_implementation_approval
from lakebench.spending import SpendLedger


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--approval', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, required=True)
    options = parser.parse_args()
    approval = read_json(options.approval)
    if approval.get('previous_approval_path'):
        print(json.dumps(revise_implementation_approval(options.bundle, approval['previous_approval_path'],
            options.approval, options.bundle / 'revision-terminal.json')), flush=True)
    manifest = read_json(options.bundle / 'manifest.json')
    packet_lengths = {item['packet_id']: item['core_end'] - item['core_start'] + 1
                      for item in manifest['packets']}

    def record_progress(packet_id):
        reviews = list((options.bundle / 'reviews' / approval['reviewer_id']).glob('*.json'))
        status = {'updated_at_utc': datetime.now(timezone.utc).isoformat(),
                  'last_reviewed_packet': packet_id, 'reviewed_packets': len(reviews),
                  'reviewed_core_decisions': sum(packet_lengths[path.stem] for path in reviews),
                  'total_core_decisions': 2000, 'adjudication': 'pending',
                  'liveness_requires_scheduler_verification': True}
        temporary = options.bundle / 'progress.json.tmp'
        temporary.write_text(json.dumps(status, indent=2) + '\n')
        temporary.replace(options.bundle / 'progress.json')
        print(json.dumps(status), flush=True)

    gate_path = options.bundle / 'initial-validation.json'
    if not gate_path.exists():
        initial_reviews = [options.bundle / 'reviews' / approval['reviewer_id'] / (identity + '.json')
                           for identity in approval['packet_ids'][:2]]
        for _ in range(2):
            if all(path.exists() for path in initial_reviews):
                break
            run_approved(options.bundle, options.approval, options.env_file,
                         max_new_reviews=1, on_review=record_progress)
        if not all(path.exists() for path in initial_reviews):
            raise ValueError('Initial judgment validation did not complete')
        receipts = [read_json(options.bundle / 'api-receipts' / (read_json(path).get('api_receipt_id', identity) + '.json'))
                    for path, identity in zip(initial_reviews, approval['packet_ids'][:2])]
        models = {receipt['returned_model'] for receipt in receipts}
        if not models <= {'google/gemini-3.8-flash', 'google/gemini-3.8-flash-20260902'}:
            raise ValueError('Judge identity differs from the reviewed model')
        policy = read_json(options.bundle / 'api-policy.json')
        accounting = SpendLedger(options.bundle / 'judge-ledger.sqlite', policy['policy_sha256']).snapshot()
        projected = accounting['settled_nano_usd'] / 1e9 + sum(receipt['usage']['cost'] for receipt in receipts) * (len(approval['packet_ids']) - 2) / 2
        if accounting['held_nano_usd'] or projected + approval['max_request_usd'] > approval['cap_usd']:
            raise ValueError('Initial usage does not support completing the pass within the approved cap')
        write_json(gate_path, {'validated_initial_packets': approval['packet_ids'][:2],
            'projection_usd_from_initial_two': projected,
            'validation': 'Schema, evidence-reference validity, returned model identity and priced accounting',
            'independent_semantic_adjudication': 'pending', 'cap_usd': approval['cap_usd']})
        print(json.dumps({'phase': 'initial_validation_passed', 'projected_usd': projected,
                          'adjudication': 'pending'}), flush=True)
    try:
        result = run_approved(options.bundle, options.approval, options.env_file, on_review=record_progress)
    finally:
        current = report(options.bundle, approval['reviewer_id'])
        (options.bundle / 'current-report.json').write_text(json.dumps(current, indent=2) + '\n')
    print(json.dumps({'phase': 'judge_dispatch_finished', **result}), flush=True)
    if not all(case['full_core_coverage'] for case in current['cases']):
        raise ValueError('Judge dispatch ended without full decision coverage')


if __name__ == '__main__':
    main()
