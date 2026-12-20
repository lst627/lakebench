"""Audit an interrupted episode before continuing it under the same ledger."""

from decimal import Decimal
import hashlib
import json
import math
from pathlib import Path

from .audit import audit_run
from .ancestry import resume_sources
from .spending import money_units


FIXED = ('mode', 'model', 'provider_only', 'effort', 'condition', 'efficient',
         'invalid_action_policy', 'explicit_action_schema', 'token_limit_feedback',
         'memory', 'memory_images', 'harness', 'history', 'max_output_tokens',
         'api_timeout', 'settle_ms', 'url', 'width', 'height', 'crop', 'setup_target')
COUNTERS = ('decisions_received', 'actions_executed', 'input_tokens',
            'output_tokens', 'total_tokens', 'invalid_actions')


def _rows(path):
    return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def recoverable_provider_stop(folder, summary):
    if summary.get('status') != 'model_no_action':
        return False
    responses = _rows(folder / 'responses.jsonl')
    steps = _rows(folder / 'steps.jsonl')
    if not responses or len(responses) != len(steps):
        return False
    response, step = responses[-1], steps[-1]
    error = response.get('response_error')
    return (response.get('status') == 'failed' and isinstance(error, dict) and
            error.get('code') == 'invalid_prompt' and
            response.get('usage', {}).get('cost') == 0 and
            step.get('executed') is False and step.get('action', {}).get('kind') == 'no_action')


def _orphan_receipt(path, ledger_attempts, chain_folders):
    """Bind a paid but unexecuted exact retry to its source and ledger row."""
    path = Path(path).resolve()
    audit = json.loads((path / 'audit.json').read_text())
    record = json.loads((path / 'record.json').read_text())
    response = json.loads((path / 'response.json').read_text())
    source = Path(audit['source_run']).resolve()
    if source not in chain_folders or audit.get('game_action_executed') is not False:
        raise ValueError('Orphan receipt does not belong to this unexecuted source')
    request_id = audit['request_id']
    if not request_id.startswith(source.name + ':') or not request_id.rsplit(':', 1)[1].isdigit():
        raise ValueError('Orphan receipt has an invalid request identity')
    index = int(request_id.rsplit(':', 1)[1])
    source_summary = json.loads((source / 'summary.json').read_text())
    source_config = json.loads((source / 'config.json').read_text())
    local_index = index - source_summary.get('prior_decisions', 0)
    if local_index != len(_rows(source / 'steps.jsonl')):
        raise ValueError('Orphan retry is not the interrupted next decision')
    before = source / f'{local_index:04d}-before.png'
    if not before.is_file() or hashlib.sha256(before.read_bytes()).hexdigest() != audit['source_frame_sha256']:
        raise ValueError('Orphan response is not bound to the saved request frame')
    if any(row.get('step') == local_index
           for row in _rows(source / 'steps.jsonl')):
        raise ValueError('Orphan response already has a recorded game decision')
    matches = [row for row in ledger_attempts if row['request_id'] == request_id
               and row['retry_number'] == audit['retry_number']]
    if (len(matches) != 1 or matches[0]['request_sha256'] != audit['request_sha256']
            or matches[0]['evidence'] != audit['response_id']
            or matches[0]['actual'] != money_units(audit['cost_usd'])):
        raise ValueError('Orphan receipt does not match its authoritative settlement')
    if (record.get('response_id') != audit['response_id'] or response.get('id') != audit['response_id']
            or record.get('status') != 'completed' or response.get('status') != 'completed'
            or record.get('requested_model') != source_config.get('model')
            or record.get('action', {}).get('kind') != audit.get('action_kind')
            or money_units(record.get('usage', {}).get('cost')) != matches[0]['actual']
            or money_units(response.get('usage', {}).get('cost')) != matches[0]['actual']):
        raise ValueError('Orphan response files disagree with the receipt')
    return (request_id, audit['retry_number']), matches[0]['actual'], {
        'receipt': str(path), 'request_id': request_id, 'retry_number': audit['retry_number'],
        'response_id': audit['response_id'], 'settled_nano_usd': matches[0]['actual'],
        'sha256': {name: hashlib.sha256((path / name).read_bytes()).hexdigest()
                   for name in ('audit.json', 'record.json', 'response.json')}}


