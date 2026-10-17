"""Accounted Lake/Arles collection under one explicit four-run approval."""
import argparse
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import urllib.request
from zoneinfo import ZoneInfo

import httpx2
from openai import OpenAI

from .__main__ import run
from .calibration_smoke import SmokeTransport, check_endpoint
from .protocol import TrialContract, unique_object, validate_manifest
from .retrying import RequestAccounting
from .spending import SpendLedger, money_units


BATCH_ID = 'lakebench-lake-arles-c2-1000'
MODELS = {'deepseek/deepseek-v4.1-flash': 'deepinfra/fp8', 'qwen/qwen3.8-27b': 'deepinfra/bf16'}
GAMES = {
    'the-lake': ('https://www.newgrounds.com/portal/view/657107', '2919f42c4d4c4cf25b2eb2e15880baab9078d2d70f1bfb173b5927cff48abdf7'),
    'arles': ('https://www.newgrounds.com/portal/view/659187', '4fc8d5516cc44550a23e3ab189faa619e4793b4e36f66924c69cfa4c6b6e1ea8'),
}


def device_window_open(now=None):
    current = now or datetime.now(ZoneInfo('America/Vancouver'))
    return 10 <= current.hour or (current.hour == 0 and current.minute < 40)


def collection_pools(manifest):
    pools = validate_manifest(manifest)
    if (manifest.get('id') != BATCH_ID or manifest.get('primary_only') is not True
            or manifest['run_matrix']['primary_repetitions_per_cell'] != 1
            or {row['id'] for row in manifest['models']} != set(MODELS)
            or {row['id'] for row in manifest['games']} != set(GAMES)
            or len(pools) != 4 or set(pools.values()) != {money_units(100)}):
        raise PermissionError('Only the approved four cells with $100 per cell are permitted')
    for model in manifest['models']:
        if model['provider_only'] != MODELS[model['id']] or model['effort'] != 'low':
            raise PermissionError('The approved model/provider/reasoning condition changed')
    for game in manifest['games']:
        if (game['url'], game.get('swf_sha256')) != GAMES[game['id']]:
            raise PermissionError('The approved game build changed')
    return pools


@dataclass(frozen=True)
class CollectionContract(TrialContract):
    approval_source: str
    approval_sha256: str

    def check_approval(self):
        raw = Path(self.approval_source).read_bytes()
        approval = json.loads(raw, object_pairs_hook=unique_object)
        collection_pools(self.manifest())
        if (hashlib.sha256(raw).hexdigest() != self.approval_sha256
                or approval.get('approved') is not True or approval.get('batch_id') != BATCH_ID
                or approval.get('protocol_sha256') != self.sha256
                or approval.get('per_run_cap_usd') != 100 or approval.get('run_count') != 4
                or self.phase != 'primary' or self.repetition != 1):
            raise PermissionError('Missing, changed or out-of-scope collection approval')
        return approval

    def metadata(self):
        self.check_approval()
        return super().metadata() | {'paid_execution_authorized': True,
            'approval_sha256': self.approval_sha256, 'batch_id': BATCH_ID,
            'stage': 'controlled_input_development_collection'}

    def validate_runtime(self, args, accounting):
        approval = self.check_approval()
        if accounting is None or accounting.ledger.path != Path(approval['ledger_path']).resolve():
            raise PermissionError('Collection approval is bound to its separate ledger')
        if getattr(args, 'resume_run', None):
            raise PermissionError('Recovery needs a separately verified state and cumulative accounting permit')
        super().validate_runtime(args, accounting)

    def validate_dispatch(self, accounting):
        self.validate_runtime(self.args('unused'), accounting)
        if not device_window_open():
            raise InterruptedError('Local device shutdown window; preserve this as an operational interruption')


def approved_contract(protocol, approval, model, game):
    base = TrialContract.compile(protocol, model, game)
    approval = Path(approval).resolve()
    contract = CollectionContract(**vars(base), approval_source=str(approval),
        approval_sha256=hashlib.sha256(approval.read_bytes()).hexdigest())
    contract.check_approval()
    return contract


