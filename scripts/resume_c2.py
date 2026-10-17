"""Resume the three owner-interrupted C2 cells without new episodes or funding."""
import argparse
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request

RUNTIME = Path(__file__).resolve().parents[1] / 'validation/collection-c2-20261015'
sys.path.insert(0, str(RUNTIME))

import httpx2
from openai import OpenAI

from lakebench.__main__ import run
from lakebench.calibration_recovery import ApprovedRecoveryContract
from lakebench.calibration_smoke import SmokeTransport, check_endpoint
from lakebench.collection import BATCH_ID, GAMES, CollectionContract, approved_contract, device_window_open
from lakebench.episode_recovery import (
    _AUTHORITY, _TerminalReceipt, RecoveryPermit, prepare_recovery, validate_recovery_arguments)
from lakebench.protocol import TrialContract
from lakebench.recovery_accounting import episode_artifact_digest
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@dataclass(frozen=True)
class StorageRecoveryPermit(RecoveryPermit):
    storage_sha256: str
    checkpoint_sha256: str

    def verify_storage(self):
        source = Path(self.receipt.source)
        if (digest(source / 'browser-storage.json') != self.storage_sha256
                or digest(source / 'checkpoint.json') != self.checkpoint_sha256):
            raise ValueError('Saved storage or checkpoint changed after recovery preparation')
        checkpoint = json.loads((source / 'checkpoint.json').read_text())
        summary = json.loads((source / 'summary.json').read_text())
        if any(checkpoint[key] != summary[key] for key in ('actions_executed', 'decisions_received')):
            raise ValueError('Saved checkpoint does not match the terminal source')

    def args(self, output):
        self.verify_storage()
        runtime = super().args(output)
        runtime.resume_storage_from = self.receipt.source
        return runtime


def local_terminal_evidence(source, workers_path):
    source = Path(source).resolve()
    workers = json.loads(Path(workers_path).read_text())['workers']
    matched = [worker for worker in workers if Path(worker['output']).resolve() == source.parent]
    if len(matched) != 1:
        raise PermissionError('Source must belong to exactly one recorded C2 worker')
    worker = matched[0]
    if worker['cell'] not in {'qwen-lake', 'deepseek-arles', 'qwen-arles'}:
        raise PermissionError('The completed DeepSeek/Lake episode cannot resume')
    state = subprocess.run(['systemctl', '--user', 'show', worker['unit'],
        '--property=ActiveState,SubState,MainPID'], check=True, text=True, capture_output=True)
    status = dict(line.split('=', 1) for line in state.stdout.splitlines() if '=' in line)
    if status.get('MainPID') != '0' or status.get('ActiveState') not in {'inactive', 'failed'}:
        raise PermissionError('Original worker is not verified stopped')
    summary = json.loads((source / 'summary.json').read_text())
    interrupted = summary.get('status') == 'interrupted' and summary.get('termination_signal') == 'SIGTERM'
    rate_limited = summary.get('status') == 'error' and str(summary.get('error', '')).startswith('Error code: 429 -')
    marker = 'Status: ' + str(summary.get('status')) + '. Artifacts: ' + str(source)
    if not (interrupted or rate_limited) or marker not in Path(worker['log']).read_text():
        raise PermissionError('Source is neither an owner interruption nor a recorded HTTP 429 stop')
    return {'kind': 'live_systemd_terminal_query_and_original_stdout', 'source': str(source),
        'unit': worker['unit'], 'status': status, 'queried_at_utc': datetime.now(timezone.utc).isoformat(),
        'worker_log_sha256': digest(worker['log'])}


def prepare_local_recovery(source, accounting, workers_path):
    source = Path(source).resolve()
    before = episode_artifact_digest(source)
    evidence = local_terminal_evidence(source, workers_path)
    storage_sha256 = digest(source / 'browser-storage.json')
    checkpoint_sha256 = digest(source / 'checkpoint.json')
    if episode_artifact_digest(source) != before:
        raise ValueError('Source changed during live terminal verification')
    evidence.update(storage_sha256=storage_sha256, checkpoint_sha256=checkpoint_sha256)
    evidence_sha256 = hashlib.sha256(json.dumps(evidence, sort_keys=True).encode()).hexdigest()
    receipt = _TerminalReceipt(str(source), before, evidence_sha256, _AUTHORITY, evidence['kind'])
    base = prepare_recovery(receipt, accounting)
    permit = StorageRecoveryPermit(base.receipt, base.plan_json, storage_sha256, checkpoint_sha256)
    permit.verify_storage()
    return permit, evidence


