"""Bind the owner's separate Lake judging allowance to the remote evidence and runtime."""
import argparse
import json
from pathlib import Path
import urllib.request

from lakebench.judge_api import implementation_digest, validate_approval
from lakebench.judge_evidence import digest, read_json, write_json
from lakebench.judge_evidence import canonical


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--owner-approval', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous-approval', type=Path)
    options = parser.parse_args()
    owner = read_json(options.owner_approval)
    if (owner.get('approved') is not True or owner.get('cap_usd') != 30
            or owner.get('scope') != 'two_existing_c2_lake_trajectories_judge_only'
            or not owner.get('owner_authorization')):
        raise PermissionError('Missing the separate owner-approved $30 Lake judging allowance')
    manifest = read_json(options.bundle / 'manifest.json')
    if (len(manifest['cases']) != 2 or len(manifest['packets']) != 250
            or {case['game'] for case in manifest['cases']} != {'the-lake'}
            or {case['conditions']['model'] for case in manifest['cases']}
            != {'deepseek/deepseek-v4.1-flash', 'qwen/qwen3.8-27b'}
            or any(case['stats']['returned_decisions'] != 1000 for case in manifest['cases'])):
        raise PermissionError('Evidence differs from the approved two full Lake trajectories')
    with urllib.request.urlopen('https://openrouter.ai/api/v1/models/google/gemini-3.8-flash/endpoints', timeout=30) as response:
        endpoints = json.load(response)
    route = next(endpoint for endpoint in endpoints['data']['endpoints'] if endpoint.get('tag') == 'google-ai-studio')
    prices = route['pricing']
    if (float(prices['prompt']) > 0.00000075 or float(prices['completion']) > 0.00000375
            or not {'structured_outputs', 'reasoning_effort'}.issubset(route['supported_parameters'])):
        raise PermissionError('Pinned judge price or capabilities differ from the approved estimate')
    first = [next(item['packet_id'] for item in manifest['packets'] if item['case_id'] == case['case_id'])
             for case in manifest['cases']]
    ordered = first + [item['packet_id'] for item in manifest['packets'] if item['packet_id'] not in first]
    approval = {
        'approved': True, 'scope': 'retrospective_judge_only',
        'owner_authorization': owner['owner_authorization'],
        'owner_approval_sha256': digest(options.owner_approval.read_bytes()),
        'bundle_path': str(options.bundle.resolve()),
        'bundle_manifest_sha256': digest((options.bundle / 'manifest.json').read_bytes()),
        'implementation_sha256': implementation_digest(),
        'judge_model': 'google/gemini-3.8-flash', 'provider_only': 'google-ai-studio',
        'expected_returned_models': ['google/gemini-3.8-flash', 'google/gemini-3.8-flash-20260902'],
        'reviewer_id': 'gemini38-flash-low-c2-lake-v1', 'schema_profile': 'gemini_subset_v1',
        'reasoning_effort': 'low', 'temperature': 1, 'max_output_tokens': 16384,
        'max_images_per_request': 32, 'max_request_bytes': 19000000,
        'timeout_seconds': 600, 'cap_usd': 30, 'max_request_usd': 0.20,
        'max_calls': 250, 'packet_ids': ordered,
        'provider_max_price': {'prompt': 0.75, 'completion': 3.75},
        'pricing_and_capability_review': 'Standard Google AI Studio route checked at binding; input $0.75/M and output $3.75/M ceilings, low reasoning, structured output. No fallback.',
        'separate_historical_judge_holds_usd': 2,
        'initial_validation_phase_new_calls': 2,
        'no_new_player_trials': True}
    if options.previous_approval:
        previous = read_json(options.previous_approval)
        approval['supersedes_policy_sha256'] = digest(canonical(previous))
        approval['previous_approval_path'] = str(options.previous_approval.resolve())
        approval['max_calls'] = 270
        approval['max_verdict_repairs'] = 2
        approval['explicit_validator_contract'] = True
    validate_approval(approval, options.bundle)
    write_json(options.output, approval)
    if not (options.bundle / 'endpoint-pricing-review.json').exists():
        write_json(options.bundle / 'endpoint-pricing-review.json', route)
    print(json.dumps({'approved_cap_usd': 30, 'packets': 250, 'first_validation_packets': first,
                      'historical_holds_are_separate': True, 'paid_calls': 0}), flush=True)


if __name__ == '__main__':
    main()
