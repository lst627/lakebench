import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import re
from statistics import mean

from .judge_contract import DIMENSIONS, JudgeVerdict, SYSTEM_PROMPT, validate_verdict
from .judge_evidence import digest, load_packet, prepare, read_json, write_json


def judge_spec(repository):
    rubric = read_json(Path(repository) / 'rubrics/core-five-v1-draft/process.json')
    return {'version': 'retrospective-judge-0.2.0', 'system_prompt': SYSTEM_PROMPT,
            'process_rubric': rubric, 'verdict_schema': JudgeVerdict.model_json_schema(),
            'no_private_reasoning': True, 'outcomes_require_adjudication': True}


def reviewer_directory(bundle, reviewer):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,79}', reviewer):
        raise ValueError('Reviewer identity must be a short filename-safe identifier')
    root = Path(bundle).resolve()
    directory = root / 'reviews' / reviewer
    if not directory.resolve().is_relative_to(root):
        raise ValueError('Reviewer directory escapes bundle')
    return directory


def save_review(bundle, data, reviewer, method, blinding, postprocessing=None, api_receipt_id=None):
    if method not in {'interactive_llm', 'api_llm', 'human'} or blinding not in {'identity_masked', 'not_blinded'}:
        raise ValueError('Declare the real reviewer method and blinding limitations')
    packet, packet_hash, _ = load_packet(bundle, data['packet_id'])
    verdict = validate_verdict(data, packet, packet_hash)
    directory = reviewer_directory(bundle, reviewer)
    directory.mkdir(mode=0o700, exist_ok=True)
    previous = next(directory.glob('*.json'), None)
    if previous is not None:
        prior = read_json(previous)
        if (prior['method'], prior['blinding']) != (method, blinding):
            raise ValueError('Use a distinct reviewer identity when method or blinding changes')
    record = {'schema_version': 1, 'reviewer': reviewer, 'method': method, 'blinding': blinding,
              'adjudication': 'pending', 'packet_sha256': packet_hash, 'verdict': verdict}
    if postprocessing is not None:
        record['postprocessing'] = postprocessing
    if api_receipt_id is not None:
        record['api_receipt_id'] = api_receipt_id
    write_json(directory / (packet['packet_id'] + '.json'), record)
    return record


def reviews_for(bundle, reviewer):
    directory = reviewer_directory(bundle, reviewer)
    if not directory.exists():
        return []
    manifest = read_json(Path(bundle) / 'manifest.json')
    known = {item['packet_id'] for item in manifest['packets']}
    result = []
    for file in sorted(directory.glob('*.json')):
        record = read_json(file)
        if record['reviewer'] != reviewer or record.get('adjudication') != 'pending':
            raise ValueError('Unknown reviewer/adjudication record format')
        packet_id = record['verdict']['packet_id']
        if packet_id not in known or file.name != packet_id + '.json':
            raise ValueError('Unexpected review file')
        packet, packet_hash, _ = load_packet(bundle, packet_id)
        if record['packet_sha256'] != packet_hash:
            raise ValueError('Review evidence digest mismatch')
        validate_verdict(record['verdict'], packet, packet_hash)
        result.append((record, packet))
    return result


