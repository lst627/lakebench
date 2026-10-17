"""Launch approved C1 cells; primary trials require the reviewed smoke gate."""
import argparse
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import urllib.request

import httpx2
from openai import OpenAI

from .__main__ import run
from .calibration import CalibrationContract
from .protocol import unique_object, validate_manifest
from .retrying import RequestAccounting
from .spending import SpendLedger


@dataclass(frozen=True)
class ApprovedSmokeContract(CalibrationContract):
    approval_source: str = ''
    approval_sha256: str = ''
    review_source: str = ''
    review_sha256: str = ''

    def check_approval(self):
        raw = Path(self.approval_source).read_bytes()
        approval = json.loads(raw, object_pairs_hook=unique_object)
        if (hashlib.sha256(raw).hexdigest() != self.approval_sha256 or approval.get('approved') is not True
                or approval.get('protocol_sha256') != self.sha256 or self.phase not in {'smoke','primary'}
                or approval.get('batch_id') != 'lakebench-calibration-c1'
                or approval.get('total_cap_usd') != 20 or approval.get('smoke_cap_usd') != 1):
            raise PermissionError('Missing, changed or out-of-scope C1 approval')
        if self.phase == 'primary':
            self.check_review()
        return approval

    def check_review(self):
        if not self.review_source:
            raise PermissionError('Primary calibration requires a reviewed smoke')
        raw = Path(self.review_source).read_bytes()
        review = json.loads(raw, object_pairs_hook=unique_object)
        required = {'fresh_start','efficiency_prompt','decision_counters','provider_and_reasoning',
                    'image_input_and_game_controls','usage_accounting','termination_at_smoke_cap','no_unresolved_costs'}
        if (hashlib.sha256(raw).hexdigest() != self.review_sha256 or review.get('verdict') != 'pass'
                or review.get('protocol_sha256') != self.sha256
                or any(review.get('checks',{}).get(key) is not True for key in required)):
            raise PermissionError('Smoke review is missing, changed or failed')
        source = Path(review['smoke_run_path'])
        summary_raw = (source/'summary.json').read_bytes()
        summary = json.loads(summary_raw)
        if (hashlib.sha256(summary_raw).hexdigest() != review['summary_sha256']
                or summary.get('decisions_received') != review['decisions_received']
                or not 0 < summary['decisions_received'] <= self.manifest()['smoke_gate']['max_decisions']):
            raise PermissionError('Smoke review does not match its terminal evidence')
        return review

    def metadata(self):
        self.check_approval()
        metadata = super().metadata() | {'paid_execution_authorized':True, 'approval_sha256':self.approval_sha256}
        return metadata | ({'smoke_review_sha256':self.review_sha256} if self.phase == 'primary' else {})

    def validate_runtime(self, args, accounting):
        approval = self.check_approval()
        if accounting is None or accounting.ledger.path != Path(approval['ledger_path']).resolve():
            raise PermissionError('C1 approval is bound to one campaign ledger')
        if args.resume_run is not None:
            raise PermissionError('This launcher does not authorize unreviewed recovery')
        super().validate_runtime(args, accounting)
        if self.phase == 'primary':
            review = self.check_review()
            smoke_pool = accounting.ledger.snapshot()['pools']['smoke']
            if smoke_pool['settled_nano_usd'] != review['budget_settled_nano_usd'] or smoke_pool['held_nano_usd'] != 0:
                raise PermissionError('Campaign ledger does not preserve reviewed smoke spending')

    def validate_dispatch(self, accounting):
        self.validate_runtime(self.args('unused'), accounting)


def approved_contract(protocol, approval, *, phase='smoke', model=None, game=None, review=None):
    raw = Path(protocol).read_bytes()
    proposal = json.loads(raw, object_pairs_hook=unique_object)
    smoke = proposal['smoke']
    if phase == 'smoke':
        if model is not None or game is not None:
            raise PermissionError('Smoke uses its declared fixed cell')
        model, game = smoke['model'], smoke['game']
    elif phase != 'primary' or not model or not game or review is None:
        raise PermissionError('Primary requires an exact approved cell and smoke review')
    base = CalibrationContract.compile(protocol, model, game, phase)
    contract = ApprovedSmokeContract(**vars(base), approval_source=str(Path(approval).resolve()),
        approval_sha256=hashlib.sha256(Path(approval).read_bytes()).hexdigest(),
        review_source=str(Path(review).resolve()) if review is not None else '',
        review_sha256=hashlib.sha256(Path(review).read_bytes()).hexdigest() if review is not None else '')
    contract.check_approval()
    return contract


