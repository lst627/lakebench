"""Exercise cross-job recovery with local fixture pixels and mocked API responses only."""
import argparse
import json
import os
from pathlib import Path
import signal
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import httpx2

from lakebench.__main__ import run
from lakebench.audit import audit_run
from lakebench.config import create_client
from lakebench.episode_recovery import prepare_slurm_recovery
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger, money_units


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--stage', choices=['source', 'restore'], required=True)
    parser.add_argument('--project', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--source', type=Path)
    parser.add_argument('--source-job')
    args = parser.parse_args()
    expected_ledger = args.project.resolve() / 'runs/c1-accounted-recovery-fixture-v1/ledger.sqlite'
    if args.output.exists() or args.ledger.resolve() != expected_ledger:
        raise ValueError('Use a new fixture output and the isolated diagnostic ledger directory')
    if args.stage == 'source':
        args.ledger.parent.mkdir(parents=True, exist_ok=False)
    ledger = (SpendLedger.create(args.ledger, 'f' * 64, 1, {'fixture': 1}) if args.stage == 'source'
              else SpendLedger(args.ledger, 'f' * 64))
    accounting = RequestAccounting(ledger, 'fixture', '.2')
    permit = evidence = None
    if args.stage == 'source':
        runtime = SimpleNamespace(mode='model', url=(ROOT / 'tests/fixture.html').as_uri(),
            model='offline/fixture', crop=[100, 80, 600, 400], headless=True, skip_setup=True,
            output=str(args.output), width=900, height=600, steps=3, minutes=3, token_budget=1000,
            max_output_tokens=100, history=12, settle_ms=0, condition='notes', effort='low',
            efficient=True, invalid_action_policy='feedback', provider_only='offline-provider',
            explicit_action_schema=True)
    else:
        if args.source is None or not args.source_job:
            raise ValueError('Restoration requires an exact source run and scheduler job')
        original = json.loads((args.source / 'config.json').read_text())
        if original['model'] != 'offline/fixture' or original['url'] != (ROOT / 'tests/fixture.html').as_uri():
            raise ValueError('Only this exact model-free fixture can be restored')
        permit, evidence = prepare_slurm_recovery(args.source, accounting, args.source_job, args.project)
        runtime = permit.args(args.output)
    calls = []

    def handler(request):
        wire = json.loads(request.content)
        if wire['model'] != 'offline/fixture' or wire['provider']['only'] != ['offline-provider']:
            raise AssertionError('Unexpected fixture request')
        state = json.loads(wire['input'][1]['content'][0]['text'])
        calls.append({'actions_used': state['actions_used'], 'actions_remaining': state['actions_remaining']})
        source_stage = args.stage == 'source'
        action = {'kind': 'click' if source_stage else 'wait', 'x': 250 if source_stage else None,
                  'y': 180 if source_stage else None, 'end_x': None, 'end_y': None, 'key': None,
                  'milliseconds': 0, 'note': 'offline fixture', 'memory': 'fixture memory'}
        if source_stage:
            os.kill(os.getpid(), signal.SIGTERM)
        return httpx2.Response(200, json={'id': f'resp_fixture_{len(calls)}', 'object': 'response',
            'created_at': 0, 'status': 'completed', 'model': 'offline/fixture',
            'output': [{'id': 'msg_fixture', 'type': 'message', 'role': 'assistant', 'status': 'completed',
                        'content': [{'type': 'output_text', 'text': json.dumps(action), 'annotations': []}]}],
            'usage': {'input_tokens': 5, 'output_tokens': 2, 'total_tokens': 7, 'cost': .03}})

    with patch.dict(os.environ, {'OPENROUTER_API_KEY': 'offline-only'}), \
            patch.object(httpx2.HTTPTransport, 'handle_request', side_effect=AssertionError('Live API transport forbidden')):
        with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
            with patch('lakebench.__main__.create_client', return_value=client):
                receipt = run(runtime, accounting=accounting, recovery_permit=permit)
    folder = Path(receipt.source)
    summary = json.loads((folder / 'summary.json').read_text())
    audit = audit_run(folder)
    snapshot = ledger.snapshot()
    expected_calls = [{'actions_used': 0, 'actions_remaining': 3}] if args.stage == 'source' else [
        {'actions_used': 1, 'actions_remaining': 2}, {'actions_used': 2, 'actions_remaining': 1}]
    expected_status = 'interrupted' if args.stage == 'source' else 'action_budget'
    passed = audit['integrity_verified'] and calls == expected_calls and summary['status'] == expected_status
    passed = passed and snapshot['held_nano_usd'] == 0
    if args.stage == 'restore':
        passed = passed and summary['cumulative']['decisions_received'] == 3
        passed = passed and summary['cumulative']['total_tokens'] == 21
        passed = passed and snapshot['settled_nano_usd'] == money_units('.09')
    report = {'passed': passed, 'stage': args.stage, 'source_run': str(folder), 'live_model_calls': 0,
              'mock_responses': len(calls), 'sent_counters': calls, 'summary': summary, 'audit': audit,
              'scheduler_evidence': evidence, 'simulated_settled_nano_usd': snapshot['settled_nano_usd'],
              'scope': 'Two-job fixture recovery after self-delivered SIGTERM; not real-game or hard-kill restoration'}
    (args.output / 'fixture-result.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'fixture_passed': passed, 'live_model_calls': 0}), flush=True)
    if not passed:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
