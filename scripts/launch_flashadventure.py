"""Run the newly authorized room-escape pilot with the unchanged C2 player."""
import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'validation/collection-c2-20261015'
RUNTIME = ROOT / 'validation/flashadventure-c2-environment-v1'
sys.path.insert(0, str(RUNTIME))

import httpx2
from openai import OpenAI

from lakebench.__main__ import run
from lakebench.calibration_smoke import SmokeTransport, check_endpoint
from lakebench.protocol import TrialContract, unique_object, validate_manifest
from lakebench.retrying import RequestAccounting
from lakebench.spending import SpendLedger, money_units
from flashadventure_environment import AuthorEmbed, PROFILE, SLUGS


BATCH_ID = 'lakebench-flashadventure-c3-matched-pilot-1000'
MODELS = {'deepseek/deepseek-v4.1-flash': 'deepinfra/fp8', 'qwen/qwen3.8-27b': 'deepinfra/bf16'}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def checked_pools(manifest):
    pools = validate_manifest(manifest)
    reference = json.loads((BASE / 'experiments/lake-arles-c2-1000.json').read_text())
    if (manifest['id'] != BATCH_ID or manifest.get('primary_only') is not True
            or {game['id'] for game in manifest['games']} != set(SLUGS)
            or len(pools) != 4 or set(pools.values()) != {money_units(100)}):
        raise PermissionError('Only the declared two-model/two-game pilot is authorized')
    for field in ('player', 'models', 'transport', 'retry_policy_proposal'):
        if manifest[field] != reference[field]:
            raise PermissionError('The FlashAdventure pilot must preserve C2 player settings: ' + field)
    if manifest['environment_profile']['id'] != PROFILE:
        raise PermissionError('Unapproved environment adapter')
    for relative, expected in manifest['implementation_hashes'].items():
        path = (ROOT / relative).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != expected:
            raise PermissionError('A declared player/adapter implementation changed')
    for game in manifest['games']:
        if (game['url'] != 'https://masasgames.com/' + SLUGS[game['id']]
                or len(game['accepted_build_sha256']) != 64):
            raise PermissionError('Unexpected author URL or missing accepted build')
    return pools


@dataclass(frozen=True)
class ComparatorContract(TrialContract):
    approval_source: str
    approval_sha256: str

    def check_approval(self):
        raw = Path(self.approval_source).read_bytes()
        approval = json.loads(raw, object_pairs_hook=unique_object)
        checked_pools(self.manifest())
        if (hashlib.sha256(raw).hexdigest() != self.approval_sha256
                or approval.get('approved') is not True or approval.get('batch_id') != BATCH_ID
                or approval.get('protocol_sha256') != self.sha256
                or approval.get('run_count') != 4 or approval.get('per_run_cap_usd') != 100
                or not approval.get('owner_authorization')
                or approval.get('execution_environment') != 'cluster_slurm'
                or self.phase != 'primary' or self.repetition != 1):
            raise PermissionError('Missing, changed or out-of-scope comparator approval')
        return approval

    def metadata(self):
        self.check_approval()
        return super().metadata() | {'paid_execution_authorized': True,
            'approval_sha256': self.approval_sha256, 'batch_id': BATCH_ID,
            'environment_profile': PROFILE, 'stage': 'matched_comparator_development_pilot'}

    def validate_runtime(self, args, accounting):
        approval = self.check_approval()
        if accounting is None or accounting.ledger.path != Path(approval['ledger_path']).resolve():
            raise PermissionError('The comparator uses its own separately approved ledger')
        if getattr(args, 'resume_run', None):
            raise PermissionError('This entry point cannot resume or pad a terminal episode')
        super().validate_runtime(args, accounting)

    def validate_dispatch(self, accounting):
        if not os.environ.get('LAKEBENCH_SLURM_JOB_ID', '').isdigit():
            raise PermissionError('Comparator inference must run in the declared Cluster Slurm job')
        self.validate_runtime(self.args('unused'), accounting)


