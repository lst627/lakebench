"""Resume a verified C1 primary source under its unchanged approval and spending pool."""
import argparse
from dataclasses import dataclass, field, replace
import hashlib
import json
import os
from pathlib import Path
import urllib.request

import httpx2
from openai import OpenAI

from .__main__ import run
from .calibration import CalibrationContract
from .calibration_smoke import ApprovedSmokeContract, SmokeTransport, approved_contract, check_endpoint
from .episode_recovery import (RecoveryPermit, prepare_slurm_recovery,
                               validate_recovery_arguments, verify_source_unchanged)
from .retrying import RequestAccounting
from .spending import SpendLedger


@dataclass(frozen=True)
class ApprovedRecoveryContract(ApprovedSmokeContract):
    permit: RecoveryPermit = field(default=None, repr=False, compare=False)
    target: str = ''

    def validate_policy(self, accounting):
        if (self.phase != 'primary' or not isinstance(self.permit, RecoveryPermit)
                or self.permit.receipt.evidence_kind != 'live_slurm_terminal_query_and_original_stdout'):
            raise PermissionError('C1 recovery requires a scheduler-verified primary source')
        ApprovedSmokeContract.validate_runtime(self, self.args('unused'), accounting)

    def validate_runtime(self, args, accounting):
        self.validate_policy(accounting)
        if not getattr(args, 'resume_run', None):
            raise PermissionError('Recovery cannot start a fresh trial')
        CalibrationContract.validate_runtime(self, args, accounting)
        validate_recovery_arguments(self.permit, args, accounting)

    def validate_dispatch(self, accounting):
        self.validate_policy(accounting)
        verify_source_unchanged(self.permit)
        if not self.target:
            raise PermissionError('Recovery dispatch requires a claimed target and visual review')
        target = Path(self.target).resolve()
        authorization = json.loads((target / 'recovery-authorization.json').read_text())
        review = json.loads((target / 'restoration-review.json').read_text())
        source = Path(self.permit.receipt.source)
        plan = json.loads(self.permit.plan_json)
        claims = [claim for claim in accounting.ledger.snapshot()['recovery_claims'] or []
                  if claim['pool'] == self.pool and claim['claim_id'] == authorization.get('claim_id')]
        if (len(claims) != 1 or claims[0]['state'] != 'claimed'
                or claims[0]['target_run'] != target.name
                or claims[0]['source_sha256'] != plan['source_manifest_sha256']
                or authorization.get('terminal_evidence_sha256') != self.permit.receipt.evidence_sha256
                or authorization.get('source') != str(source)
                or review.get('operator_confirmed') is not True
                or review.get('source_final_sha256') != hashlib.sha256((source / 'final.png').read_bytes()).hexdigest()
                or review.get('restored_sha256') != hashlib.sha256((target / 'restored.png').read_bytes()).hexdigest()):
            raise PermissionError('Recovery claim, source seal or visual confirmation does not match')


def recovery_contract(base, permit):
    return ApprovedRecoveryContract(**vars(base), permit=permit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('protocol', 'approval', 'ledger', 'output', 'source', 'project', 'smoke-review'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--source-job', required=True)
    parser.add_argument('--env-file', required=True)
    args = parser.parse_args()
    if args.output.exists() or not args.ledger.is_file():
        raise PermissionError('Recovery needs a new output and the existing canonical ledger')
    source_contract = json.loads((args.source / 'protocol-contract.json').read_text())
    base = approved_contract(args.protocol, args.approval, phase='primary', model=source_contract['model'],
                             game=source_contract['game'], review=args.smoke_review)
    if source_contract != base.metadata():
        raise PermissionError('Source differs from the original approved C1 primary contract')
    original_args = base.args(args.output)
    ledger = SpendLedger(args.ledger, base.sha256)
    accounting = RequestAccounting(ledger, base.pool, '.2', request_timeout=original_args.api_timeout)
    base.validate_runtime(original_args, accounting)
    permit, terminal_evidence = prepare_slurm_recovery(args.source, accounting, args.source_job, args.project)
    contract = recovery_contract(base, permit)
    runtime = permit.args(args.output)
    runtime.env_file = args.env_file
    contract.validate_runtime(runtime, accounting)
    with urllib.request.urlopen('https://openrouter.ai/api/v1/models/' + runtime.model + '/endpoints', timeout=30) as response:
        endpoint_data = json.load(response)
    pricing = check_endpoint(endpoint_data, base)

    def client_factory(timeout):
        folders = list(args.output.glob('20*'))
        if len(folders) != 1:
            raise PermissionError('Ambiguous recovery target')
        target = folders[0]
        dispatch_contract = replace(contract, target=str(target.resolve()))
        dispatch_contract.validate_dispatch(accounting)
        with (target / 'recovery-dispatch-review.json').open('x') as output:
            json.dump({'terminal_evidence': terminal_evidence, 'pricing': pricing,
                       'endpoint_evidence': endpoint_data, 'source_contract': source_contract,
                       'scope': 'Same-condition continuation, same original pool and cumulative budgets'}, output, indent=2)
        return OpenAI(api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
            max_retries=0, timeout=timeout,
            http_client=httpx2.Client(transport=SmokeTransport(dispatch_contract, accounting), timeout=timeout, trust_env=False))

    run(runtime, accounting=accounting, contract=contract, recovery_permit=permit, client_factory=client_factory)


if __name__ == '__main__':
    main()