@dataclass(frozen=True)
class LocalRecoveryContract(CollectionContract):
    permit: StorageRecoveryPermit = field(default=None, repr=False, compare=False)
    resume_approval_source: str = ''
    resume_approval_sha256: str = ''
    target: str = ''

    def check_approval(self):
        original = super().check_approval()
        approval = json.loads(Path(self.resume_approval_source).read_text())
        pause_path = Path(original['ledger_path']).parent / 'owner-pause.json'
        paused = json.loads(pause_path.read_text())
        if (digest(self.resume_approval_source) != self.resume_approval_sha256
                or approval.get('approved') is not True or approval.get('batch_id') != BATCH_ID
                or approval.get('protocol_sha256') != self.sha256
                or approval.get('original_approval_sha256') != self.approval_sha256
                or str(Path(self.permit.receipt.source).resolve()) not in approval.get('sources', [])
                or paused.get('owner_paused') is not False):
            raise PermissionError('Missing, changed or revoked owner resume direction')
        return original

    def validate_policy(self, accounting):
        if (not isinstance(self.permit, StorageRecoveryPermit)
                or self.permit.receipt.evidence_kind != 'live_systemd_terminal_query_and_original_stdout'):
            raise PermissionError('Local recovery needs live terminal evidence and sealed storage')
        self.permit.verify_storage()
        CollectionContract.validate_runtime(self, self.args('unused'), accounting)

    def validate_runtime(self, args, accounting):
        self.validate_policy(accounting)
        if not getattr(args, 'resume_run', None):
            raise PermissionError('This launcher may not create a fresh episode')
        TrialContract.validate_runtime(self, args, accounting)
        validate_recovery_arguments(self.permit, args, accounting)

    def validate_dispatch(self, accounting):
        if not device_window_open():
            raise InterruptedError('Local device shutdown window; preserve for verified continuation')
        ApprovedRecoveryContract.validate_dispatch(self, accounting)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('protocol', 'approval', 'resume-approval', 'ledger', 'source', 'workers', 'output', 'env-file'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--preflight-only', action='store_true')
    options = parser.parse_args()
    if options.output.exists() or not options.ledger.is_file():
        raise PermissionError('Recovery needs a new segment output and the existing C2 ledger')
    source_contract = json.loads((options.source / 'protocol-contract.json').read_text())
    base = approved_contract(options.protocol, options.approval, source_contract['model'], source_contract['game'])
    if source_contract != base.metadata():
        raise PermissionError('Source differs from the original approved contract')
    ledger = SpendLedger(options.ledger, base.sha256)
    accounting = RequestAccounting(ledger, base.pool, '.2', request_timeout=base.args('unused').api_timeout)
    base.validate_runtime(base.args('unused'), accounting)
    permit, evidence = prepare_local_recovery(options.source, accounting, options.workers)
    contract = LocalRecoveryContract(**vars(base), permit=permit,
        resume_approval_source=str(options.resume_approval.resolve()),
        resume_approval_sha256=digest(options.resume_approval))
    runtime = permit.args(options.output)
    runtime.env_file = str(options.env_file)
    contract.validate_runtime(runtime, accounting)
    if options.preflight_only:
        print(json.dumps({'model': runtime.model, 'game': base.game_id, 'remaining_decisions': runtime.steps,
            'remaining_cost_usd': runtime.estimated_cost_budget, 'saved_state_source': runtime.resume_storage_from,
            'source_contract_unchanged': contract.metadata() == source_contract, 'paid_calls': 0,
            'visual_restoration_still_required': True}), flush=True)
        return
    with urllib.request.urlopen('https://openrouter.ai/api/v1/models/' + runtime.model + '/endpoints', timeout=30) as response:
        endpoints = json.load(response)
    pricing = check_endpoint(endpoints, base)

    def client_factory(timeout):
        folders = list(options.output.glob('20*'))
        if len(folders) != 1:
            raise PermissionError('Ambiguous restoration target')
        target = folders[0]
        dispatch = replace(contract, target=str(target.resolve()))
        dispatch.validate_dispatch(accounting)
        environment = json.loads((target / 'environment.json').read_text())
        restoration = json.loads((target / 'restoration.json').read_text())
        expected_url, expected_hash = GAMES[base.game_id]
        if (environment['url'] != expected_url or environment['browser_version'] != '153.0.8010.12'
                or environment['resumed_from'] != str(options.source.resolve())
                or not any(item.get('sha256') == expected_hash and item.get('status') == 200 for item in environment['game_resources'])
                or restoration['storage_source'] != str(options.source.resolve())
                or restoration.get('manual_reference_fast_replay') is not False
                or restoration['decisions'] != json.loads(permit.plan_json)['cumulative']['decisions_received']):
            raise PermissionError('Restoration environment or ancestry differs from the approved source')
        with (target / 'recovery-dispatch-review.json').open('x') as output:
            json.dump({'terminal_evidence': evidence, 'pricing': pricing,
                'endpoint_evidence': endpoints, 'resume_approval_sha256': contract.resume_approval_sha256,
                'scope': 'Same original cell, model, prompt, provider, remaining steps and spending pool'}, output, indent=2)
        return OpenAI(api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
            max_retries=0, timeout=timeout, http_client=httpx2.Client(
                transport=SmokeTransport(dispatch, accounting), timeout=timeout, trust_env=False))

    print('Verified remaining decisions:', runtime.steps, '; original per-cell cost allowance is not reset.', flush=True)
    print('No API calls until the restored scene has been visually confirmed.', flush=True)
    run(runtime, accounting=accounting, contract=contract, recovery_permit=permit, client_factory=client_factory)


if __name__ == '__main__':
    main()
