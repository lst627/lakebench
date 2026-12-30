"""Build a judge evidence bundle from recorded runs of any model.

One entry point for every LakeBench run family: diagnostic checkpoints, the C2
full-game pair, Astra, and Opus. The manifest declares what to judge; this
module resolves each run's metadata from whichever schema that run used and
emits the standard packet format the fixed judge contract already consumes.

Read-only over the evidence. Writes only into a new bundle directory. Never
authorises a paid call - judging is a separate, approved step.

Manifest schema
---------------
{
  "evaluation_scope": "...",                       # recorded in the bundle
  "models": {"deepseek": {"id": "deepseek/...", "provider_only": "..."}},   # optional
  "runs": [
    {
      "id": "c2-deepseek-arles",
      "game": "arles",
      "run": "<path to the terminal segment>",
      "run_segments": ["<segment>", ...],          # optional; ancestry order
      "expected_decisions": 767,                   # optional; read from summary
      "rubric": "rubrics/core-five-v1-draft/arles.json",
      "model": "deepseek/deepseek-v4.1-flash",     # optional; overrides lookup
      "provider_only": "deepinfra/fp8",
      "model_key": "deepseek"                      # optional; key into "models"
    }
  ]
}

Metadata resolution order for model/provider: explicit field, then the optional
"models" map via "model_key", then the run's own config.json, then
summary["assignment"]["model"] via the map.
"""
import argparse
import hashlib
import json
from decimal import Decimal
from pathlib import Path

from .judge import judge_spec
from .judge_evidence import (action_view, digest, image_bytes, read_json,
                             trajectory_stats, write_json)

WINDOW = 8
CONTEXT = 2
# Terminal episode stops, including the upstream harness's weighted-token cap.
# "blocked" is a model's own declaration, recorded rather than treated as error.
FINAL_STATUSES = {'action_budget', 'completion_claim_unverified', 'model_no_action', 'no_action',
                  'decision_budget', 'estimated_cost_budget', 'weighted_token_budget',
                  'local_success', 'blocked'}


class UnpricedPlayerDecision(ValueError):
    """A recorded decision has no provider-reported cost."""


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def windows(total):
    return [(s, min(total, s + WINDOW - 1)) for s in range(1, total + 1, WINDOW)]


def resolve_segments(item, workspace):
    segments = item.get('run_segments') or [item['run']]
    return [(workspace / s).resolve() for s in segments]


def collect_records(folders):
    records = []
    for seg in folders:
        path = seg / 'steps.jsonl'
        if not path.is_file():
            raise ValueError(f'{seg}: missing steps.jsonl')
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line:
                continue
            entry = json.loads(line)
            if entry.get('decision_recorded') and (not entry.get('after') or entry.get('execution_uncertain')):
                raise ValueError(f'{seg}: uncertain decision evidence')
            if entry.get('after') and not entry.get('error'):
                records.append((seg, entry))
    return records


def run_status(folders):
    """Terminal status of the episode, from the last segment that has a summary."""
    for seg in reversed(folders):
        summary_path = seg / 'summary.json'
        if summary_path.is_file():
            summary = read_json(summary_path)
            status = summary.get('status') or summary.get('phase')
            return status, summary
    raise ValueError('No summary.json found in any segment')


def episode_player_cost(folders):
    """Sum each segment's incremental cost, including interrupted segments."""
    total = Decimal('0')
    for segment in folders:
        summary_path = segment / 'summary.json'
        summary = read_json(summary_path) if summary_path.is_file() else {}
        cost = summary.get('estimated_cost_usd')
        if cost is None:
            costs = []
            for line in (segment / 'steps.jsonl').read_text().splitlines():
                row = json.loads(line)
                usage = row.get('usage') or {}
                if usage.get('cost') is not None:
                    costs.append(Decimal(str(usage['cost'])))
                elif row.get('decision_recorded'):
                    raise UnpricedPlayerDecision(f'{segment}: recorded decision has no priced usage')
            if not costs:
                raise ValueError(f'{segment}: no player cost in summary or steps')
            cost = sum(costs, Decimal('0'))
        total += Decimal(str(cost))
    return float(total)


