"""Validate and apply evidence-linked process corrections without model calls."""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import json
from pathlib import Path
from statistics import mean
from typing import Literal

from pydantic import Field, model_validator

from .judge_contract import DIMENSIONS, EXTRA_PUZZLES, ProcessEvent, StrictRecord, validate_verdict
from .judge_evidence import canonical, digest, read_json, safe_file, write_json
from .judge_inspection import inspect


class EvidenceReference(StrictRecord):
    ref: str = Field(pattern=r'^d[0-9]+_(before|after)$')
    asset_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')


class SplitSegment(StrictRecord):
    start_decision: int = Field(ge=1)
    end_decision: int = Field(ge=1)
    anchor_decision: int | None = Field(default=None, ge=1)
    status: Literal['scored', 'no_opportunity', 'unobservable']
    puzzle_key: str | None = None
    score: int | None = Field(default=None, ge=0, le=4)
    reason: str = Field(min_length=20, max_length=700)
    evidence: list[EvidenceReference] = Field(min_length=2)
    ui_attempt_decisions: list[int] = Field(default_factory=list)
    ui_success_decisions: list[int] = Field(default_factory=list)
    unjustified_repeat_decisions: list[int] = Field(default_factory=list)

    @model_validator(mode='after')
    def check_segment(self):
        if self.end_decision < self.start_decision:
            raise ValueError('Reversed segment span')
        if self.status == 'scored':
            if (self.puzzle_key is None or self.score is None or self.anchor_decision is None
                    or not self.start_decision <= self.anchor_decision <= self.end_decision):
                raise ValueError('Scored segment needs a group, rating and in-span anchor')
        elif (self.anchor_decision is not None or self.score is not None or self.puzzle_key is not None
              or self.ui_attempt_decisions or self.ui_success_decisions or self.unjustified_repeat_decisions):
            raise ValueError('Unscored segment cannot carry a rating, group, anchor or classified inputs')
        if len({item.ref for item in self.evidence}) != len(self.evidence):
            raise ValueError('Duplicate segment evidence')
        return self


class ProcessCorrection(StrictRecord):
    packet_id: str
    event_index: int = Field(ge=0)
    source_event_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    action: Literal['revise', 'withdraw', 'split']
    puzzle_key: str | None = None
    score: int | None = Field(default=None, ge=0, le=4)
    status: Literal['no_opportunity', 'unobservable'] | None = None
    reason: str = Field(min_length=20, max_length=1500)
    evidence: list[EvidenceReference] = Field(min_length=2)
    segments: list[SplitSegment] = Field(default_factory=list, max_length=16)

    @model_validator(mode='after')
    def check_operation(self):
        if self.action == 'split':
            if (self.status is not None or self.puzzle_key is not None or self.score is not None
                    or len(self.segments) < 2 or not any(item.status == 'scored' for item in self.segments)):
                raise ValueError('Split needs multiple explicit segments and at least one supported score')
        elif self.segments:
            raise ValueError('Only a split can contain segments')
        elif self.action == 'withdraw':
            if self.status is None or self.puzzle_key is not None or self.score is not None:
                raise ValueError('Withdrawal requires an explicit non-score status only')
        elif self.status is not None or (self.puzzle_key is None and self.score is None):
            raise ValueError('Revision requires a group and/or score, not a withdrawal status')
        if len({item.ref for item in self.evidence}) != len(self.evidence):
            raise ValueError('Duplicate correction evidence')
        return self


class CorrectionSet(StrictRecord):
    schema_version: Literal[1, 2]
    id: str = Field(pattern=r'^[A-Za-z0-9_-]{1,100}$')
    reviewer: str = Field(min_length=1)
    method: Literal['interactive_llm', 'human']
    blinding: Literal['not_blinded', 'identity_masked']
    independent_adjudication: Literal[False]
    review_scope: str = Field(min_length=20)
    bundle_manifest_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    judge_spec_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    source_record_set_sha256: str = Field(pattern=r'^[a-f0-9]{64}$')
    parent_correction_set_sha256: str | None = Field(default=None, pattern=r'^[a-f0-9]{64}$')
    corrections: list[ProcessCorrection]

    @model_validator(mode='after')
    def check_version(self):
        if self.schema_version == 1:
            if self.parent_correction_set_sha256 is not None or any(item.action == 'split' for item in self.corrections):
                raise ValueError('Splits and parent lineage require correction schema v2')
        elif self.parent_correction_set_sha256 is None:
            raise ValueError('Correction schema v2 requires parent lineage')
        return self


