"""Prepare a first recovery segment without resetting the declared budgets."""
import argparse
import json
import math
from pathlib import Path

from .__main__ import run
from .audit import audit_run
from . import models


def journal_cost(source):
    """Sum the per-response OpenRouter cost from the recorded journal.

    The run-level ``estimated_cost_usd`` is null whenever any response carries no
    usage (a returned infrastructure failure does). The journal still records the
    real cost of every priced response, so the recovery ceiling must be derived
    from it rather than from the null aggregate.

    Returns ``None`` when there is no journal or no priced response, so the
    caller refuses recovery rather than silently assuming zero spend.
    """
    journal = source / 'responses.jsonl'
    if not journal.is_file():
        return None
    total = 0.0
    priced = 0
    for line in journal.read_text().splitlines():
        if not line.strip():
            continue
        cost = ((json.loads(line).get('usage') or {}).get('cost'))
        if cost is not None:
            total += float(cost)
            priced += 1
    return total if priced else None


def stopped_on_returned_infrastructure_failure(source):
    """True when the final recorded response is an eligible transient failure.

    The disposition field is present only on runs recorded with the continuation
    policy; older runs have just the failed response, so the response itself is
    the signal. This matches the policy's eligibility test exactly.
    """
    lines = [line for line in (source / 'responses.jsonl').read_text().splitlines() if line.strip()]
    if not lines:
        return False
    record = json.loads(lines[-1])
    error = record.get('response_error')
    return bool(record.get('status') == 'failed' and not record.get('refusal')
                and not record.get('accounting_error_kind') and isinstance(error, dict)
                and error.get('code') in {'server_error', 'rate_limit_exceeded'}
                and not any(value is not None for key, value in error.items()
                            if key not in {'code', 'message'}))


def recovery_args(source, output, config, summary):
    if config.get('resume_run'):
        raise ValueError('This helper requires an original run; multi-segment recovery needs an ancestry budget audit')
    if config.get('mode') != 'model' or config.get('model') not in {m.model_id for m in models.MODELS.values()}:
        raise ValueError('This recovery helper permits only registered player models')
    infrastructure_stop = (summary.get('status') == 'model_no_action'
                           and (source / 'responses.jsonl').is_file()
                           and stopped_on_returned_infrastructure_failure(source))
    if summary.get('status') not in {'error', 'interrupted'} and not infrastructure_stop:
        raise ValueError('Recover only an interrupted/error/infrastructure-failed run, '
                         'not a model stop or exhausted budget')
    if config.get('invalid_action_policy') != 'feedback':
        raise ValueError('This helper requires a decision-budgeted feedback run')
    received = summary.get('decisions_received')
    if type(received) is not int or received < 0:
        raise ValueError('Missing valid source decision count')
    if type(summary.get('total_tokens')) is not int or summary['total_tokens'] < 0:
        raise ValueError('Missing valid source token count')
    elapsed = summary.get('play_seconds')
    if type(elapsed) not in (int, float) or not math.isfinite(elapsed) or elapsed < 0:
        raise ValueError('Missing valid source elapsed time')
    values = dict(config)
    values['steps'] -= received
    values['token_budget'] -= summary['total_tokens']
    values['minutes'] -= elapsed / 60
    if values.get('estimated_cost_budget') is not None:
        cost = summary.get('estimated_cost_usd')
        if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
            # Fall back to the journal when the aggregate is null or invalid.
            cost = journal_cost(source)
        if type(cost) not in (int, float) or not math.isfinite(cost) or cost < 0:
            raise ValueError('Cannot preserve the cost ceiling without valid returned usage')
        values['estimated_cost_budget'] -= cost
    for key in ('steps', 'token_budget', 'minutes', 'estimated_cost_budget'):
        if values.get(key) is not None and (not math.isfinite(values[key]) or values[key] <= 0):
            raise ValueError('No remaining ' + key + ' budget')
    values.update(resume_run=str(source.resolve()), resume_storage_from=str(source.resolve()),
                  output=str(output), headless=True, skip_setup=False, setup_console=True)
    return argparse.Namespace(**values)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    audit = audit_run(source)
    if not audit['integrity_verified'] or audit.get('warnings'):
        raise ValueError('Source must pass its audit without stale-checkpoint warnings')
    if not (source / 'browser-storage.json').is_file():
        raise ValueError('No source browser storage')
    config = json.loads((source / 'config.json').read_text())
    summary = json.loads((source / 'summary.json').read_text())
    resumed = recovery_args(source, args.output, config, summary)
    print('Recovery decisions remaining:', resumed.steps, flush=True)
    print('No player calls before launch and restored-state visual confirmation.', flush=True)
    run(resumed)


if __name__ == '__main__':
    main()
