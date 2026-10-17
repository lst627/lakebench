"""Read-only cumulative recovery accounting; never authorizes or executes a resume."""
import hashlib
import base64
import argparse
import json
import math
from pathlib import Path
import re

from .audit import audit_run
from .spending import money_units
from .core import feedback_request_payload


FIXED_FIELDS = ('mode', 'model', 'provider_only', 'effort', 'condition', 'history', 'max_output_tokens',
                'width', 'height', 'crop', 'url', 'settle_ms', 'efficient', 'invalid_action_policy',
                'explicit_action_schema', 'token_limit_feedback', 'setup_target', 'api_timeout')
COUNTERS = ('decisions_received', 'actions_executed', 'input_tokens', 'output_tokens', 'total_tokens')
ARTIFACT_NAMES = ('config.json', 'summary.json', 'request-accounting.json', 'responses.jsonl', 'steps.jsonl',
                  'initial.png', 'final.png', 'restored.png', 'recovery-authorization.json', 'restoration-review.json',
                  'protocol-contract.json')


def episode_artifact_hashes(folder):
    names = set(ARTIFACT_NAMES)
    names.update(path.name for path in folder.glob('*-returned-response.json')
                 if re.fullmatch(r'\d{4,}-returned-response\.json', path.name))
    return {name: hashlib.sha256((folder / name).read_bytes()).hexdigest()
            for name in sorted(names) if (folder / name).exists()}


