"""Inspect saved judgments and evidence without inference or score changes."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .judge_contract import DIMENSIONS, validate_verdict
from .judge_evidence import canonical, digest, load_packet, write_json


def inspect(bundle, reviews):
    bundle = Path(bundle)
    reviews = Path(reviews)
    manifest_bytes = (bundle / 'manifest.json').read_bytes()
    manifest = json.loads(manifest_bytes)
    declared = {entry['packet_id']: entry for entry in manifest['packets']}
    if len(declared) != len(manifest['packets']):
        raise ValueError('Duplicate packet identity in manifest')
    cases = {entry['case_id']: entry for entry in manifest['cases']}
    coverage = defaultdict(set)
    counts = defaultdict(Counter)
    groups = defaultdict(Counter)
    dimensions = defaultdict(lambda: defaultdict(Counter))
    core_images = set()
    assets = set()
    sources = {}
    pending = []
    packets_with_pending = defaultdict(set)
    opportunity_keys = set()
    for path in sorted(reviews.glob('*.json')):
        source_bytes = path.read_bytes()
        record = json.loads(source_bytes)
        verdict = record['verdict']
        packet_id = verdict['packet_id']
        if packet_id not in declared or path.name != packet_id + '.json' or packet_id in sources:
            raise ValueError('Unexpected or duplicate review identity')
        packet, packet_hash, _ = load_packet(bundle, packet_id)
        if record.get('packet_sha256') != packet_hash:
            raise ValueError('Review evidence digest mismatch')
        validate_verdict(verdict, packet, packet_hash)
        case_id = packet['case_id']
        if case_id not in cases or declared[packet_id]['case_id'] != case_id:
            raise ValueError('Packet case differs from manifest')
        core = set(range(packet['core_start'], packet['core_end'] + 1))
        if coverage[case_id] & core:
            raise ValueError('Overlapping core decisions would duplicate credit')
        if min(core) < 1 or max(core) > cases[case_id]['stats']['returned_decisions']:
            raise ValueError('Core coverage exceeds recorded trajectory')
        coverage[case_id].update(core)
        frames = {frame['ref']: frame for frame in packet['frames']}
        for frame in frames.values():
            assets.add(frame['sha256'])
            if frame['decision'] in core:
                core_images.add((case_id, frame['decision'], frame['role']))
        for decision in core:
            if not {f'd{decision:04d}_before', f'd{decision:04d}_after'}.issubset(frames):
                raise ValueError('Core decision lacks before/after evidence')
        sources[packet_id] = digest(source_bytes)
        counts[case_id]['packets'] += 1
        for event_index, event in enumerate(verdict['events']):
            identity = (case_id, event['dimension'], event['anchor_decision'])
            if identity in opportunity_keys:
                raise ValueError('Duplicate opportunity anchor across packets')
            opportunity_keys.add(identity)
            counts[case_id]['events'] += 1
            groups[case_id][event['puzzle_key']] += 1
            dimensions[case_id][event['dimension']]['labeled_opportunities'] += 1
            if event['puzzle_key'] != 'unassigned':
                continue
            counts[case_id]['unassigned_events'] += 1
            dimensions[case_id][event['dimension']]['unassigned_opportunities'] += 1
            packets_with_pending[case_id].add(packet_id)
            pending.append({
                'packet_id': packet_id, 'case_id': case_id, 'event_index': event_index,
                'dimension': event['dimension'], 'anchor_decision': event['anchor_decision'],
                'start_decision': event['start_decision'], 'end_decision': event['end_decision'],
                'source_record_sha256': sources[packet_id], 'source_event_sha256': digest(canonical(event)),
                'reason': 'unassigned_puzzle_group_requires_evidence_review',
                'evidence': [{'ref': reference, 'asset_sha256': frames[reference]['sha256'],
                              'source_png_sha256': frames[reference].get('source_png_sha256')}
                             for reference in event['evidence_refs']],
            })
    results = []
    for case_id, case in cases.items():
        total = case['stats']['returned_decisions']
        results.append({
            'case_id': case_id, 'source_id': case['source_id'], 'model': case['conditions'].get('model'),
            'recorded_decisions': total, 'recorded_inputs': case['stats']['executed_inputs'],
            'reviewed_core_decisions': len(coverage[case_id]),
            'full_core_coverage': coverage[case_id] == set(range(1, total + 1)),
            'packets': counts[case_id]['packets'], 'labeled_opportunities': counts[case_id]['events'],
            'unassigned_opportunities': counts[case_id]['unassigned_events'],
            'packets_with_unassigned_groups': len(packets_with_pending[case_id]),
            'group_counts': dict(groups[case_id]),
            'dimensions': {dimension: {
                'labeled_opportunities': dimensions[case_id][dimension]['labeled_opportunities'],
                'unassigned_opportunities': dimensions[case_id][dimension]['unassigned_opportunities'],
            } for dimension in DIMENSIONS},
        })
    if (bundle / 'manifest.json').read_bytes() != manifest_bytes:
        raise ValueError('Manifest changed during inspection')
    return {
        'schema_version': 1, 'kind': 'saved_judgment_inspection_not_evaluation',
        'bundle_manifest_sha256': digest(manifest_bytes),
        'source_record_hashes': sources, 'source_record_set_sha256': digest(canonical(sources)),
        'source_packets_checked': len(sources), 'declared_packets': len(declared),
        'all_declared_packets_present': set(sources) == set(declared),
        'verified_core_before_after_references': len(core_images),
        'distinct_verified_assets': len(assets), 'cases': results, 'pending_group_review': pending,
        'semantic_labels_changed': False, 'scores_recomputed': False,
        'external_model_api_calls': 0, 'inspection_is_independent_adjudication': False,
        'automatic_worklist_is_not_a_semantic_verdict': True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--reviews', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    result = inspect(arguments.bundle, arguments.reviews)
    write_json(arguments.output, result)
    print(f'Checked {result["source_packets_checked"]}/{result["declared_packets"]} saved packets; '
          f'{len(result["pending_group_review"])} events require group review. '
          'No API calls, label changes or scores.')


if __name__ == '__main__':
    main()
