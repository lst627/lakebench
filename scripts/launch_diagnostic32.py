"""Run one uniquely assigned, protocol-bound local-objective diagnostic episode."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time
import urllib.request
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'validation/collection-c2-20261015'))

import httpx2
from openai import OpenAI
from playwright.sync_api import sync_playwright

from lakebench.calibration_smoke import SmokeTransport, check_endpoint
from lakebench.config import load_api_key
from lakebench.core import decide, feedback_request_payload
from lakebench.feedback import finish_feedback_turn, history_entry, returned_failure_feedback
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger
from diagnostic32 import (CROP, DiagnosticContract, assignments, assisted_action, digest,
                          messages_for, write_json)
from diagnostic32_environment import prepare_checkpoint
from diagnostic32_images import evaluate_success


def append_json(path, record):
    with Path(path).open('a') as stream:
        stream.write(json.dumps(record, allow_nan=False) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def run_episode(options, contract, ledger):
    assignment = contract.assignment
    checkpoint = contract.manifest['checkpoints'][assignment['game']]
    args = contract.args(options.output)
    accounting = RequestAccounting(ledger, contract.pool, '.2', request_timeout=600)
    contract.validate_dispatch(accounting)
    if any(attempt['pool'] == contract.pool for attempt in ledger.snapshot()['attempts']):
        raise PermissionError('This assignment already has requests; never duplicate or reset it')
    folder = options.output / contract.identity
    folder.mkdir(parents=True, exist_ok=False)
    requests, responses = folder / 'requests', folder / 'responses'
    requests.mkdir()
    responses.mkdir()
    status = {'assignment': assignment, 'protocol_sha256': contract.sha256, 'phase': 'setup',
              'decisions_received': 0, 'actions_executed': 0, 'local_success': False,
              'full_game_completion': None, 'started_utc': datetime.now(timezone.utc).isoformat(),
              'slurm_job': os.environ['LAKEBENCH_SLURM_JOB_ID']}
    interrupted = []

    def handle_signal(number, frame):
        interrupted.append(number)

    signal.signal(signal.SIGTERM, handle_signal)
    signal.signal(signal.SIGINT, handle_signal)

    def save_status():
        status['updated_utc'] = datetime.now(timezone.utc).isoformat()
        status['accounting'] = ledger.snapshot()['pools'][contract.pool]
        write_json(folder / 'progress.json', status)

    save_status()
    context = None
    try:
        load_api_key(str(options.env_file))
        with urllib.request.urlopen('https://openrouter.ai/api/v1/models/' + args.model + '/endpoints', timeout=30) as response:
            pricing = check_endpoint(json.load(response), contract)
        write_json(folder / 'pricing.json', pricing)
        with sync_playwright() as engine:
            browser = engine.chromium.launch(headless=True)
            context, page, prefix, adapter = prepare_checkpoint(browser, assignment['game'], checkpoint, folder / 'setup')
            write_json(folder / 'start-review.json', {'method': 'frozen_repeated_reference_pixel_gate',
                'prefix': prefix, 'independent_adjudication': False, 'protocol_sha256': contract.sha256})
            history, memory, last_error = [], '', None
            with OpenAI(api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
                        max_retries=0, timeout=600, http_client=httpx2.Client(
                            transport=SmokeTransport(contract, accounting), timeout=600, trust_env=False)) as client:
                for used in range(contract.manifest['decision_limit']):
                    if interrupted:
                        status['phase'] = 'operational_signal'
                        break
                    if adapter is not None:
                        adapter.assert_layout()
                    before_path = folder / f'{used:04d}-before.png'
                    png = page.screenshot(path=str(before_path), clip=CROP)
                    messages = messages_for(contract.manifest, assignment, png, history, memory, used,
                                            last_error, contract.evidence_root)
                    payload = feedback_request_payload(args.model, messages, 16384, 'low', args.provider_only)
                    contract.validate_request(payload, used, 100 - used)
                    write_json(requests / f'{used:04d}.json', payload)
                    decision_started = time.monotonic()
                    request_started_utc = datetime.now(timezone.utc).isoformat()
                    deadline = time.monotonic() + 3 * 600 + 60
                    status['phase'] = 'requesting'
                    save_status()

                    def returned(response):
                        write_json(responses / f'{used:04d}-raw.json', response.model_dump(mode='json'))

                    def operation(body):
                        return accounting.request(client, body, f'{contract.identity}:decision:{used}',
                                                  deadline, on_response=returned)

                    action, record = decide(client, args.model, messages, 16384, 'low', 'feedback', True,
                                            args.provider_only, operation)
                    request_seconds = time.monotonic() - decision_started
                    write_json(responses / f'{used:04d}-parsed.json', record)
                    status['decisions_received'] += 1
                    proposed = action
                    action, assistance = assisted_action(action, assignment['condition'], checkpoint['landmarks'])
                    entry = {'step': used, 'before': before_path.name, 'before_sha256': digest(before_path),
                             'proposed_action': proposed.model_dump() if proposed is not None else None,
                             'execution_assistance': assistance, 'request_started_utc': request_started_utc,
                             'request_seconds': request_seconds}

                    def snapshot(name):
                        return page.screenshot(path=str(folder / name), clip=CROP)

                    last_error, terminal = finish_feedback_turn(page, action, record, entry, CROP, 750, snapshot)
                    status['actions_executed'] += int(entry['executed'])
                    if action is not None:
                        memory = action.memory
                    history.append(history_entry(entry, used))
                    outcome = evaluate_success((folder / entry['after']).read_bytes(), checkpoint)
                    entry['local_detector'] = outcome
                    entry['local_success'] = outcome['matched']
                    entry['turn_seconds'] = time.monotonic() - decision_started
                    entry['ended_utc'] = datetime.now(timezone.utc).isoformat()
                    append_json(folder / 'steps.jsonl', entry)
                    context.storage_state(path=str(folder / 'browser-storage.json'), indexed_db=True)
                    write_json(folder / 'checkpoint.json', {'decisions': status['decisions_received'],
                        'inputs': status['actions_executed'], 'history': history, 'memory': memory,
                        'last_action_error': last_error, 'last_after_sha256': entry['after_sha256']})
                    status['phase'] = 'running'
                    if entry['local_success']:
                        status.update(phase='local_success', local_success=True,
                                      first_success_decision=status['decisions_received'],
                                      first_success_input=status['actions_executed'])
                        save_status()
                        break
                    returned_plan = accounting.returned_failure_plan(record, 100 - status['decisions_received'], deadline)
                    if terminal:
                        if returned_plan and returned_plan['continue']:
                            time.sleep(returned_plan['delay_seconds'])
                            last_error = returned_failure_feedback()
                        else:
                            status['phase'] = returned_plan['stop_reason'] if returned_plan else terminal
                            save_status()
                            break
                    save_status()
                    if used == 0 and options.first_request_gate:
                        status['phase'] = 'awaiting_actual_request_audit'
                        save_status()
                        while not options.first_request_gate.exists() and not interrupted:
                            time.sleep(2)
                        if not interrupted:
                            review = json.loads(options.first_request_gate.read_text())
                            if review.get('protocol_sha256') != contract.sha256 or review.get('passed') is not True:
                                raise PermissionError('First-request review does not match the frozen diagnostic')
                else:
                    status['phase'] = 'decision_budget'
            context.close()
            context = None
            browser.close()
    except BaseException as error:
        status.update(phase='operational_error', error_type=type(error).__name__, error=str(error))
        raise
    finally:
        status['ended_utc'] = datetime.now(timezone.utc).isoformat()
        save_status()
        write_json(folder / 'summary.json', status)
        print(json.dumps(status), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('protocol', 'approval', 'ledger', 'evidence-root', 'output', 'env-file'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--assignment', required=True)
    parser.add_argument('--initialize-ledger', action='store_true')
    parser.add_argument('--preflight-only', action='store_true')
    parser.add_argument('--first-request-gate', type=Path)
    options = parser.parse_args()
    contract = DiagnosticContract(options.protocol, options.approval, options.assignment, ROOT, options.evidence_root)
    if options.ledger.resolve() != Path(contract.check_approval()['ledger_path']).resolve():
        raise PermissionError('The diagnostic ledger path differs from its approval')
    if options.initialize_ledger:
        SpendLedger.create(options.ledger, contract.sha256, '40',
                           {row['id']: '1.25' for row in assignments()}, max_extra_attempts=20)
        print('Created 32 separate diagnostic pools; no model calls.', flush=True)
        return
    ledger = SpendLedger(options.ledger, contract.sha256)
    contract.validate_dispatch(RequestAccounting(ledger, contract.pool, '.2', request_timeout=600))
    if options.preflight_only:
        print(json.dumps({'assignment': contract.identity, 'protocol_sha256': contract.sha256,
                          'decision_limit': 100, 'paid_calls': 0}), flush=True)
        return
    run_episode(options, contract, ledger)


if __name__ == '__main__':
    main()