def report(bundle, reviewer):
    manifest = read_json(Path(bundle) / 'manifest.json')
    spec = read_json(Path(bundle) / 'judge-spec.json')
    records = reviews_for(bundle, reviewer)
    results = []
    for case in manifest['cases']:
        selected = [(record, packet) for record, packet in records if packet['case_id'] == case['case_id']]
        reviewed = set()
        executed = set()
        events = []
        statuses = {dimension: Counter() for dimension in DIMENSIONS}
        suggestions = []
        recovery_context_complete = bool(selected)
        for record, packet in selected:
            core = set(range(packet['core_start'], packet['core_end'] + 1))
            if reviewed & core:
                raise ValueError('Overlapping core windows would duplicate scores')
            reviewed |= core
            executed |= {entry['decision'] for entry in packet['untrusted_trajectory_data']
                         if entry['decision'] in core and entry['executed'] and entry['action'].get('kind') in {'click', 'drag', 'key', 'wait'}}
            events.extend(record['verdict']['events'])
            for status in record['verdict']['dimensions']:
                statuses[status['dimension']][status['status']] += 1
                if status['dimension'] == 'error_recovery' and (status['status'] == 'unobservable' or not status['context_sufficient']):
                    recovery_context_complete = False
            suggestions.extend({'packet_id': packet['packet_id'], 'adjudicated': False, **item}
                               for item in record['verdict']['outcome_suggestions'])
        dimensions = {}
        for dimension in DIMENSIONS:
            applicable = [event for event in events if event['dimension'] == dimension]
            puzzles = defaultdict(list)
            for event in applicable:
                puzzles[event['puzzle_key']].append(event['score'])
            score = 25 * mean(mean(scores) for scores in puzzles.values()) if puzzles and 'unassigned' not in puzzles else None
            dimensions[dimension] = {'diagnostic_score_0_100': score, 'scored_opportunities': len(applicable),
                'puzzle_groups': len(puzzles), 'unassigned_opportunities': len(puzzles.get('unassigned', [])),
                'score_distribution_0_4': dict(Counter(event['score'] for event in applicable)),
                'window_status_counts': dict(statuses[dimension])}
        repeats = {decision for event in events for decision in event['unjustified_repeat_decisions']}
        ui_attempts = {decision for event in events for decision in event['ui_attempt_decisions']}
        ui_success = {decision for event in events for decision in event['ui_success_decisions']}
        stats = case['stats']
        declared_packet = next(item for item in manifest['packets'] if item['case_id'] == case['case_id'])
        packet_rubric = load_packet(bundle, declared_packet['packet_id'])[0]['outcome_rubric']
        outcomes = case.get('outcomes')
        if outcomes is not None and (outcomes['rubric_id'], outcomes['rubric_version']) != (packet_rubric['id'], packet_rubric['version']):
            raise ValueError('Outcome scores must use the current packet rubric')
        results.append({'case_id': case['case_id'], 'source_id': case['source_id'], 'game': case['game'],
            'player_model': case['conditions'].get('model'), 'provider_only': case['conditions'].get('provider_only'),
            'efficient_prompt': case['conditions'].get('efficient'), 'scope': case['evaluation_scope'],
            'player_conditions': {key: case['conditions'].get(key) for key in
                ('condition', 'effort', 'efficient', 'history', 'max_output_tokens', 'invalid_action_policy',
                 'explicit_action_schema', 'token_limit_feedback', 'settle_ms', 'width', 'height', 'crop')},
            'returned_decisions': stats['returned_decisions'], 'executed_inputs': stats['executed_inputs'],
            'rejected_decisions': stats['rejected_decisions'], 'verified_image_hashes': case['hashes_verified'],
            'adjacent_identical_action_candidates': len(stats['adjacent_identical_action_candidate_decisions']),
            'identical_action_and_before_image_candidates': len(stats['adjacent_identical_action_and_before_hash_candidates']),
            'longest_identical_action_streak': stats['longest_identical_action_streak'],
            'candidate_counts_are_not_mistake_scores': True,
            'outcome_rubric': {'id': packet_rubric['id'], 'version': packet_rubric['version'],
                              'status': packet_rubric.get('status', 'draft'), 'milestone_count': len(packet_rubric['milestones'])},
            'outcome_scoring_status': 'provisional_current_rubric' if outcomes is not None else 'not_scored_under_current_rubric',
            'outcomes': outcomes,
            'recorded_player_cost_usd': case['recorded_player_cost_usd'],
            'reviewed_packets': len(selected), 'reviewed_core_decisions': len(reviewed),
            'core_decision_coverage_percent': 100 * len(reviewed) / stats['returned_decisions'],
            'full_core_coverage': len(reviewed) == stats['returned_decisions'],
            'process_scope': 'unadjudicated_window_diagnostics_not_whole_run_ability_estimate',
            'process_dimensions': dimensions,
            'llm_labeled_repeat_inputs': len(repeats),
            'repeat_rate_among_reviewed_inputs': len(repeats) / len(executed) if executed and recovery_context_complete else None,
            'repeat_rate_context_complete': recovery_context_complete,
            'reviewable_ui_attempts': len(ui_attempts), 'llm_labeled_ui_successes': len(ui_success),
            'ui_attempt_label_coverage_of_reviewed_inputs_percent': 100 * len(ui_attempts) / len(executed) if executed else None,
            'ui_success_rate_in_reviewed_opportunities': len(ui_success) / len(ui_attempts) if ui_attempts else None,
            'new_outcome_suggestions_not_adjudicated': suggestions})
    ledger_path = Path(bundle) / 'judge-ledger.sqlite'
    if ledger_path.exists():
        from .spending import SpendLedger
        policy = read_json(Path(bundle) / 'api-policy.json')
        snapshot = SpendLedger(ledger_path, policy['policy_sha256']).snapshot()
        accounting = {'pipeline_requests': len(snapshot['attempts']), 'cap_usd': snapshot['cap_nano_usd'] / 1e9,
                      'settled_usd': snapshot['settled_nano_usd'] / 1e9,
                      'held_usd': snapshot['held_nano_usd'] / 1e9, 'halted': snapshot['halted']}
    elif any(record['method'] == 'api_llm' for record, _ in records):
        accounting = {'pipeline_requests': 0, 'settled_usd': None, 'held_usd': None,
                      'note': 'Imported API judgments have no local billing ledger; cost is unknown, not zero'}
    else:
        accounting = {'pipeline_requests': 0, 'settled_usd': 0, 'held_usd': 0,
                      'note': 'No separate judge API calls in this bundle; this does not clear other campaign liabilities. Interactive assistant inference costs are not metered by LakeBench'}
    configuration = {'model_identity': 'not_recorded_for_imported_or_interactive_review'}
    policy_path = Path(bundle) / 'api-policy.json'
    if policy_path.exists():
        approval = read_json(policy_path)['approval']
        if approval['reviewer_id'] == reviewer:
            configuration = {key: approval.get(key) for key in ('judge_model', 'provider_only', 'temperature',
                            'reasoning_effort', 'max_output_tokens', 'implementation_sha256')}
            configuration['schema_profile'] = approval.get('schema_profile', 'full')
            configuration['provider_max_price'] = approval.get('provider_max_price')
    return {'schema_version': 1, 'analysis': 'retrospective_hybrid_judge_pilot',
            'bundle_manifest_sha256': digest((Path(bundle) / 'manifest.json').read_bytes()),
            'judge_spec_sha256': manifest['spec_sha256'],
            'process_rubric_id': spec['process_rubric']['id'], 'process_rubric_version': spec['process_rubric']['version'],
            'judge_configuration': configuration,
            'reviewer': reviewer, 'review_methods': sorted({record['method'] for record, _ in records}),
            'reference_normalized_packets': sum(bool(record.get('postprocessing')) for record, _ in records),
            'blinding': sorted({record['blinding'] for record, _ in records}),
            'external_judge_accounting': accounting,
            'final_controlled_comparison': False, 'cases': results,
            'limitations': ['Sampled/targeted diagnostics are not whole-run process scores.',
                            'Outcome suggestions and process labels require independent adjudication.',
                            'Absence of an opportunity is N/A, not a perfect or zero score.',
                            'Only current packet-rubric outcomes are reported; archived scores are not substituted.',
                            'Cross-model comparisons require checking player conditions and paired game coverage; these retrospective results are not a controlled ranking.',
                            'Action repetition candidates are not semantic error judgments.']}


