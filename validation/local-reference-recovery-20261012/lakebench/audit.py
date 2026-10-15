import argparse
import base64
import hashlib
import json
import math
from pathlib import Path

from .core import Action, feedback_request_payload, point, provider_preferences, request_messages


def read_lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def artifact(folder, name):
    if not isinstance(name, str) or Path(name).name != name:
        raise ValueError("Unsafe artifact filename")
    path = (folder / name).resolve()
    if not path.is_relative_to(folder.resolve()):
        raise ValueError("Artifact escapes run directory")
    return path


def audit_response_journals(folder, config, summary, responses):
    issues = []
    checked = 0
    expected_names = {f'{index:04d}-returned-response.json' for index in range(len(responses))}
    actual_names = {path.name for path in folder.glob('*-returned-response.json')}
    for name in sorted(actual_names - expected_names):
        issues.append(f'unnormalized_returned_response:{name}')
    for index, response in enumerate(responses):
        name = f'{index:04d}-returned-response.json'
        if name not in actual_names:
            issues.append(f'missing_returned_response:{index}')
            continue
        try:
            journal = json.loads(artifact(folder, name).read_text())
            request = json.loads(artifact(folder, f'{index:04d}-request.json').read_text())
            image = artifact(folder, f'{index:04d}-before.png').read_bytes()
            messages = [{'role': 'system', 'content': request['system']}, {'role': 'user', 'content': [
                {'type': 'input_text', 'text': json.dumps(request['state'])},
                {'type': 'input_image', 'image_url': 'data:image/png;base64,' + base64.b64encode(image).decode(), 'detail': 'high'}]}]
            payload = feedback_request_payload(config['model'], messages, config['max_output_tokens'],
                                               config.get('effort'), config.get('provider_only'))
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
            prior = summary.get('prior_decisions', 0)
            if (journal.get('schema_version') != 1 or journal.get('phase') != 'returned_before_execution'
                    or journal.get('request_id') != f'{folder.name}:{prior + index}'
                    or journal.get('request_sha256') != digest):
                issues.append(f'returned_request_binding_mismatch:{index}')
            raw = journal['response']
            if any(raw.get(raw_key) != response.get(record_key) for raw_key, record_key in
                   [('id', 'response_id'), ('model', 'response_model'), ('status', 'status')]):
                issues.append(f'returned_response_identity_mismatch:{index}')
            if (raw.get('usage') or {}) != response.get('usage', {}):
                issues.append(f'returned_response_usage_mismatch:{index}')
            checked += 1
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            issues.append(f'invalid_returned_response_evidence:{index}')
    return checked, issues


