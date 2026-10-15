import argparse
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from lakebench.__main__ import resume_sources


RESULT_FIELDS = ('trial model provider_only effort condition efficient invalid_action_policy '
    'explicit_action_schema token_limit_feedback max_output_tokens declared_budget budget_unit '
    'returned_decisions executed_actions rejected_actions stop_reason terminal_response_status '
    'comparison_scope recorded_cost_usd play_seconds recovery_segments progress_lower_percent '
    'progress_upper_percent review_coverage_percent auc_lower_percent auc_upper_percent '
    'completion_verified rubric_id rubric_version rubric_sha256 annotations_sha256 '
    'evidence_run_id evaluation_validity').split()


def valid_model_disposition(evaluation_validity):
    allowed = {'valid_model_trial', 'operator_error', 'infrastructure_failure', 'pending_recovery', 'review_required'}
    if evaluation_validity not in allowed:
        raise ValueError('Unknown evaluation-validity disposition')
    return evaluation_validity == 'valid_model_trial'


def reportable_model_result(row, evaluation_validity):
    if not valid_model_disposition(evaluation_validity):
        return False
    return row['comparison_scope'] in {'verified_completion', 'full_budget', 'early_stop',
                                      'recovered_verified_completion', 'recovered_full_budget', 'recovered_early_stop'}


def result_row(trial, folder, artifact_root=None):
    config = json.loads((folder/'config.json').read_text())
    audit = json.loads((folder/'audit.json').read_text())
    if not audit['integrity_verified']:
        raise ValueError('Do not publish quantitative results from an unverified trace')
    interrupted = audit.get('outcome_source') == 'interruption.json'
    summary = json.loads((folder/('progress.json' if interrupted else 'summary.json')).read_text())
    stop_reason = 'scheduler_interrupted' if interrupted else summary['status']
    metrics = json.loads((folder/'metrics-v1.json').read_text())
    if not metrics['review_complete']:
        raise ValueError('Finish review of the recorded trajectory before summarizing it as final')
    responses = [json.loads(line) for line in (folder/'responses.jsonl').read_text().splitlines()]
    returned = summary.get('decisions_received', summary['actions_executed'])
    completed = metrics['completion']['verified']
    sources = resume_sources(folder, artifact_root)
    recovered = len(sources) > 1
    declared_budget = config['steps']
    executed = summary['actions_executed']
    rejected = summary.get('invalid_actions', 0)
    cost = summary.get('estimated_cost_usd')
    play_seconds = summary.get('play_seconds')
    if recovered:
        declared_budget = sources[0][1]['steps']
        match_fields = ('model', 'provider_only', 'effort', 'condition', 'efficient',
                        'invalid_action_policy', 'explicit_action_schema', 'token_limit_feedback',
                        'max_output_tokens', 'history', 'crop', 'width', 'height', 'settle_ms', 'url')
        for source, ancestor_config in sources[:-1]:
            if any(ancestor_config.get(key) != config.get(key) for key in match_fields):
                raise ValueError('Recovered comparison mixes player or environment settings')
            ancestor_audit = json.loads((source/'audit.json').read_text())
            if not ancestor_audit['integrity_verified']:
                raise ValueError('Every recovery ancestor must pass integrity review')
            name = 'progress.json' if ancestor_audit.get('outcome_source') == 'interruption.json' else 'summary.json'
            ancestor_summary = json.loads((source/name).read_text())
            returned += ancestor_summary.get('decisions_received', ancestor_summary['actions_executed'])
            executed += ancestor_summary['actions_executed']
            rejected += ancestor_summary.get('invalid_actions', 0)
            prior_cost = ancestor_summary.get('estimated_cost_usd')
            cost = cost + prior_cost if cost is not None and prior_cost is not None else None
            prior_time = ancestor_summary.get('play_seconds')
            play_seconds = play_seconds + prior_time if play_seconds is not None and prior_time is not None else None
        if metrics['action_budget'] != declared_budget or metrics['decision_turns'] != returned or returned > declared_budget:
            raise ValueError('Cumulative metrics/counts do not match the original declared budget')
    last_status = responses[-1].get('status') if responses else None
    if completed is True:
        scope = 'verified_completion'
    elif not interrupted and summary['status'] == 'action_budget' and returned == declared_budget:
        scope = 'full_budget'
    elif interrupted or last_status == 'failed' or summary['status'] == 'error':
        scope = 'infrastructure_interrupted_prefix'
    else:
        scope = 'early_stop'
    if recovered:
        scope = 'recovered_' + scope
    return {
        'trial': trial, 'model': config.get('model'), 'provider_only': config.get('provider_only') or 'auto',
        'effort': config.get('effort') or 'provider_default', 'condition': config.get('condition'),
        'efficient': bool(config.get('efficient')), 'invalid_action_policy': config.get('invalid_action_policy','stop'),
        'explicit_action_schema': bool(config.get('explicit_action_schema')),
        'token_limit_feedback': bool(config.get('token_limit_feedback')), 'max_output_tokens': config.get('max_output_tokens'),
        'declared_budget': declared_budget, 'budget_unit': metrics['budget_unit'], 'returned_decisions': returned,
        'executed_actions': executed, 'rejected_actions': rejected,
        'stop_reason': stop_reason, 'terminal_response_status': last_status, 'comparison_scope': scope,
        'recorded_cost_usd': cost, 'play_seconds': play_seconds,
        'recovery_segments': len(sources) - 1,
        'progress_lower_percent': metrics['progress_at_review']['lower_percent'],
        'progress_upper_percent': metrics['progress_at_review']['upper_percent'],
        'review_coverage_percent': metrics['review_coverage_percent'],
        'auc_lower_percent': metrics['progress_auc']['lower_percent'],
        'auc_upper_percent': metrics['progress_auc']['upper_percent'],
        'completion_verified': completed, 'rubric_id': metrics['rubric_id'], 'rubric_version': metrics['rubric_version'],
        'rubric_sha256': metrics['rubric_sha256'], 'annotations_sha256': metrics['annotations_sha256'],
        'evidence_run_id': folder.name,
    }