def verify_environment(output, contract):
    folders = [folder for folder in Path(output).iterdir() if folder.is_dir() and (folder / 'environment.json').exists()]
    if len(folders) != 1:
        raise PermissionError('A new cell must have exactly one initialized game run')
    folder = folders[0]
    environment = json.loads((folder / 'environment.json').read_text())
    expected_url, expected_hash = GAMES[contract.game_id]
    if (environment['url'] != expected_url or environment['setup'] != 'launch-console'
            or environment.get('fresh_context') is not True or environment.get('resumed_from') is not None
            or environment.get('browser_version') != '153.0.8010.12'
            or not any(resource.get('sha256') == expected_hash and resource.get('status') == 200
                for resource in environment['game_resources'])):
        raise PermissionError('Fresh setup, browser, or accepted game-build evidence does not match')
    image = folder / 'initial.png'
    if not image.is_file():
        raise PermissionError('Initial scene screenshot is missing')
    evidence = {'game': contract.game_id, 'swf_sha256': expected_hash,
        'browser_version': environment['browser_version'],
        'initial_sha256': hashlib.sha256(image.read_bytes()).hexdigest(),
        'start_confirmation': 'Operator inspected setup screenshots and explicitly entered ready',
        'automatic_semantic_scene_detector': False}
    (folder / 'start-review.json').write_text(json.dumps(evidence, indent=2) + '\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--approval', type=Path, required=True)
    parser.add_argument('--ledger', type=Path, required=True)
    parser.add_argument('--model', choices=tuple(MODELS), required=True)
    parser.add_argument('--game', choices=tuple(GAMES), required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--env-file', type=Path, required=True)
    parser.add_argument('--initialize-ledger', action='store_true')
    options = parser.parse_args()
    contract = approved_contract(options.protocol, options.approval, options.model, options.game)
    approval = contract.check_approval()
    if options.ledger.resolve() != Path(approval['ledger_path']).resolve():
        raise PermissionError('Requested ledger differs from the approved ledger')
    if options.initialize_ledger:
        options.ledger.parent.mkdir(parents=True, exist_ok=True)
        pools = {name: amount / 1_000_000_000 for name, amount in collection_pools(contract.manifest()).items()}
        SpendLedger.create(options.ledger, contract.sha256, 400, pools)
        print('Initialized four separate $100 pools; no model calls made.', flush=True)
        return
    if not device_window_open():
        raise PermissionError('Do not start a local collection during the shutdown window')
    if not options.ledger.is_file():
        raise PermissionError('Initialize the separate collection ledger exactly once before starting cells')
    runtime = contract.args(options.output)
    runtime.env_file = str(options.env_file)
    with urllib.request.urlopen('https://openrouter.ai/api/v1/models/' + options.model + '/endpoints', timeout=30) as response:
        endpoints = json.load(response)
    pricing = check_endpoint(endpoints, contract)
    selected = next(endpoint for endpoint in endpoints['data']['endpoints'] if endpoint.get('tag') == runtime.provider_only)
    if 'reasoning_effort' not in selected['supported_parameters']:
        raise PermissionError('The pinned endpoint does not advertise the requested reasoning control')
    ledger = SpendLedger(options.ledger, contract.sha256)
    accounting = RequestAccounting(ledger, contract.pool, '.2', request_timeout=runtime.api_timeout)
    contract.validate_runtime(runtime, accounting)
    if any(attempt['pool'] == contract.pool for attempt in ledger.snapshot()['attempts']):
        raise PermissionError('This cell has prior attempts; do not start a duplicate episode')
    label = hashlib.sha256(contract.pool.encode()).hexdigest()[:16]
    claim = options.ledger.with_suffix('.' + label + '-started.json')
    with claim.open('x') as target:
        json.dump({'contract': contract.metadata(), 'pricing': pricing, 'output': str(options.output)}, target, indent=2)
    with options.ledger.with_suffix('.' + label + '-endpoint-evidence.json').open('x') as target:
        json.dump(endpoints, target, indent=2)

    def client_factory(timeout):
        contract.check_approval()
        verify_environment(options.output, contract)
        return OpenAI(api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
            max_retries=0, timeout=timeout, http_client=httpx2.Client(
                transport=SmokeTransport(contract, accounting), timeout=timeout, trust_env=False))

    run(runtime, accounting=accounting, contract=contract, client_factory=client_factory)


if __name__ == '__main__':
    main()
