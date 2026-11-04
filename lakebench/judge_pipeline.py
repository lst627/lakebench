"""Run the fixed process judge against a single recorded run, offline-first.

This wraps the existing evidence packager and API runner so `lakebench grade
--judge` works without a separate approval file. It keeps the safety properties
that matter: a hard per-run spending cap, a receipt per request, and a ledger.
"""
import json
from pathlib import Path

from .judge_evidence import digest, read_json, write_json

DEFAULT_CAP_USD = 15.0
PER_REQUEST_USD = 0.20


def load_verdicts(run):
    """Read previously stored verdicts for a run, if any."""
    store = Path(run) / 'judge' / 'verdicts'
    if not store.is_dir():
        return []
    return [read_json(p) for p in sorted(store.glob('*.json'))]


def _normalized_verdicts(bundle, reviewer):
    """Read saved reviews and normalize provider shorthand before aggregation."""
    from .judge_api import normalize_input_references
    from .judge_evidence import load_packet

    verdicts = []
    directory = Path(bundle) / 'reviews' / reviewer
    for path in sorted(directory.glob('*.json')):
        record = read_json(path)
        verdict = record['verdict']
        packet, packet_hash, _ = load_packet(bundle, verdict['packet_id'])
        try:
            verdict, _ = normalize_input_references(verdict, packet, packet_hash)
        except ValueError:
            pass
        verdicts.append(verdict)
    return verdicts


def judge_run(run, env_file=Path('.env'), judge_model=None,
              cap_usd=DEFAULT_CAP_USD, repository=None, game=None, sender=None):
    """Judge one run, then return billing counts and its process profile."""
    from . import games
    from . import models
    from . import package_judge_bundle
    from .diagnosis import profile_from_verdicts
    from .grade import infer_game
    from .judge_api import implementation_digest, run_approved, validate_approval

    run = Path(run).resolve()
    repository = Path(repository or Path(__file__).resolve().parent.parent).resolve()
    if load_verdicts(run):
        raise SystemExit(f'Error: {run} already has judge verdicts; refusing to overwrite.')

    game_key = game or infer_game(run)
    if game_key is None:
        raise SystemExit('Error: cannot infer the game from the run; pass --game.')
    game = games.lookup(game_key)

    judge = models.lookup_judge(judge_model)

    judge_dir = run / 'judge'
    bundle = judge_dir / 'bundle'
    if bundle.exists():
        raise SystemExit(f'Error: {bundle} exists; remove it to re-judge.')
    manifest = judge_dir / 'manifest.json'
    judge_dir.mkdir(parents=True, exist_ok=True)
    write_json(manifest, {'evaluation_scope': 'single_run_process_judge',
                          'runs': [{'id': run.name, 'game': game_key, 'run': str(run),
                                    'rubric': game.rubric}]})
    package_judge_bundle.build(manifest, run.parent, repository, bundle)

    webp = judge_dir / 'bundle-webp'
    from . import prepare_transport
    prepare_transport.convert(bundle, webp)

    manifest_data = read_json(webp / 'manifest.json')
    packet_ids = [p['packet_id'] for p in manifest_data['packets']]
    approval = {
        'approved': True, 'scope': 'retrospective_judge_only',
        'owner_authorization': 'Caller invoked `lakebench grade --judge`, which is the authorization '
                               'for this single-run process judgement under the stated cap.',
        'bundle_path': str(webp.resolve()),
        'bundle_manifest_sha256': digest((webp / 'manifest.json').read_bytes()),
        'implementation_sha256': implementation_digest(),
        'judge_model': judge.model_id, 'provider_only': judge.provider_only,
        'expected_returned_models': list(judge.expected_returned_models or (judge.model_id,)),
        'reviewer_id': 'lakebench-grade-judge', 'schema_profile': judge.schema_profile,
        'reasoning_effort': judge.effort, 'temperature': judge.temperature,
        'max_output_tokens': judge.max_output_tokens,
        'max_images_per_request': judge.max_images_per_request,
        'max_request_bytes': 19000000, 'timeout_seconds': 600,
        'cap_usd': cap_usd, 'max_request_usd': PER_REQUEST_USD,
        'max_calls': max(1, int(cap_usd / PER_REQUEST_USD)),
        'max_verdict_repairs': 2, 'explicit_validator_contract': True,
        'packet_ids': packet_ids,
        'provider_max_price': {'prompt': 0.75, 'completion': 3.75},
        'pricing_and_capability_review': 'Set by lakebench grade --judge; verify live pricing before '
                                         'large runs.',
        'no_new_player_trials': True,
    }
    validate_approval(approval, webp)
    approval_path = webp / 'approval.json'
    write_json(approval_path, approval)
    summary = run_approved(webp, approval_path, env_file, sender=sender)

    verdict_store = judge_dir / 'verdicts'
    verdict_store.mkdir(parents=True, exist_ok=True)
    for path in (webp / 'reviews' / approval['reviewer_id']).glob('*.json'):
        record = read_json(path)
        write_json(verdict_store / path.name, record['verdict'])
    verdicts = _normalized_verdicts(webp, approval['reviewer_id'])
    summary['process'] = profile_from_verdicts(verdicts)
    return summary