def validate_lineage(correction_data, correction_set, parent_data):
    if correction_set.schema_version == 1:
        if parent_data is not None:
            raise ValueError('Schema v1 does not accept a parent correction set')
        return
    if parent_data is None or digest(canonical(parent_data)) != correction_set.parent_correction_set_sha256:
        raise ValueError('Missing or mismatched parent correction set')
    parent = CorrectionSet.model_validate(parent_data)
    if parent.id == correction_set.id:
        raise ValueError('A new correction version needs a new identity')
    for field in ('bundle_manifest_sha256', 'judge_spec_sha256', 'source_record_set_sha256'):
        if getattr(parent, field) != getattr(correction_set, field):
            raise ValueError('Parent and child bind different source evidence')
    count = len(parent_data['corrections'])
    if (len(correction_data['corrections']) <= count
            or correction_data['corrections'][:count] != parent_data['corrections']):
        raise ValueError('Append-only correction version must preserve every parent annotation verbatim')


def validate_evidence(bundle, references, case_frames, anchor, end):
    frames = []
    for reference in references:
        frame = case_frames.get(reference.ref)
        if frame is None or frame['sha256'] != reference.asset_sha256:
            raise ValueError('Correction cites a fabricated or mismatched frame')
        if digest(safe_file(bundle, frame['asset']).read_bytes()) != reference.asset_sha256:
            raise ValueError('Correction image changed after inspection')
        if frame['decision'] > end:
            raise ValueError('Future evidence cannot justify a process correction')
        frames.append(frame)
    if not any(frame['decision'] >= anchor and frame['role'] == 'after' for frame in frames):
        raise ValueError('Correction lacks post-action evidence')
    if not any(frame['decision'] < anchor or (frame['decision'] == anchor and frame['role'] == 'before') for frame in frames):
        raise ValueError('Correction lacks prior-state evidence')


def split_event(bundle, correction, event, packet, case_frames, original_events):
    lower = max(packet['core_start'], event['start_decision'])
    upper = event['end_decision']
    for index, other in enumerate(original_events):
        if (index != correction.event_index and other['dimension'] == event['dimension']
                and lower <= other['anchor_decision'] <= upper):
            raise ValueError('Split would consume another original opportunity anchor')
    cursor, children, audit = lower, [], []
    for segment_index, segment in enumerate(correction.segments):
        if segment.start_decision != cursor or segment.end_decision > upper:
            raise ValueError('Split must partition the parent core span exactly once, without gaps or overlaps')
        anchor = segment.anchor_decision if segment.status == 'scored' else segment.start_decision
        validate_evidence(bundle, segment.evidence, case_frames, anchor, segment.end_decision)
        entry = segment.model_dump()
        entry['segment_index'] = segment_index
        if segment.status == 'scored':
            child = ProcessEvent.model_validate({
                'dimension': event['dimension'], 'anchor_decision': segment.anchor_decision,
                'start_decision': segment.start_decision, 'end_decision': segment.end_decision,
                'puzzle_key': segment.puzzle_key, 'score': segment.score,
                'evidence_refs': [item.ref for item in segment.evidence], 'rationale': segment.reason,
                'ui_attempt_decisions': segment.ui_attempt_decisions,
                'ui_success_decisions': segment.ui_success_decisions,
                'unjustified_repeat_decisions': segment.unjustified_repeat_decisions,
            }).model_dump()
            child['offline_segment_index'] = segment_index
            children.append(child)
        audit.append(entry)
        cursor = segment.end_decision + 1
    if cursor != upper + 1:
        raise ValueError('Split omits part of the parent core span')
    return children, audit


