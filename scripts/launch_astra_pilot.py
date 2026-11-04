"""Run Astra on the two LakeBench games under the unchanged C2 player settings.

The shared library deliberately refuses paid requests. This launcher is the
approved path for one Astra cell at a time: it binds an explicit owner
authorization, a separate spending ledger, and the exact C2 player arguments,
then injects a transport that re-validates every request before dispatch.
"""
import argparse
import base64
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / 'validation/collection-c2-20261015'
sys.path.insert(0, str(RUNTIME))

import httpx2
from openai import OpenAI

from lakebench.__main__ import run
from lakebench.protocol import TrialContract, request_messages, feedback_request_payload, validate_manifest
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger, money_units

from lakebench import models as model_registry
from lakebench import games as game_registry

BATCH_ID = 'lakebench-astra-c3-pilot-1000'
_DEFAULT = model_registry.lookup('astra')
MODEL = _DEFAULT.model_id
PROVIDER_ONLY = _DEFAULT.provider_only
EFFORT = _DEFAULT.effort
CAP_USD = 45

# Optional override for a second model run through the same guarded path.
_MODEL = MODEL
_PROVIDER = PROVIDER_ONLY
_CAP = CAP_USD


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@dataclass(frozen=True)
class AstraContract(TrialContract):
    approval_source: str = ''
    approval_sha256: str = ''
    batch_id: str = BATCH_ID
    cap_usd: int = CAP_USD

    def check_approval(self):
        raw = Path(self.approval_source).read_bytes()
        approval = json.loads(raw)
        if (hashlib.sha256(raw).hexdigest() != self.approval_sha256
                or approval.get('approved') is not True
                or approval.get('batch_id') != self.batch_id
                or approval.get('protocol_sha256') != self.sha256
                or approval.get('model') != self.model_id
                or approval.get('per_run_cap_usd') != self.cap_usd
                or not approval.get('owner_authorization')):
            raise PermissionError('Missing, changed or out-of-scope Astra approval')
        return approval

    def metadata(self):
        self.check_approval()
        return super().metadata() | {'paid_execution_authorized': True,
                                     'approval_sha256': self.approval_sha256,
                                     'batch_id': self.batch_id}

    def validate_runtime(self, args, accounting):
        self.check_approval()
        expected = vars(self.args(args.output))
        excluded = {'output', 'env_file'}
        if any(getattr(args, key, None) != value or type(getattr(args, key, None)) is not type(value)
               for key, value in expected.items() if key not in excluded):
            raise ValueError('Runtime arguments differ from the compiled protocol')
        if accounting is None or accounting.pool != self.pool:
            raise ValueError('Trial needs its matching spending ledger and pool')
        snapshot = accounting.ledger.snapshot()
        expected_pools = validate_manifest(self.manifest())
        if {name: row['cap_nano_usd'] for name, row in snapshot['pools'].items()} != expected_pools:
            raise ValueError('Ledger funding differs from the compiled run matrix')


class GuardedTransport(httpx2.BaseTransport):
    """Re-validate each request against the compiled protocol before sending."""

    def __init__(self, contract, accounting):
        self.contract, self.accounting = contract, accounting
        self.inner = httpx2.HTTPTransport()
        self.sent = set()

    def handle_request(self, request):
        self.contract.check_approval()
        self.contract.validate_runtime(self.contract.args('unused'), self.accounting)
        if str(request.url) != 'https://openrouter.ai/api/v1/responses' or request.method != 'POST':
            raise PermissionError('Only the approved Responses endpoint is allowed')
        payload = json.loads(request.content)
        payload['extra_body'] = {'provider': payload.pop('provider')}
        state = json.loads(payload['input'][1]['content'][0]['text'])
        self.contract.validate_request(payload, state['actions_used'], state['actions_remaining'])
        request_hash = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'),
                                                 allow_nan=False).encode()).hexdigest()
        pending = [a for a in self.accounting.ledger.snapshot()['attempts']
                   if a['pool'] == self.contract.pool and a['state'] == 'reserved'
                   and a['request_sha256'] == request_hash]
        if len(pending) != 1:
            raise PermissionError('Dispatch needs one matching reserved attempt')
        identity = (pending[0]['request_id'], pending[0]['retry_number'])
        if identity in self.sent:
            raise PermissionError('Attempt already dispatched; no hidden resend')
        self.sent.add(identity)
        return self.inner.handle_request(request)

    def close(self):
        self.inner.close()