def episode_artifact_digest(folder):
    return hashlib.sha256(json.dumps(episode_artifact_hashes(folder), sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def finite_nonnegative(value, name):
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
        raise ValueError('Invalid source ' + name)
    return value


def recovery_source_digest(plan):
    identity = {'protocol_sha256': plan['protocol_sha256'], 'pool': plan['pool'],
                'sources': [{'run_id': Path(item['run']).name, 'sha256': item['sha256']}
                            for item in plan['source_evidence']]}
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def recovery_plan(source, accounting):
    from .__main__ import resume_sources

    chain = resume_sources(source)
    original = chain[0][1]
    if (original.get('mode') != 'model' or original.get('invalid_action_policy') != 'feedback'
            or original.get('efficient') is not True or type(original.get('steps')) is not int
            or not 1 <= original['steps'] <= 1000):
        raise ValueError('Recovery requires an accounted efficiency-prompt decision-budgeted trial')
    if 'token_budget' not in original:
        raise ValueError('Recovery requires an explicit total-token budget setting, including null when disabled')
    token_cap = original['token_budget']
    if token_cap is not None and (type(token_cap) is not int or token_cap <= 0):
        raise ValueError('Invalid original token budget')
    total_seconds = finite_nonnegative(original.get('minutes'), 'time budget') * 60
    cost_cap = original.get('estimated_cost_budget')
    if cost_cap is not None:
        cost_cap = money_units(cost_cap, round_up=False)
    ledger = accounting.ledger.snapshot()
    if accounting.pool not in ledger['pools']:
        raise ValueError('Unknown recovery funding pool')
    totals = {key: 0 for key in COUNTERS}
    totals.update(play_seconds=0, returned_cost_nano_usd=0)
    evidence = []
    matched_attempts = set()
    continuations = streak = required_delay = 0
    expected_metadata = accounting.metadata()
    for folder, config in chain:
        if any(config.get(key) != original.get(key) for key in FIXED_FIELDS):
            raise ValueError('Recovery ancestry changes a fixed evaluation setting')
        if json.loads((folder / 'request-accounting.json').read_text()) != expected_metadata:
            raise ValueError('Recovery ancestry changes protocol, pool, or request accounting settings')
        expected_steps = original['steps'] - totals['decisions_received']
        expected_tokens = None if token_cap is None else token_cap - totals['total_tokens']
        expected_seconds = total_seconds - totals['play_seconds']
        if config.get('steps') != expected_steps or config.get('token_budget') != expected_tokens:
            raise ValueError('Ancestor reset or changed its remaining decision/token budgets')
        actual_seconds = finite_nonnegative(config.get('minutes'), 'remaining minutes') * 60
        if not math.isclose(actual_seconds, expected_seconds, rel_tol=1e-9, abs_tol=1e-6):
            raise ValueError('Ancestor reset or changed its remaining time budget')
        if cost_cap is None:
            if config.get('estimated_cost_budget') is not None:
                raise ValueError('Ancestor changed its estimated cost condition')
        elif money_units(config.get('estimated_cost_budget'), round_up=False) != cost_cap - totals['returned_cost_nano_usd']:
            raise ValueError('Ancestor reset or changed its remaining cost budget')
        summary_path = folder / 'summary.json'
        summary = json.loads(summary_path.read_text())
        if summary.get('status') not in {'error', 'interrupted'}:
            raise ValueError('Do not resume a model stop, accounting stop, or exhausted budget')
        if (summary.get('prior_decisions', 0) != totals['decisions_received']
                or summary.get('prior_actions', 0) != totals['actions_executed']):
            raise ValueError('Source prior counters do not match the recorded ancestry')
        audit = audit_run(folder)
        if not audit['integrity_verified'] or audit['warnings']:
            raise ValueError('Recovery ancestry must pass its integrity audit without warnings')
        responses_path = folder / 'responses.jsonl'
        responses = [json.loads(line) for line in responses_path.read_text().splitlines()] if responses_path.exists() else []
        for record in responses:
            identifier = f"{folder.name}:{totals['decisions_received'] + record['step']}"
            settlements = [attempt for attempt in ledger['attempts'] if attempt['pool'] == accounting.pool
                           and attempt['request_id'] == identifier and attempt['actual'] is not None
                           and attempt['evidence'] == record['response_id']]
            cost = money_units(record.get('usage', {}).get('cost'))
            if len(settlements) != 1 or settlements[0]['actual'] != cost:
                raise ValueError('Returned response lacks matching authoritative ledger settlement')
            matched_attempts.add((settlements[0]['pool'], settlements[0]['request_id'], settlements[0]['retry_number']))
            request = json.loads((folder / f"{record['step']:04d}-request.json").read_text())
            image = (folder / f"{record['step']:04d}-before.png").read_bytes()
            messages = [{'role': 'system', 'content': request['system']}, {'role': 'user', 'content': [
                {'type': 'input_text', 'text': json.dumps(request['state'])},
                {'type': 'input_image', 'image_url': 'data:image/png;base64,' + base64.b64encode(image).decode(), 'detail': 'high'}]}]
            payload = feedback_request_payload(config['model'], messages, config['max_output_tokens'],
                                               config.get('effort'), config.get('provider_only'))
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
            if settlements[0]['request_sha256'] != digest:
                raise ValueError('Recovered prompt/image/settings differ from the ledger-reserved request')
            totals['returned_cost_nano_usd'] += cost
            disposition = record.get('returned_failure_disposition')
            if disposition is None:
                streak = required_delay = 0
            else:
                streak += 1
                if disposition.get('continue') is not True:
                    raise ValueError('Returned failure exhausted its continuation allowance')
                continuations += 1
                if (disposition.get('continuations_used') != continuations
                        or disposition.get('consecutive_failures') != streak
                        or streak > 2 or continuations > 20):
                    raise ValueError('Returned-failure continuation counters were reset or corrupted')
                required_delay = finite_nonnegative(disposition.get('delay_seconds'), 'continuation delay')
        for key in COUNTERS:
            value = summary.get(key)
            if type(value) is not int or value < 0:
                raise ValueError('Invalid source counter: ' + key)
            totals[key] += value
        totals['play_seconds'] += finite_nonnegative(summary.get('play_seconds'), 'elapsed time')
        evidence.append({'run': str(folder), 'audit': audit,
                         'sha256': episode_artifact_hashes(folder)})
    pool = ledger['pools'][accounting.pool]
    available = min(pool['available_nano_usd'], ledger['cap_nano_usd'] - ledger['settled_nano_usd'] - ledger['held_nano_usd'])
    remaining = {'decisions': original['steps'] - totals['decisions_received'],
                 'tokens': None if token_cap is None else token_cap - totals['total_tokens'],
                 'play_seconds': total_seconds - totals['play_seconds'],
                 'unreserved_nano_usd': available}
    if cost_cap is not None:
        remaining['estimated_cost_nano_usd'] = cost_cap - totals['returned_cost_nano_usd']
    blockers = ['exclusive_recovery_claim_and_terminal_state_verification_required', 'visual_state_restoration_required']
    unresolved = [attempt for attempt in ledger['attempts'] if attempt['pool'] == accounting.pool and attempt['actual'] is None]
    if unresolved:
        blockers.append('unreturned_or_unpriced_requests_require_reconciliation')
    unmatched_settled = [attempt for attempt in ledger['attempts']
        if attempt['pool'] == accounting.pool and attempt['actual'] is not None
        and (attempt['pool'], attempt['request_id'], attempt['retry_number']) not in matched_attempts
        and not (attempt['actual'] == 0 and attempt['evidence'] == 'local:not-dispatched-deadline')]
    if unmatched_settled:
        blockers.append('settled_attempts_without_response_records_require_reconciliation')
    prefixes = tuple(folder.name + ':' for folder, _config in chain)
    if any(attempt['pool'] == accounting.pool and not attempt['request_id'].startswith(prefixes)
           for attempt in ledger['attempts']):
        blockers.append('funding_pool_contains_attempts_outside_this_ancestry')
    if ledger['halted']:
        blockers.append('spending_ledger_halted')
    if ledger['recovery_claims'] is None:
        blockers.append('ledger_missing_recovery_claim_schema')
    active_claims = [claim for claim in ledger['recovery_claims'] or [] if claim['pool'] == accounting.pool and claim['state'] == 'claimed']
    if active_claims:
        blockers.append('funding_pool_has_active_recovery_claim')
    if available < money_units(accounting.maximum_usd):
        blockers.append('insufficient_unreserved_funds_for_next_request')
    if any(value is not None and value <= 0 for value in remaining.values()):
        blockers.append('one_or_more_budgets_exhausted')
    plan = {'schema_version': 1, 'read_only_not_execution_authorization': True,
            'protocol_sha256': ledger['protocol_sha256'], 'pool': accounting.pool,
            'cumulative': totals, 'remaining': remaining,
            'pool_liability': pool, 'unresolved_attempts': unresolved,
            'unmatched_settled_attempts': unmatched_settled,
            'token_accounting': 'returned usage only; unresolved attempts may have additional unreported token usage',
            'returned_failure_continuations': continuations, 'returned_failure_streak': streak,
            'conservative_delay_before_continuation_seconds': required_delay,
            'source_evidence': evidence, 'active_recovery_claims': active_claims, 'blockers': blockers}
    plan['source_manifest_sha256'] = recovery_source_digest(plan)
    return plan


def main():
    from .retrying import RequestAccounting
    from .spending import SpendLedger

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    metadata = json.loads((args.source / 'request-accounting.json').read_text())
    accounting = RequestAccounting(SpendLedger(args.ledger, metadata['protocol_sha256']), metadata['pool'],
                                   metadata['maximum_request_usd'], request_timeout=metadata['request_timeout_seconds'])
    report = recovery_plan(args.source, accounting)
    rendered = json.dumps(report, indent=2, allow_nan=False) + '\n'
    if args.output:
        with args.output.open('x') as output:
            output.write(rendered)
    print(rendered)


if __name__ == '__main__':
    main()