def audit_run(folder):
    folder = Path(folder).resolve()
    interrupted = False
    if not (folder / 'summary.json').exists():
        if not (folder / 'interruption.json').exists():
            raise ValueError("Run has no terminal summary; do not audit a live run as completed")
        observation = json.loads((folder / 'interruption.json').read_text())
        rows = [row for row in observation.get('sacct_rows', []) if row[0] == observation.get('job_id')]
        terminal = {'COMPLETED', 'FAILED', 'CANCELLED', 'TIMEOUT', 'PREEMPTED', 'NODE_FAIL', 'OUT_OF_MEMORY', 'BOOT_FAIL', 'DEADLINE'}
        if (observation.get('schema_version') != 1 or observation.get('kind') != 'scheduler_interrupted'
                or observation.get('run') != folder.name or observation.get('trial') != folder.parent.name
                or observation.get('squeue_rows') != [] or len(rows) != 1 or len(rows[0]) < 4
                or rows[0][1].split()[0].rstrip('+') != observation.get('scheduler_state')
                or observation.get('scheduler_state') not in terminal):
            raise ValueError('Invalid scheduler interruption evidence')
        interrupted = True
    config = json.loads((folder / 'config.json').read_text())
    summary = json.loads((folder / ('progress.json' if interrupted else 'summary.json')).read_text())
    steps = read_lines(folder / 'steps.jsonl')
    responses = read_lines(folder / 'responses.jsonl')
    feedback = config.get('invalid_action_policy', 'stop') == 'feedback'
    issues = []
    warnings = []
    hashes_checked = requests_checked = 0
    crop = dict(zip(('x','y','width','height'), config.get('crop') or [0,0,config['width'],config['height']]))
    expected_system = request_messages(b'', crop, [], '', config.get('condition','notes'),
        action_budget={} if config.get('efficient') else None,
        explicit_action_schema=config.get('explicit_action_schema',False))[0]['content']
    allowed_state = {'screenshot_width','screenshot_height','recent_actions'}
    if config.get('condition') == 'notes':
        allowed_state.add('persistent_notes')
    if config.get('efficient'):
        allowed_state.update({'actions_used','actions_remaining'})
    if feedback:
        allowed_state.add('last_action_error')
    for index, entry in enumerate(steps):
        if entry.get('step') != index:
            issues.append(f'nonsequential_step:{index}')
        if entry.get('execution_uncertain'):
            issues.append(f'uncertain_execution:{index}')
        for phase in ('before','after'):
            if not entry.get(phase):
                if phase == 'before' or feedback:
                    issues.append(f'missing_{phase}:{index}')
                continue
            path = artifact(folder, entry[phase])
            if not path.is_file():
                issues.append(f'missing_image:{index}:{phase}')
                continue
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if digest != entry.get(phase+'_sha256'):
                issues.append(f'image_hash_mismatch:{index}:{phase}')
            hashes_checked += 1
        if entry.get('executed', bool(entry.get('after')) and not entry.get('error')):
            try:
                action = Action.model_validate(entry['action'])
                if action.kind in {'done','blocked'}:
                    raise ValueError('Terminal decision cannot be an executed input')
                if action.kind in {'click','drag'}:
                    point(action.x, action.y, crop)
                if action.kind == 'drag':
                    point(action.end_x, action.end_y, crop)
            except ValueError:
                issues.append(f'invalid_executed_action:{index}')
    if config.get('mode') == 'model':
        for index, response in enumerate(responses):
            if response.get('provider_preferences') != provider_preferences(config.get('provider_only')):
                issues.append(f'provider_preferences_mismatch:{index}')
            if response.get('requested_model') is not None and response['requested_model'] != config.get('model'):
                issues.append(f'requested_model_mismatch:{index}')
            if response.get('step') != index:
                issues.append(f'nonsequential_response:{index}')
            path = folder / f'{index:04d}-request.json'
            if not path.is_file():
                issues.append(f'missing_request:{index}')
                continue
            request = json.loads(path.read_text())
            state = request['state']
            if request['system'] != expected_system:
                issues.append(f'prompt_mismatch:{index}')
            if set(state) - allowed_state:
                issues.append(f'unexpected_state_fields:{index}')
            if (state.get('screenshot_width'),state.get('screenshot_height')) != (crop['width'],crop['height']):
                issues.append(f'wrong_image_dimensions:{index}')
            if request.get('image') != f'{index:04d}-before.png':
                issues.append(f'wrong_request_image:{index}')
            if len(state.get('recent_actions',[])) > config.get('history',12):
                issues.append(f'history_limit:{index}')
            if config.get('efficient'):
                prior = summary.get('prior_decisions', summary.get('prior_actions',0))
                if (state.get('actions_used'),state.get('actions_remaining')) != (prior+index,config['steps']-index):
                    issues.append(f'wrong_budget_counter:{index}')
            requests_checked += 1
    executed = sum(entry.get('executed', bool(entry.get('after')) and not entry.get('error')) is True for entry in steps)
    invalid = sum(bool(entry.get('action_error')) for entry in steps)
    if executed != summary.get('actions_executed'):
        issues.append('executed_count_mismatch')
    if feedback:
        if len(responses) != summary.get('decisions_received') or len(steps) != len(responses):
            issues.append('decision_count_mismatch')
        if invalid != summary.get('invalid_actions'):
            issues.append('invalid_count_mismatch')
    for key in ('input_tokens','output_tokens','total_tokens'):
        if sum(response.get('usage',{}).get(key,0) for response in responses) != summary.get(key,0):
            issues.append(f'usage_mismatch:{key}')
    costs = [response.get('usage',{}).get('cost') for response in responses]
    expected_cost = sum(costs) if all(isinstance(cost,(int,float)) and math.isfinite(cost) for cost in costs) else None
    returned_cost = summary.get('estimated_cost_usd')
    if 'estimated_cost_usd' in summary and ((expected_cost is None) != (returned_cost is None)
            or expected_cost is not None and not math.isclose(expected_cost, returned_cost, rel_tol=1e-9, abs_tol=1e-9)):
        issues.append('cost_mismatch')
    observed = len(responses) if feedback else executed
    if summary.get('status') == 'action_budget' and observed != config['steps']:
        issues.append('budget_stop_count_mismatch')
    checkpoint_path = folder / 'checkpoint.json'
    if checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text())
        counters = [('actions_executed', executed)]
        if feedback:
            counters.append(('decisions_received', len(responses)))
        for key, expected in counters:
            actual = checkpoint.get(key)
            if actual != expected:
                if interrupted and type(actual) is int and 0 <= actual < expected:
                    warnings.append('stale_checkpoint:' + key)
                else:
                    issues.append('checkpoint_' + ('actions' if key == 'actions_executed' else 'decisions') + '_mismatch')
    journals_checked = 0
    if feedback and (folder / 'request-accounting.json').exists():
        journals_checked, journal_issues = audit_response_journals(folder, config, summary, responses)
        issues.extend(journal_issues)
    return {'schema_version':1,'run':folder.name,'integrity_verified':not issues,'issues':issues,
            'warnings': warnings, 'outcome_source': 'interruption.json' if interrupted else 'summary.json',
            'stop_reason':'scheduler_interrupted' if interrupted else summary.get('status'),'declared_budget':config['steps'],
            'budget_unit':'decision_turns' if feedback else 'executed_actions',
            'recorded_responses':len(responses),'recorded_steps':len(steps),'executed_actions':executed,
            'invalid_actions':invalid,'image_hashes_checked':hashes_checked,'requests_checked':requests_checked,
            'returned_response_journals_checked':journals_checked,
            'recorded_cost_usd':returned_cost,
            'limitations':['Integrity checks do not verify gameplay progress or completion.',
                           'Requests without returned usage may have unreported charges.',
                           'Resume segments are audited individually; combine with ancestry checks for cumulative budgets.']}


def main():
    parser=argparse.ArgumentParser(description='Audit completed run evidence, counters, prompt contract, and returned usage')
    parser.add_argument('run',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    result=audit_run(args.run)
    destination=args.output or args.run/'audit.json'
    with destination.open('x') as output:
        output.write(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(json.dumps(result,indent=2))
    if not result['integrity_verified']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