def astra_manifest(base_manifest, game_id, steps=None, cap=None, batch_id=BATCH_ID,
                   model=MODEL, provider=PROVIDER_ONLY):
    manifest = json.loads(json.dumps(base_manifest))
    manifest['id'] = batch_id
    if steps is not None:
        manifest['player']['decision_ceiling'] = steps
    if cap is not None:
        manifest['models'] = [{'role': 'development_comparison', 'id': MODEL,
                               'provider_only': PROVIDER_ONLY, 'effort': EFFORT,
                               'proposed_trial_cap_usd': cap}]
    manifest['purpose'] = ('Astra single-model run on the two LakeBench games under the unchanged C2 '
                           'player settings; development comparison, not a published CODA/xCOAST reproduction')
    manifest['models'] = [{'role': 'development_comparison', 'id': model,
                           'provider_only': provider, 'effort': EFFORT,
                           'proposed_trial_cap_usd': cap if cap is not None else CAP_USD}]
    manifest['games'] = [g for g in manifest['games'] if g['id'] == game_id]
    manifest['run_matrix'] = {'kind': 'all listed models crossed with all listed games',
                              'primary_repetitions_per_cell': 1, 'primary_cells': 1}
    funds = cap if cap is not None else CAP_USD
    manifest['spending_proposal_not_approval'] = {'total_cap_usd': funds, 'primary_run_caps_usd': funds,
                                                  'smoke_cap_usd': 0, 'retry_reserve_usd': 0}
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game', choices=('the-lake', 'arles'), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--approval', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, required=True)
    parser.add_argument('--initialize-ledger', action='store_true')
    parser.add_argument('--steps', type=int)
    parser.add_argument('--cap', type=int)
    parser.add_argument('--batch-id', default=BATCH_ID)
    parser.add_argument('--model', default=MODEL)
    parser.add_argument('--provider-only', default=PROVIDER_ONLY)
    parser.add_argument('--write-approval', type=Path,
                        help='Emit an approval bound to the generated protocol for this exact run')
    options = parser.parse_args()

    base = json.loads((RUNTIME / 'experiments/lake-arles-c2-1000.json').read_text())
    manifest = astra_manifest(base, options.game, options.steps, options.cap, options.batch_id,
                              options.model, options.provider_only)
    protocol = options.output.parent / f'{options.batch_id}-{options.game}.json'
    protocol.parent.mkdir(parents=True, exist_ok=True)
    protocol.write_text(json.dumps(manifest, indent=2) + '\n')

    if options.write_approval:
        approval = {
            'approved': True, 'batch_id': options.batch_id,
            'owner_authorization': ('Evaluate Astra on The Lake and Arles for the blog post using the '
                                    'OpenRouter key; add results, analysis and diagnosis to the existing sections.'),
            'model': options.model, 'per_run_cap_usd': options.cap or CAP_USD,
            'protocol_sha256': digest(protocol), 'execution_environment': 'local',
            'note': 'Cap is an OpenRouter-reported usage guard checked between requests, not a billing limit.',
            'steps': options.steps, 'phase': 'smoke' if options.steps and options.steps < 1000 else 'primary'}
        options.write_approval.write_text(json.dumps(approval, indent=2) + '\n')
        print('wrote approval', options.write_approval, flush=True)

    base_contract = TrialContract.compile(protocol, options.model, options.game)
    contract = AstraContract(**vars(base_contract),
                             approval_source=str(options.approval.resolve()),
                             approval_sha256=digest(options.approval),
                             batch_id=options.batch_id, cap_usd=options.cap or CAP_USD)
    contract.check_approval()

    if options.initialize_ledger:
        cap = options.cap or CAP_USD
        SpendLedger.create(options.ledger, contract.sha256, cap, {contract.pool: cap})

    from lakebench.config import load_api_key
    load_api_key(options.env_file)
    accounting = RequestAccounting(SpendLedger(options.ledger, contract.sha256), contract.pool, 0.2,
                                   request_timeout=manifest['transport']['request_timeout_seconds'])

    def client_factory(timeout):
        return OpenAI(api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
                      max_retries=0, timeout=timeout,
                      http_client=httpx2.Client(transport=GuardedTransport(contract, accounting),
                                                timeout=timeout, trust_env=False))

    args = contract.args(options.output)
    args.env_file = str(options.env_file)
    run(args, accounting=accounting, contract=contract, client_factory=client_factory)


if __name__ == '__main__':
    main()