def resolve_identity(item, folders, summary, model_map):
    model = item.get('model')
    provider = item.get('provider_only')
    key = item.get('model_key')
    if not (model and provider):
        config_path = folders[0] / 'config.json'
        if config_path.is_file():
            config = read_json(config_path)
            model = model or config.get('model')
            provider = provider or config.get('provider_only')
    if not (model and provider):
        assignment = summary.get('assignment') or {}
        key = key or assignment.get('model')
        entry = model_map.get(key) or {}
        model = model or entry.get('id')
        provider = provider or entry.get('provider_only')
    if not model or not provider:
        raise ValueError(f"{item['id']}: cannot resolve model/provider; declare them in the manifest")
    return model, provider


def build(manifest_path, workspace, repository, output, require_terminal=True):
    workspace = Path(workspace).resolve()
    repository = Path(repository).resolve()
    output = Path(output).resolve()
    manifest = read_json(manifest_path)
    model_map = manifest.get('models') or {}

    spec = judge_spec(repository)
    spec_hash = digest(json.dumps(spec, sort_keys=True, separators=(',', ':'), allow_nan=False).encode())

    # Check terminality before creating the bundle, so an ineligible episode
    # cannot leave behind a directory that a later retry mistakes for a bundle.
    if require_terminal:
        for item in manifest['runs']:
            status, _ = run_status(resolve_segments(item, workspace))
            if status not in FINAL_STATUSES:
                raise ValueError(f"{item['id']}: status {status!r} is not a terminal model outcome")

    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    for name in ('assets', 'packets', 'reviews'):
        (output / name).mkdir(mode=0o700)
    write_json(output / 'judge-spec.json', spec)

    bundle = {'schema_version': 1, 'kind': 'retrospective_judge_bundle',
              'spec_sha256': spec_hash, 'source_manifest_sha256': sha(manifest_path),
              'window_size': WINDOW, 'context_decisions': CONTEXT, 'sample_windows': None,
              'retrieved_context_decisions_limit': 0, 'seed': 0,
              'cases': [], 'packets': [], 'player_api_calls': 0,
              'status': 'prepared_without_external_judge_calls',
              'evaluation_scope': manifest.get('evaluation_scope', 'unspecified')}

    for item in manifest['runs']:
        folders = resolve_segments(item, workspace)
        status, summary = run_status(folders)
        if require_terminal and status not in FINAL_STATUSES:
            raise ValueError(f"{item['id']}: status {status!r} is not a terminal model outcome")

        records = collect_records(folders)
        expected = item.get('expected_decisions') or summary.get('decisions_received')
        if len(records) != expected:
            raise ValueError(f"{item['id']}: {len(records)} decision records but expected {expected}")

        model, provider = resolve_identity(item, folders, summary, model_map)
        # The judge assigns every event to a puzzle. A rubric with no real
        # milestones leaves it nothing to choose from, so it files events as
        # "unassigned" and the per-dimension aggregates come out null or biased.
        # Require the game's real rubric.
        rubric_ref = item.get('rubric') or item.get('draft_outcome_rubric')
        if not rubric_ref:
            raise ValueError(f"{item['id']}: manifest needs 'rubric' or 'draft_outcome_rubric'")
        rubric_path = (repository / rubric_ref).resolve()
        if not rubric_path.is_file():
            raise ValueError(f"{item['id']}: rubric not found: {rubric_ref}")
        rubric = read_json(rubric_path)
        placeholder = {'process_only_placeholder'}
        if not rubric.get('milestones') or placeholder & {m.get('id') for m in rubric['milestones']}:
            raise ValueError(
                f"{item['id']}: rubric {rubric_ref} has no real milestones. "
                'The judge needs them to assign events to puzzles; a placeholder '
                'rubric produces unassigned events and unusable process scores.')
        hidden = [model, provider] + [x.split('/')[0] for x in (model, provider) if x]

        ancestry = '|'.join(f'{s.name}:{sha(s / "steps.jsonl")}' for s in folders)
        case_id = 'case-' + digest(f"{item['id']}:{ancestry}".encode())[:16]
        stats = trajectory_stats(records)

        try:
            player_cost = episode_player_cost(folders)
        except UnpricedPlayerDecision:
            player_cost = None

        case = {'case_id': case_id, 'source_id': item['id'], 'game': item['game'],
                'condition': item.get('condition') or 'notes', 'model': model,
                'provider_only': provider, 'phase': status, 'local_success': item.get('local_success'),
                'conditions': {'model': model, 'provider_only': provider,
                               'condition': item.get('condition') or 'notes',
                               'effort': item.get('effort', 'low')},
                'hashes_verified': 2 * len(records),
                'recorded_player_cost_usd': player_cost,
                'recorded_player_cost_status': 'available' if player_cost is not None else 'unavailable',
                'sources': [{'run_id': s.name, 'steps_sha256': sha(s / 'steps.jsonl'),
                             'summary_sha256': sha(s / 'summary.json') if (s / 'summary.json').is_file() else None}
                            for s in folders],
                'stats': stats,
                'outcome_rubric': {'id': rubric['id'], 'version': rubric['version'],
                                   'status': rubric.get('status', 'draft'),
                                   'milestone_count': len(rubric['milestones'])},
                'outcomes': None,
                'evaluation_scope': manifest.get('evaluation_scope', 'unspecified')}

        for start, end in windows(len(records)):
            packet_id = f'{case_id}-d{start:04d}-{end:04d}'
            supplied = list(range(max(1, start - CONTEXT), min(len(records), end + CONTEXT) + 1))
            packet = {'schema_version': 1, 'case_id': case_id, 'packet_id': packet_id,
                      'game': item['game'], 'core_start': start, 'core_end': end,
                      'context_start': min(supplied), 'source_decisions': len(records),
                      'budget_unit': 'decision_turns', 'spec_sha256': spec_hash,
                      'outcome_rubric': rubric,
                      'untrusted_trajectory_data': [], 'frames': []}
            for decision in supplied:
                source, entry = records[decision - 1]
                packet['untrusted_trajectory_data'].append({
                    'decision': decision, 'action': action_view(entry, hidden),
                    'executed': entry.get('executed', True),
                    'rejected': bool(entry.get('action_error'))})
                for role in ('before', 'after'):
                    data, image_hash = image_bytes(source, entry, role)
                    asset = 'assets/' + image_hash + '.png'
                    target = output / asset
                    if not target.exists():
                        with open(target, 'xb') as handle:
                            handle.write(data)
                    packet['frames'].append({'ref': f'd{decision:04d}_{role}', 'decision': decision,
                                             'role': role, 'sha256': image_hash, 'asset': asset})
            packet_hash = digest(json.dumps(packet, sort_keys=True, separators=(',', ':'),
                                            allow_nan=False).encode())
            write_json(output / 'packets' / (packet_id + '.json'), packet)
            bundle['packets'].append({'packet_id': packet_id, 'case_id': case_id,
                                      'sha256': packet_hash, 'core_start': start, 'core_end': end,
                                      'image_count': len(packet['frames']),
                                      'selection': 'full_coverage'})
        bundle['cases'].append(case)

    write_json(output / 'manifest.json', bundle)
    return bundle


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--manifest', required=True, type=Path)
    parser.add_argument('--workspace', required=True, type=Path)
    parser.add_argument('--repository', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--no-final', action='store_true', help='do not require summary status to be terminal')
    args = parser.parse_args()
    bundle = build(args.manifest, args.workspace, args.repository, args.output,
                   require_terminal=not args.no_final)
    print(json.dumps({'cases': len(bundle['cases']), 'packets': len(bundle['packets']),
                      'decisions': sum(c['stats']['returned_decisions'] for c in bundle['cases']),
                      'output': str(args.output.resolve())}))


if __name__ == '__main__':
    main()