def main():
    parser = argparse.ArgumentParser(description='Create a whitelisted result table, excluding raw errors, account IDs, and private paths')
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--artifact-root', type=Path, help='Explicit TRIAL/RUN export root for resume ancestry')
    parser.add_argument('--include-development-records', action='store_true',
                        help='Explicit audit export only: include invalid/incomplete attempts, not model-comparison results')
    args = parser.parse_args()
    if args.output.exists() or args.output.with_suffix('.csv').exists():
        parser.error('Output exists; preserve previous result tables')
    manifest = json.loads(args.manifest.read_text())
    rows = []
    for entry in manifest['runs']:
        validity = entry.get('evaluation_validity', 'review_required')
        disposition_eligible = valid_model_disposition(validity)
        if not disposition_eligible and not args.include_development_records:
            continue
        row = result_row(entry['trial'], Path(entry['run']), args.artifact_root)
        eligible = reportable_model_result(row, validity)
        row['evaluation_validity'] = validity
        if eligible or args.include_development_records:
            rows.append(row)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x') as output:
        output.write(json.dumps({'schema_version':1,'rows':rows,
            'report_scope':'development_audit' if args.include_development_records else 'reviewed_valid_model_trials',
            'limitations':['Pilot runs, not statistical significance estimates.',
                           'Operationally invalid or incomplete attempts are audit records, not model scores.',
                           'Recorded API cost is not an invoice total.']},indent=2,allow_nan=False)+'\n')
    with args.output.with_suffix('.csv').open('x',newline='') as output:
        writer = csv.DictWriter(output,fieldnames=RESULT_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    print(args.output.resolve())


if __name__ == '__main__':
    main()