def agreement(bundle, first_reviewer, second_reviewer):
    def indexed(reviewer):
        return {(packet['case_id'], event['dimension'], event['anchor_decision']): event['score']
                for record, packet in reviews_for(bundle, reviewer) for event in record['verdict']['events']}
    first, second = indexed(first_reviewer), indexed(second_reviewer)
    result = {}
    for dimension in DIMENSIONS:
        first_keys = {key for key in first if key[1] == dimension}
        second_keys = {key for key in second if key[1] == dimension}
        shared = sorted(first_keys & second_keys)
        pairs = [(first[key], second[key]) for key in shared]
        score = None
        exact = None
        if pairs:
            exact = mean(left == right for left, right in pairs)
            observed = mean(abs(left - right) / 4 for left, right in pairs)
            left_counts = Counter(left for left, _ in pairs)
            right_counts = Counter(right for _, right in pairs)
            expected = sum(left_count * right_count * abs(left - right) / 4
                           for left, left_count in left_counts.items() for right, right_count in right_counts.items()) / len(pairs) ** 2
            score = 1 - observed / expected if expected else None
        result[dimension] = {'matched_opportunities': len(pairs), 'first_only': len(first_keys - second_keys),
            'second_only': len(second_keys - first_keys), 'exact_agreement': exact, 'linear_weighted_kappa': score}
    return {'reviewers': [first_reviewer, second_reviewer], 'dimensions': result,
            'limitation': 'Agreement is conditional on matched anchors; unmatched opportunity detection is reported separately.'}


