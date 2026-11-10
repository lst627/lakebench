"""Run the fixed process judge against a single recorded run, offline-first.

This wraps the existing evidence packager and API runner so `lakebench grade
--judge` works without a separate approval file. It keeps the safety properties
that matter: a hard per-run spending cap, a receipt per request, and a ledger.
"""
import json
from pathlib import Path

from .judge_evidence import digest, read_json, write_json

# Conservative per-request reservation used to bound max_calls. Actual measured
# cost is ~$0.03/call; the reservation stays deliberately high as a safety bound.
PER_REQUEST_USD = 0.20
# Legacy flat default, retained only as a floor. A full 1,000-decision run needs
# 125 packets (WINDOW=8), so a $15 flat cap stops at 75 calls = 60% coverage.
LEGACY_DEFAULT_CAP_USD = 15.0


def cap_for_packets(packet_count, per_request_usd=PER_REQUEST_USD, repair_headroom=0.2):
    """Cap sized to cover every packet *plus* validator-repair headroom.

    Repairs consume call slots (`max_calls` counts every call), so a cap sized to
    exactly `packet_count` will still miss the tail packets whenever any first-pass
    verdict is rejected. Headroom defaults to 20%; never below the legacy floor.
    """
    import math
    with_headroom = packet_count * (1 + repair_headroom)
    needed = with_headroom * per_request_usd
    return max(LEGACY_DEFAULT_CAP_USD, math.ceil(needed * 100) / 100)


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
              cap_usd=None, repository=None, game=None, sender=None):
    """Judge one run, then return billing counts and its process profile.

    ``cap_usd=None`` (default) sizes the cap to the run's own packet count so a
    single pass covers every packet. Pass an explicit ``cap_usd`` to bound spend,
    accepting partial coverage (reported in ``coverage``)."""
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
    resolved_cap = cap_for_packets(len(packet_ids)) if cap_usd is None else cap_usd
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
        'cap_usd': resolved_cap, 'max_request_usd': PER_REQUEST_USD,
        'max_calls': max(1, int(resolved_cap / PER_REQUEST_USD)),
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
    judged = summary['completed_new_reviews'] + summary['cached_reviews']
    summary['total_packets'] = len(packet_ids)
    summary['judged_packets'] = judged
    summary['coverage'] = round(judged / len(packet_ids), 4) if packet_ids else 0.0
    summary['full_coverage'] = judged >= len(packet_ids)
    if not summary['full_coverage']:
        summary['coverage_warning'] = (
            f"Partial coverage: {judged}/{len(packet_ids)} packets "
            f"({100 * summary['coverage']:.1f}%). Process means are over the "
            "covered packets only and are biased toward the covered phase; raise "
            "--judge-cap to cover every packet.")

    verdict_store = judge_dir / 'verdicts'
    verdict_store.mkdir(parents=True, exist_ok=True)
    for path in (webp / 'reviews' / approval['reviewer_id']).glob('*.json'):
        record = read_json(path)
        write_json(verdict_store / path.name, record['verdict'])
    verdicts = _normalized_verdicts(webp, approval['reviewer_id'])
    summary['process'] = profile_from_verdicts(verdicts)
    return summary