def plan_resume(source, args, accounting):
    """Return verified cumulative counters; never sends an API request.

    Each source segment is immutable evidence. Unknown transport attempts remain
    reserved in the shared ledger and do not become model decisions.
    """
    chain = resume_sources(Path(source).resolve())
    first = chain[0][1]
    if first.get('mode') != 'model' or first.get('invalid_action_policy') != 'feedback':
        raise ValueError('Only decision-budgeted model episodes can resume with accounting')
    if type(first.get('steps')) is not int or not 1 <= first['steps'] <= 1000:
        raise ValueError('Original episode exceeds the 1000-decision limit')
    ledger = accounting.ledger.snapshot()
    if ledger['halted']:
        raise ValueError('The accounting ledger is halted')
    attempts = ledger['attempts']
    orphan_rows = {}
    for path in getattr(args, 'resume_orphan_receipts', None) or []:
        identity, cost, receipt = _orphan_receipt(
            path, [row for row in attempts if row['pool'] == accounting.pool],
            {folder for folder, _ in chain})
        if identity in orphan_rows:
            raise ValueError('Duplicate orphan receipt')
        orphan_rows[identity] = (cost, receipt)
    totals = {key: 0 for key in COUNTERS}
    totals.update(play_seconds=0.0, estimated_cost_usd=Decimal('0'))
    evidence = []
    for folder, config in chain:
        if any(config.get(key) != first.get(key) or config.get(key) != getattr(args, key, None)
               for key in FIXED):
            raise ValueError('Resume changes a model, harness, prompt, or environment setting')
        metadata = json.loads((folder / 'request-accounting.json').read_text())
        if metadata['protocol_sha256'] != accounting.ledger.protocol_sha256 or metadata['pool'] != accounting.pool:
            raise ValueError('Resume must use the original protocol and funding pool')
        summary = json.loads((folder / 'summary.json').read_text())
        if summary.get('status') not in {'error', 'interrupted'} and not recoverable_provider_stop(folder, summary):
            raise ValueError('Only an interrupted or provider-failed episode can resume')
        if (summary.get('prior_decisions', 0) != totals['decisions_received'] or
                summary.get('prior_actions', 0) != totals['actions_executed']):
            raise ValueError('Source prior counters do not match its ancestry')
        audit = audit_run(folder)
        if not audit['integrity_verified'] or audit['warnings']:
            raise ValueError(f'Source run failed integrity audit: {folder}: {audit["issues"] + audit["warnings"]}')
        if config['steps'] != first['steps'] - totals['decisions_received']:
            raise ValueError('A prior continuation reset the decision budget')
        if config['token_budget'] != first['token_budget'] - totals['total_tokens']:
            raise ValueError('A prior continuation reset the token budget')
        if abs(config['minutes'] * 60 - (first['minutes'] * 60 - totals['play_seconds'])) > 0.01:
            raise ValueError('A prior continuation reset the play-time budget')
        if first.get('estimated_cost_budget') is None:
            if config.get('estimated_cost_budget') is not None:
                raise ValueError('A continuation added a cost-budget condition')
        elif abs(Decimal(str(config.get('estimated_cost_budget'))) -
                 (Decimal(str(first['estimated_cost_budget'])) - totals['estimated_cost_usd'])) > Decimal('0.00000001'):
            raise ValueError('A prior continuation reset the cost budget')
        responses = _rows(folder / 'responses.jsonl')
        matched_rows = set()
        for index, record in enumerate(responses):
            request_id = f'{folder.name}:{totals["decisions_received"] + index}'
            matches = [row for row in attempts if row['pool'] == accounting.pool
                       and row['request_id'] == request_id and row['evidence'] == record.get('response_id')
                       and row['actual'] is not None]
            cost = record.get('usage', {}).get('cost')
            if len(matches) != 1 or cost is None or matches[0]['actual'] != money_units(cost):
                raise ValueError(f'Response {request_id} lacks a matching ledger settlement')
            matched_rows.add((matches[0]['request_id'], matches[0]['retry_number']))
        next_request_id = f'{folder.name}:{totals["decisions_received"] + len(responses)}'
        for row in attempts:
            if row['pool'] != accounting.pool or not row['request_id'].startswith(folder.name + ':'):
                continue
            if ':auxiliary-' in row['request_id']:
                raise ValueError('Auxiliary-call recovery requires its own cumulative audit')
            identity = (row['request_id'], row['retry_number'])
            if identity in matched_rows:
                continue
            if identity in orphan_rows:
                continue
            if row['state'] == 'returned_unpriced':
                raise ValueError('A returned but unpriced response needs reconciliation before resume')
            if row['actual'] not in (None, 0):
                raise ValueError('A paid response exists in the ledger but is absent from source records')
            if row['request_id'] != next_request_id and row['request_id'] not in {
                    item[0] for item in matched_rows}:
                raise ValueError('An unmatched transport attempt is outside the interrupted request')
        for key in COUNTERS:
            value = summary.get(key)
            if type(value) is not int or value < 0:
                raise ValueError(f'Invalid cumulative source counter: {key}')
            totals[key] += value
        if (type(summary.get('play_seconds')) not in (int, float) or
                not math.isfinite(summary['play_seconds']) or summary['play_seconds'] < 0):
            raise ValueError('Invalid source play-time counter')
        if (type(summary.get('estimated_cost_usd')) not in (int, float) or
                not math.isfinite(summary['estimated_cost_usd']) or summary['estimated_cost_usd'] < 0):
            raise ValueError('Invalid source reported cost')
        totals['play_seconds'] += summary['play_seconds']
        totals['estimated_cost_usd'] += Decimal(str(summary['estimated_cost_usd']))
        paths = [folder / name for name in ('config.json', 'summary.json', 'steps.jsonl',
                 'responses.jsonl', 'retained-conversation.json', 'final.png',
                 'checkpoint.json', 'setup.jsonl', 'browser-storage.json',
                 'request-accounting.json', 'recovery-plan.json')]
        paths += sorted(folder.glob('[0-9]*-before.png'))
        paths += sorted(folder.glob('[0-9]*-after.png'))
        paths += sorted(folder.glob('[0-9]*-returned-*.json'))
        paths += sorted(folder.glob('[0-9]*-request.json'))
        paths += sorted(folder.glob('[0-9]*-request-manifest.json'))
        evidence.append({'run': str(folder), 'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                         for p in paths if p.exists()}})
    if args.steps != first['steps'] - totals['decisions_received'] or args.steps <= 0:
        raise ValueError('Resume must use exactly the remaining decision allowance')
    if args.token_budget != first['token_budget'] - totals['total_tokens'] or args.token_budget <= 0:
        raise ValueError('Resume must use exactly the remaining token allowance')
    if abs(args.minutes * 60 - (first['minutes'] * 60 - totals['play_seconds'])) > 0.01 or args.minutes <= 0:
        raise ValueError('Resume must use exactly the remaining play-time allowance')
    if totals['decisions_received'] > 1000:
        raise ValueError('Cumulative decisions exceed 1000')
    if first.get('estimated_cost_budget') is not None and abs(
            Decimal(str(args.estimated_cost_budget)) -
            (Decimal(str(first['estimated_cost_budget'])) - totals['estimated_cost_usd'])) > Decimal('0.00000001'):
        raise ValueError('Resume must use exactly the remaining cost allowance')
    return {'cumulative': {key: float(value) if isinstance(value, Decimal) else value
                           for key, value in totals.items()}, 'source_evidence': evidence,
            'orphan_paid_responses': [item[1] for item in orphan_rows.values()],
            'implementation_sha256': {name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                       for name in ('__main__.py', 'accounted_resume.py', 'retrying.py')},
            'unresolved_attempts': [row for row in attempts if row['pool'] == accounting.pool
                                    and row['state'] in {'unknown', 'returned_unpriced'}]}


def verify_sources(plan):
    for name, digest in plan['implementation_sha256'].items():
        if hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest() != digest:
            raise ValueError('Resume implementation changed during restoration')
    for item in plan['source_evidence']:
        folder = Path(item['run'])
        for name, digest in item['sha256'].items():
            if hashlib.sha256((folder / name).read_bytes()).hexdigest() != digest:
                raise ValueError(f'Source changed during restore: {folder / name}')
    for item in plan['orphan_paid_responses']:
        for name, digest in item['sha256'].items():
            if hashlib.sha256((Path(item['receipt']) / name).read_bytes()).hexdigest() != digest:
                raise ValueError('Orphan paid-response receipt changed during restore')