def check_endpoint(data, contract):
    args = contract.args('unused')
    model = data['data']
    matches = [endpoint for endpoint in model['endpoints'] if endpoint.get('tag') == args.provider_only]
    if model['id'] != args.model or len(matches) != 1 or 'image' not in model['architecture']['input_modalities']:
        raise ValueError('Approved image-capable model/route is not advertised')
    endpoint = matches[0]
    if type(endpoint['context_length']) is not int or endpoint['context_length'] <= 0:
        raise ValueError('Invalid endpoint context bound')
    if not {'reasoning', 'structured_outputs'} <= set(endpoint['supported_parameters']):
        raise ValueError('Approved reasoning/schema support is unavailable')
    prices = endpoint['pricing']
    prompt, completion = Decimal(prices['prompt']), Decimal(prices['completion'])
    if any(not price.is_finite() or price < 0 for price in (prompt, completion)):
        raise ValueError('Invalid pricing metadata')
    for key, value in prices.items():
        if key not in {'prompt', 'completion', 'input_cache_read', 'discount'} and value is not None and Decimal(str(value)) != 0:
            raise ValueError('Unaccounted endpoint pricing component')
    if Decimal(prices.get('input_cache_read') or '0') > prompt:
        raise ValueError('Cache pricing exceeds the conservative input bound')
    maximum = Decimal(endpoint['context_length']) * prompt + Decimal(args.max_output_tokens) * completion
    if maximum > Decimal('.2') or args.max_output_tokens > endpoint['max_completion_tokens']:
        raise ValueError('Endpoint exceeds the per-attempt reservation or output capability')
    return {'model':args.model, 'provider':args.provider_only, 'maximum_request_usd':str(maximum),
            'reserved_per_attempt_usd':'.2', 'metadata_only_not_account_compatibility':True}


class SmokeTransport(httpx2.BaseTransport):
    def __init__(self, contract, accounting, inner=None):
        self.contract, self.accounting = contract, accounting
        self.inner = inner if inner is not None else httpx2.HTTPTransport()
        self.sent = set()

    def handle_request(self, request):
        self.contract.check_approval()
        self.contract.validate_dispatch(self.accounting)
        if self.accounting.pool != self.contract.pool or Decimal(str(self.accounting.maximum_usd)) != Decimal('.2'):
            raise PermissionError('Incorrect approved-cell reservation policy')
        if str(request.url) != 'https://openrouter.ai/api/v1/responses' or request.method != 'POST':
            raise PermissionError('Only the approved Responses endpoint is allowed')
        payload = json.loads(request.content)
        payload['extra_body'] = {'provider':payload.pop('provider')}
        state = json.loads(payload['input'][1]['content'][0]['text'])
        self.contract.validate_request(payload, state['actions_used'], state['actions_remaining'])
        digest = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()
        pending = [attempt for attempt in self.accounting.ledger.snapshot()['attempts']
            if attempt['pool'] == self.contract.pool and attempt['state'] == 'reserved' and attempt['request_sha256'] == digest]
        if len(pending) != 1 or pending[0]['reserved'] != 200_000_000:
            raise PermissionError('Dispatch needs one matching reserved cell attempt')
        identity = (pending[0]['request_id'], pending[0]['retry_number'])
        if identity in self.sent:
            raise PermissionError('Attempt already dispatched; no hidden resend')
        self.sent.add(identity)
        return self.inner.handle_request(request)

    def close(self):
        self.inner.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--approval', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--env-file', required=True)
    parser.add_argument('--phase', choices=['smoke','primary'], default='smoke')
    parser.add_argument('--model')
    parser.add_argument('--game')
    parser.add_argument('--smoke-review', type=Path)
    args = parser.parse_args()
    contract = approved_contract(args.protocol, args.approval, phase=args.phase, model=args.model,
                                 game=args.game, review=args.smoke_review)
    runtime = contract.args(args.output)
    runtime.env_file = args.env_file
    with urllib.request.urlopen('https://openrouter.ai/api/v1/models/' + runtime.model + '/endpoints', timeout=30) as response:
        endpoint_data = json.load(response)
    pricing = check_endpoint(endpoint_data, contract)
    args.ledger.parent.mkdir(parents=True, exist_ok=True)
    if args.phase == 'primary' and not args.ledger.exists():
        raise PermissionError('Primary trials cannot recreate the campaign budget after smoke')
    pools = {name:value / 1_000_000_000 for name,value in validate_manifest(contract.manifest()).items()}
    ledger = (SpendLedger(args.ledger, contract.sha256) if args.ledger.exists()
              else SpendLedger.create(args.ledger, contract.sha256, 20, pools))
    accounting = RequestAccounting(ledger, contract.pool, '.2', request_timeout=runtime.api_timeout)
    contract.validate_runtime(runtime, accounting)
    if any(attempt['pool'] == contract.pool for attempt in ledger.snapshot()['attempts']):
        raise PermissionError('Cell already attempted; review before any recovery')
    label = 'smoke' if args.phase == 'smoke' else 'primary-' + hashlib.sha256(contract.pool.encode()).hexdigest()[:16]
    claim = args.ledger.with_suffix('.' + label + '-started.json')
    with claim.open('x') as output:
        json.dump({'contract':contract.metadata(), 'pricing':pricing, 'output':str(args.output)}, output, indent=2)
    with args.ledger.with_suffix('.' + label + '-endpoint-evidence.json').open('x') as output:
        json.dump(endpoint_data, output, indent=2)

    def client_factory(timeout):
        contract.check_approval()
        return OpenAI(api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
            max_retries=0, timeout=timeout,
            http_client=httpx2.Client(transport=SmokeTransport(contract, accounting), timeout=timeout, trust_env=False))

    run(runtime, accounting=accounting, contract=contract, client_factory=client_factory)


if __name__ == '__main__':
    main()