def main():
    parser = argparse.ArgumentParser(description='Evidence-bound, opt-in LLM judging of recorded trajectories')
    commands = parser.add_subparsers(dest='command', required=True)
    preparation = commands.add_parser('prepare')
    preparation.add_argument('--manifest', required=True, type=Path)
    preparation.add_argument('--workspace', required=True, type=Path)
    preparation.add_argument('--output', required=True, type=Path)
    preparation.add_argument('--window-size', type=int, default=8)
    preparation.add_argument('--context', type=int, default=2)
    preparation.add_argument('--retrieval-context', type=int, default=0)
    preparation.add_argument('--sample-windows', type=int, default=3)
    preparation.add_argument('--full', action='store_true')
    preparation.add_argument('--seed', type=int, default=20261014)
    importing = commands.add_parser('import-review')
    importing.add_argument('--bundle', required=True, type=Path)
    importing.add_argument('--verdict', required=True, type=Path)
    importing.add_argument('--reviewer', required=True)
    importing.add_argument('--method', required=True, choices=['interactive_llm', 'api_llm', 'human'])
    importing.add_argument('--blinding', required=True, choices=['identity_masked', 'not_blinded'])
    reporting = commands.add_parser('report')
    reporting.add_argument('--bundle', required=True, type=Path)
    reporting.add_argument('--reviewer', required=True)
    reporting.add_argument('--output', required=True, type=Path)
    comparison = commands.add_parser('agreement')
    comparison.add_argument('--bundle', required=True, type=Path)
    comparison.add_argument('--first', required=True)
    comparison.add_argument('--second', required=True)
    comparison.add_argument('--output', required=True, type=Path)
    api = commands.add_parser('api-run')
    api.add_argument('--bundle', required=True, type=Path)
    api.add_argument('--approval', required=True, type=Path)
    api.add_argument('--env-file', type=Path, default=Path('/dev/null'))
    api.add_argument('--limit-new-calls', type=int)
    api.add_argument('--skip-invalid', action='store_true',
                     help='record a rejected verdict and continue, instead of aborting the batch')
    information = commands.add_parser('api-info')
    information.add_argument('--bundle', required=True, type=Path)
    args = parser.parse_args()
    if args.command == 'prepare':
        repository = Path(__file__).resolve().parent.parent
        bundle = prepare(args.manifest, args.workspace, repository, args.output, judge_spec(repository),
                         args.window_size, args.context, None if args.full else args.sample_windows, args.seed,
                         args.retrieval_context)
        print(json.dumps({'cases': len(bundle['cases']), 'packets': len(bundle['packets']),
                          'source_decisions': sum(case['stats']['returned_decisions'] for case in bundle['cases']),
                          'judge_api_calls': 0, 'output': str(args.output)}))
    elif args.command == 'import-review':
        record = save_review(args.bundle, read_json(args.verdict), args.reviewer, args.method, args.blinding)
        print(json.dumps({'packet': record['verdict']['packet_id'], 'adjudication': record['adjudication']}))
    elif args.command == 'report':
        write_json(args.output, report(args.bundle, args.reviewer))
        print(args.output)
    elif args.command == 'agreement':
        write_json(args.output, agreement(args.bundle, args.first, args.second))
        print(args.output)
    elif args.command == 'api-info':
        from .judge_api import implementation_digest
        manifest = read_json(args.bundle / 'manifest.json')
        print(json.dumps({'approved': False, 'scope': 'retrospective_judge_only',
            'bundle_path': str(args.bundle.resolve()),
            'bundle_manifest_sha256': digest((args.bundle / 'manifest.json').read_bytes()),
            'implementation_sha256': implementation_digest(),
            'packet_ids': [item['packet_id'] for item in manifest['packets']],
            'planned_requests': len(manifest['packets']),
            'image_references_before_within_request_deduplication': sum(item['image_count'] for item in manifest['packets']),
            'model_provider_cap_and_pricing_review_still_required': True}, indent=2))
    else:
        from .judge_api import run_approved
        print(json.dumps(run_approved(args.bundle, args.approval, args.env_file,
                                      max_new_calls=args.limit_new_calls,
                                      skip_invalid=args.skip_invalid)))


if __name__ == '__main__':
    main()