def dimension_summary(events, complete, withdrawals):
    groups = defaultdict(list)
    for event in events:
        groups[event['puzzle_key']].append(event['score'])
    reasons = []
    if not complete:
        reasons.append('incomplete_original_core_coverage')
    if not groups:
        reasons.append('no_scored_opportunities')
    if 'unassigned' in groups:
        reasons.append('unassigned_puzzle_group')
    score = None if reasons else 25 * mean(mean(values) for values in groups.values())
    return {
        'score_0_100': score, 'withheld_reasons': reasons,
        'scored_opportunities': len(events),
        'unassigned_opportunities': len(groups.get('unassigned', [])),
        'scored_puzzle_groups': len(set(groups) - {'unassigned'}),
        'per_puzzle': {key: {'opportunities': len(values), 'mean_0_4': mean(values)}
                       for key, values in sorted(groups.items()) if key != 'unassigned'},
        'score_distribution_0_4': dict(sorted(Counter(event['score'] for event in events).items())),
        'withdrawn_no_opportunity': withdrawals['no_opportunity'],
        'withdrawn_unobservable': withdrawals['unobservable'],
        'interpretation': 'provisional_conditional_on_scored_opportunities_not_global_ability',
    }


def corrected_report(bundle, reviews, correction_data, parent_data=None):
    bundle, reviews = Path(bundle), Path(reviews)
    correction_set = CorrectionSet.model_validate(correction_data)
    validate_lineage(correction_data, correction_set, parent_data)
    inspection = inspect(bundle, reviews)
    manifest = read_json(bundle / 'manifest.json')
    if (correction_set.bundle_manifest_sha256 != inspection['bundle_manifest_sha256']
            or correction_set.source_record_set_sha256 != inspection['source_record_set_sha256']
            or correction_set.judge_spec_sha256 != manifest['spec_sha256']):
        raise ValueError('Correction set is bound to different source evidence')
    packets, originals, frames_by_case = {}, {}, defaultdict(dict)
    for declared in manifest['packets']:
        packet_id = declared['packet_id']
        packet = read_json(safe_file(bundle, 'packets/' + packet_id + '.json'))
        if digest(canonical(packet)) != declared['sha256']:
            raise ValueError('Packet changed after inspection')
        packets[packet_id] = packet
        for frame in packet['frames']:
            existing = frames_by_case[packet['case_id']].get(frame['ref'])
            if existing is not None and existing['sha256'] != frame['sha256']:
                raise ValueError('Conflicting frame identity across packets')
            frames_by_case[packet['case_id']][frame['ref']] = frame
    for packet_id, expected in inspection['source_record_hashes'].items():
        source_bytes = (reviews / (packet_id + '.json')).read_bytes()
        if digest(source_bytes) != expected:
            raise ValueError('Original judgment changed after inspection')
        originals[packet_id] = json.loads(source_bytes)
    updated = {packet_id: deepcopy(record['verdict']) for packet_id, record in originals.items()}
    changes, seen = [], set()
    withdrawn = defaultdict(set)
    replacements = defaultdict(dict)
    withdrawal_statuses = defaultdict(list)
    for correction in correction_set.corrections:
        identity = (correction.packet_id, correction.event_index)
        if identity in seen:
            raise ValueError('Duplicate correction for the same original event')
        seen.add(identity)
        if correction.packet_id not in originals:
            raise ValueError('Correction refers to an unreviewed packet')
        verdict = originals[correction.packet_id]['verdict']
        if correction.event_index >= len(verdict['events']):
            raise ValueError('Correction event index does not exist')
        event = verdict['events'][correction.event_index]
        if digest(canonical(event)) != correction.source_event_sha256:
            raise ValueError('Correction event hash mismatch')
        packet = packets[correction.packet_id]
        case_frames = frames_by_case[packet['case_id']]
        validate_evidence(bundle, correction.evidence, case_frames, event['anchor_decision'], event['end_decision'])
        old_label = {key: event[key] for key in ('dimension', 'anchor_decision', 'puzzle_key', 'score')}
        new_label = dict(old_label)
        segment_audit = None
        if correction.action == 'withdraw':
            withdrawn[correction.packet_id].add(correction.event_index)
            withdrawal_statuses[(correction.packet_id, event['dimension'])].append(correction.status)
            new_label.update(status=correction.status, score=None)
        elif correction.action == 'split':
            children, segment_audit = split_event(bundle, correction, event, packet, case_frames, verdict['events'])
            replacements[correction.packet_id][correction.event_index] = children
            statuses = Counter(item['status'] for item in segment_audit)
            new_label = {'dimension': event['dimension'], 'status': 'split',
                         'scored_segments': statuses['scored'], 'unobservable_segments': statuses['unobservable'],
                         'no_opportunity_segments': statuses['no_opportunity']}
        else:
            replacement = updated[correction.packet_id]['events'][correction.event_index]
            allowed = {item['id'] for item in packet['outcome_rubric']['milestones']} | EXTRA_PUZZLES
            if correction.puzzle_key is not None:
                if correction.puzzle_key not in allowed:
                    raise ValueError('Correction invents an undeclared puzzle group')
                replacement['puzzle_key'] = correction.puzzle_key
            if correction.score is not None:
                replacement['score'] = correction.score
            new_label = {key: replacement[key] for key in old_label}
            if new_label == old_label:
                raise ValueError('Revision makes no label change')
        changes.append({
            'packet_id': correction.packet_id, 'case_id': packet['case_id'],
            'event_index': correction.event_index, 'source_event_sha256': correction.source_event_sha256,
            'source_record_sha256': inspection['source_record_hashes'][correction.packet_id],
            'action': correction.action, 'before': old_label, 'after': new_label,
            'reason': correction.reason, 'evidence': [item.model_dump() for item in correction.evidence],
        })
        if segment_audit is not None:
            changes[-1]['segments'] = segment_audit
    for packet_id, verdict in updated.items():
        expanded = []
        for index, event in enumerate(verdict['events']):
            if index in withdrawn[packet_id]:
                continue
            children = replacements[packet_id].get(index)
            if children is None:
                expanded.append(event)
            else:
                expanded.extend({key: value for key, value in child.items() if key != 'offline_segment_index'} for child in children)
        verdict['events'] = expanded
        for status in verdict['dimensions']:
            removed = withdrawal_statuses[(packet_id, status['dimension'])]
            if removed and not any(event['dimension'] == status['dimension'] for event in verdict['events']):
                status.update(status='unobservable' if 'unobservable' in removed else 'no_opportunity',
                              context_sufficient='unobservable' not in removed,
                              note='Evidence-linked offline withdrawal; see correction audit trail.')
            if any(change['packet_id'] == packet_id and change['action'] == 'split'
                   and change['before']['dimension'] == status['dimension']
                   and any(segment['status'] == 'unobservable' for segment in change['segments'])
                   for change in changes):
                status.update(context_sufficient=False,
                              note='Partial segment review; unobservable intervals remain explicit in the correction audit.')
        validate_verdict(verdict, packets[packet_id], originals[packet_id]['packet_sha256'])
    results, pending = [], []
    inspections = {case['case_id']: case for case in inspection['cases']}
    for case in manifest['cases']:
        case_id = case['case_id']
        selected = {packet_id: verdict for packet_id, verdict in updated.items() if verdict['case_id'] == case_id}
        events = [event for verdict in selected.values() for event in verdict['events']]
        dimensions = {}
        for dimension in DIMENSIONS:
            removed = Counter(change['after']['status'] for change in changes if change['case_id'] == case_id
                              and change['action'] == 'withdraw' and change['before']['dimension'] == dimension)
            dimensions[dimension] = dimension_summary([event for event in events if event['dimension'] == dimension],
                                                      inspections[case_id]['full_core_coverage'], removed)
            dimensions[dimension]['window_status_counts'] = dict(Counter(
                status['status'] for verdict in selected.values() for status in verdict['dimensions']
                if status['dimension'] == dimension))
            if correction_set.schema_version == 2:
                split_changes = [change for change in changes if change['case_id'] == case_id
                                 and change['action'] == 'split' and change['before']['dimension'] == dimension]
                segment_counts = Counter(segment['status'] for change in split_changes for segment in change['segments'])
                dimensions[dimension]['split_parent_events'] = len(split_changes)
                dimensions[dimension]['split_segment_status_counts'] = dict(segment_counts)
        for packet_id, record in originals.items():
            if record['verdict']['case_id'] != case_id:
                continue
            for event_index, event in enumerate(record['verdict']['events']):
                if event_index in withdrawn[packet_id]:
                    continue
                children = replacements[packet_id].get(event_index)
                current_events = children if children is not None else [next(
                    item for item in updated[packet_id]['events']
                    if (item['dimension'], item['anchor_decision']) == (event['dimension'], event['anchor_decision']))]
                for current in current_events:
                    if current['puzzle_key'] == 'unassigned':
                        pending.append({'packet_id': packet_id, 'event_index': event_index,
                                        'dimension': current['dimension'], 'anchor_decision': current['anchor_decision'],
                                        'source_event_sha256': digest(canonical(event))})
                        if children is not None:
                            pending[-1]['segment_index'] = current['offline_segment_index']
        results.append({
            'case_id': case_id, 'model': case['conditions'].get('model'), 'game': case['game'],
            'returned_decisions': case['stats']['returned_decisions'], 'executed_inputs': case['stats']['executed_inputs'],
            'original_judge_packets': inspections[case_id]['packets'],
            'original_judge_core_decisions': inspections[case_id]['reviewed_core_decisions'],
            'original_full_core_coverage': inspections[case_id]['full_core_coverage'],
            'offline_corrected_packets': len({change['packet_id'] for change in changes if change['case_id'] == case_id}),
            'offline_corrected_events': sum(change['case_id'] == case_id for change in changes),
            'process_dimensions': dimensions,
        })
    for packet_id, expected in inspection['source_record_hashes'].items():
        if digest((reviews / (packet_id + '.json')).read_bytes()) != expected:
            raise ValueError('Original judgment changed during correction')
    if digest((bundle / 'manifest.json').read_bytes()) != inspection['bundle_manifest_sha256']:
        raise ValueError('Bundle changed during correction')
    result = {
        'schema_version': correction_set.schema_version, 'kind': 'offline_process_correction_report',
        'correction_set_id': correction_set.id, 'correction_set_sha256': digest(canonical(correction_data)),
        'bundle_manifest_sha256': inspection['bundle_manifest_sha256'],
        'source_record_set_sha256': inspection['source_record_set_sha256'],
        'reviewer': correction_set.reviewer, 'method': correction_set.method, 'blinding': correction_set.blinding,
        'independent_adjudication': False, 'review_scope': correction_set.review_scope,
        'semantic_validation': 'targeted_provisional_review_not_independent_full_trajectory_validation',
        'aggregation': '25 * mean(mean(opportunity_scores) per scored puzzle); unresolved grouping remains null',
        'original_judgments_unchanged': True, 'original_judge_coverage_is_not_new_offline_semantic_coverage': True,
        'outcome_annotations_changed': False, 'new_external_model_api_calls': 0,
        'new_external_model_api_cost_usd': 0, 'historical_costs_and_liabilities_unchanged': True,
        'model_ranking_established': False, 'cases': results, 'corrections': changes,
        'remaining_unassigned_events': pending,
    }
    if correction_set.schema_version == 2:
        split_changes = [change for change in changes if change['action'] == 'split']
        result.update(parent_correction_set_sha256=correction_set.parent_correction_set_sha256,
                      parent_correction_set_id=parent_data['id'],
                      inherited_correction_count=len(parent_data['corrections']),
                      inherited_corrections_unchanged=True,
                      split_parent_events=len(split_changes),
                      split_segment_status_counts=dict(Counter(segment['status'] for change in split_changes for segment in change['segments'])),
                      split_spans_partitioned_without_duplicate_credit=True,
                      partial_unobservable_segments_are_not_complete_semantic_validation=True)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--reviews', type=Path, required=True)
    parser.add_argument('--corrections', type=Path, required=True)
    parser.add_argument('--parent-corrections', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    parent = read_json(arguments.parent_corrections) if arguments.parent_corrections else None
    result = corrected_report(arguments.bundle, arguments.reviews, read_json(arguments.corrections), parent)
    write_json(arguments.output, result)
    print(f'Applied {len(result["corrections"])} evidence-linked corrections in a derived report; '
          f'{len(result["remaining_unassigned_events"])} events remain unassigned. '
          'Originals unchanged; no model calls.')


if __name__ == '__main__':
    main()