def approved_contract(protocol, approval, model, game):
    base = TrialContract.compile(protocol, model, game)
    approval = Path(approval).resolve()
    contract = ComparatorContract(**vars(base), approval_source=str(approval), approval_sha256=digest(approval))
    contract.check_approval()
    return contract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('protocol', 'approval', 'ledger', 'output', 'env-file'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--model', choices=tuple(MODELS), required=True)
    parser.add_argument('--game', choices=tuple(SLUGS), required=True)
    parser.add_argument('--initialize-ledger', action='store_true')
    parser.add_argument('--preflight-only', action='store_true')
    options = parser.parse_args()
    contract = approved_contract(options.protocol, options.approval, options.model, options.game)
    approval = contract.check_approval()
    if options.ledger.resolve() != Path(approval['ledger_path']).resolve():
        raise PermissionError('Requested ledger differs from the owner approval')
    if options.initialize_ledger:
        pools = {name: amount / 1e9 for name, amount in checked_pools(contract.manifest()).items()}
        SpendLedger.create(options.ledger, contract.sha256, 400, pools, max_extra_attempts=20)
        print('Initialized four separate $100 comparator pools; no model calls made.', flush=True)
        return
    ledger = SpendLedger(options.ledger, contract.sha256)
    runtime = contract.args(options.output)
    runtime.env_file = str(options.env_file)
    accounting = RequestAccounting(ledger, contract.pool, '.2', request_timeout=runtime.api_timeout)
    contract.validate_runtime(runtime, accounting)
    if any(attempt['pool'] == contract.pool for attempt in ledger.snapshot()['attempts']):
        raise PermissionError('This cell already has requests; do not start a duplicate episode')
    if options.preflight_only:
        print(json.dumps({'protocol_sha256': contract.sha256, 'model': runtime.model,
            'game': contract.game_id, 'decision_limit': runtime.steps,
            'per_original_run_cap_usd': runtime.estimated_cost_budget, 'paid_calls': 0}), flush=True)
        return
    with urllib.request.urlopen('https://openrouter.ai/api/v1/models/' + runtime.model + '/endpoints', timeout=30) as response:
        pricing = check_endpoint(json.load(response), contract)
    adapter = AuthorEmbed(options.game)

    def client_factory(timeout):
        contract.validate_dispatch(accounting)
        folder = adapter.folder
        evidence = adapter.write(folder)
        game = next(item for item in contract.manifest()['games'] if item['id'] == options.game)
        environment = json.loads((folder / 'environment.json').read_text())
        if (evidence['build_sha256'] != game['accepted_build_sha256']
                or environment['browser_version'] != '153.0.8010.12'
                or environment['url'] != game['url'] or not environment['fresh_context']
                or environment['resumed_from'] is not None or environment['setup'] != 'launch-console'):
            raise PermissionError('The actual game build, browser or fresh-start environment differs')
        review = {'method': 'operator_ready_after_inspecting_launch_screenshots',
                  'initial_sha256': digest(folder / 'initial.png'), 'environment': evidence,
                  'slurm_job_id': os.environ['LAKEBENCH_SLURM_JOB_ID'],
                  'pricing': pricing, 'model_context_has_no_walkthrough_or_milestones': True}
        (folder / 'start-review.json').write_text(json.dumps(review, indent=2) + '\n')
        identity = hashlib.sha256(contract.pool.encode()).hexdigest()[:16]
        with options.ledger.with_suffix('.' + identity + '-started.json').open('x') as output:
            json.dump({'pool': contract.pool, 'run': str(folder.resolve()), 'review': review}, output, indent=2)
        return OpenAI(api_key=os.environ['OPENROUTER_API_KEY'], base_url='https://openrouter.ai/api/v1',
            max_retries=0, timeout=timeout, http_client=httpx2.Client(
                transport=SmokeTransport(contract, accounting), timeout=timeout, trust_env=False))

    run(runtime, accounting=accounting, contract=contract, client_factory=client_factory, environment_adapter=adapter)


if __name__ == '__main__':
    main()
