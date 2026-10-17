import hashlib
import json
import math
import os
from pathlib import Path
import random
import re

from .metrics import compute_metrics, load_trajectory, validate_rubric


ACTION_FIELDS = ('kind', 'x', 'y', 'end_x', 'end_y', 'key', 'milliseconds')
INPUT_KINDS = {'click', 'drag', 'key', 'wait'}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value).hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, value):
    path = Path(path)
    data = json.dumps(value, indent=2, allow_nan=False) + '\n'
    if path.exists():
        if path.read_text() == data:
            return
        raise FileExistsError(f'Refusing to overwrite {path.name}')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, 'w') as handle:
        handle.write(data)


def safe_file(root, relative):
    root = Path(root).resolve()
    path = (root / relative).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise ValueError('Evidence path is missing or escapes its root')
    return path


def image_bytes(folder, entry, role):
    name = entry.get(role)
    if not isinstance(name, str) or Path(name).name != name or not name.endswith('.png'):
        raise ValueError('Expected a recorded PNG basename')
    data = safe_file(folder, name).read_bytes()
    if len(data) < 24 or not data.startswith(b'\x89PNG\r\n\x1a\n') or data[12:16] != b'IHDR':
        raise ValueError('Evidence is not a PNG')
    actual = digest(data)
    if actual != entry.get(role + '_sha256'):
        raise ValueError(f'{role} image hash mismatch')
    return data, actual


def action_view(entry, hidden_labels=()):
    action = entry.get('action') or {}
    result = {field: action.get(field) for field in ACTION_FIELDS}
    note = action.get('note')
    if isinstance(note, str):
        for label in sorted(set(hidden_labels), key=len, reverse=True):
            if label:
                note = re.sub(re.escape(label), '[player identity masked]', note, flags=re.IGNORECASE)
        result['public_action_note'] = note[:500]
    return result


def trajectory_stats(records):
    kinds = {}
    repeat_candidates = []
    identical_frame_repeats = []
    previous_signature = None
    previous_before = None
    current_streak = longest_streak = 0
    executed = rejected = 0
    for decision, (_, entry) in enumerate(records, 1):
        action = entry.get('action') or {}
        kind = action.get('kind')
        is_input = entry.get('executed', True) is True and kind in INPUT_KINDS
        executed += is_input
        rejected += bool(entry.get('action_error'))
        if is_input:
            kinds[kind] = kinds.get(kind, 0) + 1
        signature = tuple(action.get(field) for field in ACTION_FIELDS) if is_input and kind != 'wait' else None
        if signature is not None and signature == previous_signature:
            repeat_candidates.append(decision)
            current_streak += 1
            if entry.get('before_sha256') == previous_before:
                identical_frame_repeats.append(decision)
        else:
            current_streak = int(signature is not None)
        longest_streak = max(longest_streak, current_streak)
        previous_signature = signature
        previous_before = entry.get('before_sha256')
    return {'returned_decisions': len(records), 'executed_inputs': executed,
            'rejected_decisions': rejected, 'executed_action_kinds': kinds,
            'adjacent_identical_action_candidate_decisions': repeat_candidates,
            'adjacent_identical_action_and_before_hash_candidates': identical_frame_repeats,
            'longest_identical_action_streak': longest_streak,
            'repeat_candidate_warning': 'Syntactic candidates, not confirmed mistakes or an LLM process score'}


