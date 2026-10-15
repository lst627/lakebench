"""Prepare a first recovery segment without resetting the declared budgets."""
import argparse
import json
import math
from pathlib import Path

from .__main__ import run
from .audit import audit_run


def recovery_args(source, output, config, summary):
    if config.get('resume_run'):
        raise ValueError('This helper requires an original run; multi-segment recovery needs an ancestry budget audit')
    if config.get('mode') != 'model' or not config.get('model', '').startswith(('deepseek/', 'qwen/')):
        raise ValueError('This recovery helper permits only DeepSeek and Qwen player runs')
    if summary.get('status') not in {'error', 'interrupted'}:
        raise ValueError('Recover only an interrupted/error run, not a model stop or exhausted budget')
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