def select_windows(total, size, sample_count, seed, anchors=()):
    if type(total) is not int or total < 1 or type(size) is not int or not 1 <= size <= 16:
        raise ValueError('Invalid trajectory/window size')
    windows = [(start, min(total, start + size - 1)) for start in range(1, total + 1, size)]
    if sample_count is None:
        selected = {index: 'full_coverage' for index in range(len(windows))}
    else:
        if type(sample_count) is not int or not 1 <= sample_count <= len(windows):
            raise ValueError('Invalid sample count')
        selected = {index: 'uniform_random_window' for index in random.Random(seed).sample(range(len(windows)), sample_count)}
    for anchor in anchors:
        if type(anchor) is not int or not 1 <= anchor <= total:
            raise ValueError('Anchor outside trajectory')
        selected.setdefault((anchor - 1) // size, 'targeted_diagnostic_not_representative')
    return [(windows[index][0], windows[index][1], selected[index]) for index in sorted(selected)]


def retrieve_context(records, start, end, context, count):
    if not count:
        return []
    stop_words = {'click', 'drag', 'test', 'this', 'that', 'with', 'from', 'into',
                  'using', 'item', 'screen', 'image', 'try', 'check', 'then', 'again'}

    def words(entry):
        note = (entry.get('action') or {}).get('note') or ''
        return set(re.findall(r'[a-z]{4,}', note[:500].lower())) - stop_words

    local_start = max(1, start - context)
    query_words = set()
    query_hashes = set()
    for _, entry in records[local_start - 1:end]:
        query_words.update(words(entry))
        query_hashes.update(entry.get(role + '_sha256') for role in ('before', 'after'))
    ranked = []
    for decision, (_, entry) in enumerate(records[:local_start - 1], 1):
        candidate_words = words(entry)
        overlap = len(query_words & candidate_words) / max(1, len(query_words | candidate_words))
        frame_match = any(entry.get(role + '_sha256') in query_hashes for role in ('before', 'after'))
        if overlap or frame_match:
            ranked.append((overlap + int(frame_match), decision, entry.get('after_sha256')))
    selected, seen_frames = [], set()
    for _, decision, frame_hash in sorted(ranked, reverse=True):
        if frame_hash in seen_frames:
            continue
        selected.append(decision)
        seen_frames.add(frame_hash)
        if len(selected) == count:
            break
    return sorted(selected)


def prepare(manifest_path, workspace, repository, output, spec, size=8, context=2, samples=3, seed=20261014,
            retrieval_context=0):
    manifest = read_json(manifest_path)
    workspace, repository, output = Path(workspace).resolve(), Path(repository).resolve(), Path(output).resolve()
    if (type(context) is not int or not 0 <= context <= 8
            or type(retrieval_context) is not int or not 0 <= retrieval_context <= 8
            or 2 * (size + context + retrieval_context) > 32):
        raise ValueError('Context/image allowance is out of range')
    if output.exists():
        raise FileExistsError('Use a new versioned judge bundle; source traces are never overwritten')
    identities = [item.get('id') for item in manifest.get('runs', [])]
    if not identities or len(set(identities)) != len(identities):
        raise ValueError('Manifest needs unique run identities')
    for item in manifest['runs']:
        source = safe_file(workspace, item['run'] + '/config.json').parent
        if output.is_relative_to(source) or source.is_relative_to(output):
            raise ValueError('Judge output must be separate from source traces')
    output.mkdir(parents=True, mode=0o700)
    for directory in ('assets', 'packets', 'reviews'):
        (output / directory).mkdir(mode=0o700)
    write_json(output / 'judge-spec.json', spec)
    spec_hash = digest(canonical(spec))
    bundle = {'schema_version': 1, 'kind': 'retrospective_judge_bundle', 'spec_sha256': spec_hash,
              'source_manifest_sha256': digest(Path(manifest_path).read_bytes()),
              'window_size': size, 'context_decisions': context, 'sample_windows': samples,
              'retrieved_context_decisions_limit': retrieval_context,
              'seed': seed, 'cases': [], 'packets': [], 'player_api_calls': 0,
              'status': 'prepared_without_external_judge_calls'}
    seen_source_folders = set()
    for item in manifest['runs']:
        if item.get('evaluation_validity') != 'valid_model_trial':
            raise ValueError('Operationally unresolved/invalid traces cannot enter this result bundle')
        folder = safe_file(workspace, item['run'] + '/config.json').parent
        artifact_root = (workspace / item['artifact_root']).resolve() if item.get('artifact_root') else None
        initial, records = load_trajectory(folder, artifact_root)
        expected = item['expected_decisions']
        if type(expected) is not int or expected < 1:
            raise ValueError('Expected decisions must be a positive integer')
        if len(records) != expected:
            raise ValueError('Cumulative decision count differs from manifest')
        if any(entry.get('decision_recorded') is not True for _, entry in records):
            raise ValueError('Returned-decision provenance is required; executed-input-only logs are not equivalent')
        summary = read_json(folder / 'summary.json')
        if summary.get('status') not in {'action_budget', 'completion_claim_unverified'}:
            raise ValueError('Final source is not a finalized valid-game outcome')
        returned = summary.get('decisions_received')
        prior = summary.get('prior_decisions', 0)
        if type(returned) is not int or type(prior) is not int or min(returned, prior) < 0 or returned + prior != expected:
            raise ValueError('Terminal cumulative counters disagree with trajectory')
        source_folders = list(dict.fromkeys(source for source, _ in records))
        if seen_source_folders.intersection(source_folders):
            raise ValueError('Overlapping source ancestry cannot be counted as independent cases')
        seen_source_folders.update(source_folders)
        fixed_keys = ('mode', 'url', 'model', 'provider_only', 'effort', 'efficient', 'condition', 'invalid_action_policy',
                      'explicit_action_schema', 'token_limit_feedback', 'width', 'height', 'crop', 'settle_ms',
                      'history', 'max_output_tokens', 'provider', 'base_url')
        configs = [read_json(source / 'config.json') for source in source_folders]
        if configs[0].get('mode') != 'model' or not configs[0].get('model'):
            raise ValueError('This result bundle requires actual model-player trajectories, not guided references')
        if any({key: config.get(key) for key in fixed_keys} != {key: configs[0].get(key) for key in fixed_keys}
               for config in configs[1:]):
            raise ValueError('Player/environment conditions changed across accepted ancestry')
        sources = []
        for source in source_folders:
            sources.append({'run_id': source.name, 'steps_sha256': digest((source / 'steps.jsonl').read_bytes()),
                            'config_sha256': digest((source / 'config.json').read_bytes())})
        case_id = 'case-' + digest(canonical(sources))[:16]
        for source, entry in records:
            if entry.get('execution_uncertain'):
                raise ValueError('Uncertain execution must be reconciled before judging')
            for role in ('before', 'after'):
                image_bytes(source, entry, role)
        rubric = read_json(safe_file(repository, item['draft_outcome_rubric']))
        validate_rubric(rubric)
        outcomes = None
        annotation_hash = None
        if item.get('outcome_annotations'):
            annotations_path = safe_file(repository, item['outcome_annotations'])
            annotations = read_json(annotations_path)
            outcomes = compute_metrics(rubric, annotations, initial, records, item['declared_budget'], folder)
            annotation_hash = digest(annotations_path.read_bytes())
            outcomes['adjudication'] = annotations.get('adjudication', 'pending')
            outcomes['review_provenance'] = annotations.get('review_provenance', {})
        stats = trajectory_stats(records)
        hidden_labels = [configs[0].get(key) for key in ('model', 'provider_only') if configs[0].get(key)]
        hidden_labels += [label.split('/')[0] for label in hidden_labels]
        player_costs = [read_json(source / 'summary.json').get('estimated_cost_usd') for source in source_folders]
        cost = sum(player_costs) if all(type(value) in (int, float) and math.isfinite(value) for value in player_costs) else None
        case = {'case_id': case_id, 'source_id': item['id'], 'game': item['game'],
                'sources': sources, 'conditions': {key: configs[0].get(key) for key in fixed_keys},
                'evaluation_scope': manifest.get('evaluation_scope', 'historical_retrospective_not_current_controlled_protocol'),
                'hashes_verified': 2 * len(records), 'stats': stats, 'recorded_player_cost_usd': cost,
                'outcome_rubric': {'id': rubric['id'], 'version': rubric['version'],
                                  'status': rubric.get('status', 'draft'), 'milestone_count': len(rubric['milestones'])},
                'outcomes': outcomes, 'outcome_annotations_sha256': annotation_hash,
                'draft_outcome_rubric_sha256': digest(canonical(rubric))}
        for start, end, selection in select_windows(expected, size, samples, seed, item.get('diagnostic_anchors', [])):
            packet_id = f'{case_id}-d{start:04d}-{end:04d}'
            retrieved = retrieve_context(records, start, end, context, retrieval_context)
            supplied = sorted(set(retrieved) | set(range(max(1, start - context), end + 1)))
            packet = {'schema_version': 1, 'case_id': case_id, 'packet_id': packet_id,
                      'game': item['game'], 'core_start': start, 'core_end': end,
                      'context_start': min(supplied), 'source_decisions': expected,
                      'budget_unit': 'decision_turns', 'spec_sha256': spec_hash,
                      'selection': selection, 'outcome_rubric': rubric,
                      'untrusted_trajectory_data': [], 'frames': []}
            if retrieval_context:
                packet['retrieved_context'] = {
                    'method': 'public_action_note_overlap_and_exact_frame_hash_v1',
                    'decisions': retrieved, 'exhaustive_history': False,
                    'scored': False, 'public_notes_are_not_verified_facts': True}
            for decision in supplied:
                source, entry = records[decision - 1]
                packet['untrusted_trajectory_data'].append({'decision': decision, 'action': action_view(entry, hidden_labels),
                    'executed': entry.get('executed', True), 'rejected': bool(entry.get('action_error'))})
                for role in ('before', 'after'):
                    data, image_hash = image_bytes(source, entry, role)
                    asset = 'assets/' + image_hash + '.png'
                    target = output / asset
                    if not target.exists():
                        descriptor = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                        with os.fdopen(descriptor, 'wb') as handle:
                            handle.write(data)
                    packet['frames'].append({'ref': f'd{decision:04d}_{role}', 'decision': decision,
                        'role': role, 'sha256': image_hash, 'asset': asset})
            packet_hash = digest(canonical(packet))
            write_json(output / 'packets' / (packet_id + '.json'), packet)
            bundle['packets'].append({'packet_id': packet_id, 'case_id': case_id, 'sha256': packet_hash,
                                      'core_start': start, 'core_end': end, 'selection': selection,
                                      'image_count': len(packet['frames'])})
        bundle['cases'].append(case)
    write_json(output / 'manifest.json', bundle)
    return bundle


def load_packet(bundle_path, packet_id):
    bundle_path = Path(bundle_path).resolve()
    manifest = read_json(bundle_path / 'manifest.json')
    item = next((item for item in manifest['packets'] if item['packet_id'] == packet_id), None)
    if item is None:
        raise ValueError('Packet not declared in bundle')
    packet = read_json(safe_file(bundle_path, 'packets/' + packet_id + '.json'))
    if digest(canonical(packet)) != item['sha256']:
        raise ValueError('Packet digest mismatch')
    spec = read_json(bundle_path / 'judge-spec.json')
    if digest(canonical(spec)) != manifest['spec_sha256'] or packet['spec_sha256'] != manifest['spec_sha256']:
        raise ValueError('Judge specification changed after preparation')
    for frame in packet['frames']:
        data = safe_file(bundle_path, frame['asset']).read_bytes()
        png = data.startswith(b'\x89PNG\r\n\x1a\n')
        webp = (data[:4] == b'RIFF' and data[8:12] == b'WEBP'
                and frame.get('encoding') == 'webp_lossless_rgba_verified_v1'
                and re.fullmatch('[a-f0-9]{64}', frame.get('source_png_sha256', ''))
                and all(type(frame.get(key)) is int and frame[key] > 0 for key in ('width', 'height')))
        if digest(data) != frame['sha256'] or not (png or webp):
            raise ValueError('Packet image hash/type mismatch')
    return packet, item['sha256'], spec
