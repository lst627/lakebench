"""Matched local-objective probes; never resumes the sealed player campaigns."""
import base64
from dataclasses import dataclass
import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import struct
from types import SimpleNamespace


BATCH = 'lakebench-diagnostic32-v1'
MODELS = {'deepseek': ('deepseek/deepseek-v4.1-flash', 'deepinfra/fp8'),
          'qwen': ('qwen/qwen3.8-27b', 'deepinfra/bf16')}
CONDITIONS = ('baseline', 'reminder', 'execution', 'subgoal')
GAMES = ('lake', 'office')
CROP = {'x': 240, 'y': 229, 'width': 800, 'height': 480}
DIAGNOSTIC_INSTRUCTION = (
    'This is a controlled local-objective diagnostic, not a full-game episode. '
    'Complete only the supplied local_objective, using as few actions as possible. '
    'Use done only when that local objective is visibly achieved; it will be checked. '
    'The common prefix observations show the setup before your first decision, in chronological order. '
    'They are supplied only on your first decision; preserve relevant facts in memory. '
    'Controlled assistance, when present, is allowed; external hints and tools are not. '
    'The local objective replaces the full-game completion requirement, but all other action rules remain.'
)


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def write_json(path, value):
    path = Path(path)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')
    temporary.replace(path)


def assignments():
    return [{'id': f'{game}-{model}-{condition}-r{repetition}', 'game': game, 'model': model,
             'condition': condition, 'repetition': repetition}
            for game, model, condition, repetition in itertools.product(GAMES, MODELS, CONDITIONS, (1, 2))]


def checked_manifest(manifest):
    if (manifest.get('id') != BATCH or manifest.get('assignments') != assignments()
            or manifest.get('decision_limit') != 100 or manifest.get('settle_ms') != 750
            or manifest.get('max_output_tokens') != 16384 or manifest.get('history') != 12
            or manifest.get('effort') != 'low' or manifest.get('request_timeout') != 600
            or manifest.get('pool_usd') != '1.25' or manifest.get('total_usd') != '40'
            or manifest.get('max_extra_attempts') != 20 or manifest.get('models') != {
                key: {'id': model, 'provider': provider} for key, (model, provider) in MODELS.items()}):
        raise ValueError('Changed diagnostic scope, settings or implementation spending guard')
    if set(manifest.get('checkpoints', {})) != set(GAMES):
        raise ValueError('Exactly two accepted checkpoints are required')
    if (len(manifest.get('execution_order', [])) != 32
            or set(manifest['execution_order']) != {row['id'] for row in assignments()}
            or not manifest.get('implementation_hashes')):
        raise ValueError('A unique complete execution order and implementation hashes are required')
    for game, checkpoint in manifest['checkpoints'].items():
        if (checkpoint.get('accepted') is not True or checkpoint.get('independent_adjudication') is not False
                or checkpoint.get('fresh_reference_repetitions') != 2
                or not checkpoint.get('checkpoint_regions') or not checkpoint.get('success_regions')
                or not checkpoint.get('checkpoint_hashes') or not checkpoint.get('first_scene_regions')
                or not checkpoint.get('success_hashes') or not checkpoint.get('prefix_observations')
                or not checkpoint.get('objective') or not checkpoint.get('reminder')
                or not checkpoint.get('subgoal') or not checkpoint.get('reference_evidence_sha256')):
            raise ValueError('Checkpoint acceptance is incomplete: ' + game)
        if any(value in checkpoint['success_hashes'] for value in checkpoint['negative_success_hashes']):
            raise ValueError('Outcome detector matches a negative reference frame')
        validation = checkpoint.get('detector_validation', {})
        threshold = checkpoint.get('success_threshold', 0)
        if (not checkpoint.get('detector_path') or not checkpoint.get('detector_sha256')
                or threshold not in (.15, .25)
                or validation.get('maximum_cross_positive_distance', 1) > threshold
                or validation.get('minimum_negative_success_distance', 0) <= threshold
                or validation.get('minimum_wrong_checkpoint_distance', 0) <= checkpoint.get('checkpoint_threshold', 1)):
            raise ValueError('The screenshot detector lacks reviewed positive/negative separation')
    return manifest


def image_item(data):
    return {'type': 'input_image', 'image_url': 'data:image/png;base64,' + base64.b64encode(data).decode(),
            'detail': 'high'}


def messages_for(manifest, assignment, png, history, memory, used, last_error=None, evidence_root=None):
    from lakebench.core import request_messages
    checkpoint = manifest['checkpoints'][assignment['game']]
    messages = request_messages(png, CROP, history[-12:], memory, 'notes',
                                {'actions_used': used, 'actions_remaining': manifest['decision_limit'] - used},
                                last_error, explicit_action_schema=True)
    messages[0]['content'] += '\n' + DIAGNOSTIC_INSTRUCTION
    state = json.loads(messages[1]['content'][0]['text'])
    state['local_objective'] = checkpoint['objective']
    if assignment['condition'] in ('reminder', 'subgoal'):
        state['controlled_assistance'] = checkpoint[assignment['condition']]
    elif assignment['condition'] == 'execution':
        state['controlled_assistance'] = ('For clicks only, coordinates within 12 pixels of a declared UI '
            'landmark are snapped to its center. This does not choose a correct target, use game state, '
            'correct puzzle answers, or guarantee execution. Actual executed coordinates are logged.')
    messages[1]['content'][0]['text'] = json.dumps(state)
    if used == 0:
        prefix = [{'type': 'input_text', 'text': 'Common setup observations, chronological order:'}]
        for observation in checkpoint['prefix_observations']:
            path = Path(evidence_root) / observation['path']
            if digest(path) != observation['sha256']:
                raise ValueError('Prefix observation changed')
            prefix.append(image_item(path.read_bytes()))
        prefix.append({'type': 'input_text', 'text': 'Current checkpoint screenshot:'})
        messages[1]['content'][1:1] = prefix
    return messages


def assisted_action(action, condition, landmarks, radius=12):
    if action is None or condition != 'execution' or action.kind != 'click':
        return action, None
    if not 0 <= action.x < 800 or not 0 <= action.y < 480:
        return action, None
    candidates = [(math.hypot(action.x - horizontal, action.y - vertical), horizontal, vertical)
                  for horizontal, vertical in landmarks]
    if not candidates:
        return action, None
    distance, horizontal, vertical = min(candidates)
    if distance == 0 or distance > radius:
        return action, None
    revised = action.model_copy(update={'x': horizontal, 'y': vertical})
    return revised, {'method': 'fixed_landmark_snap', 'radius': radius, 'distance': distance,
                     'proposed': action.model_dump(), 'executed': revised.model_dump()}


@dataclass
class DiagnosticContract:
    protocol: Path
    approval: Path
    identity: str
    source_root: Path
    evidence_root: Path

    def __post_init__(self):
        self.sha256 = digest(self.protocol)
        self.approval_sha256 = digest(self.approval)
        self.manifest = checked_manifest(json.loads(self.protocol.read_text()))
        matches = [row for row in self.manifest['assignments'] if row['id'] == self.identity]
        if len(matches) != 1:
            raise ValueError('Unknown diagnostic assignment')
        self.assignment = matches[0]
        self.pool = self.identity
        self.check_approval()
        for checkpoint in self.manifest['checkpoints'].values():
            if digest(checkpoint['detector_path']) != checkpoint['detector_sha256']:
                raise ValueError('The checkpoint detector changed after freezing')
        for relative, expected in self.manifest['implementation_hashes'].items():
            path = (self.source_root / relative).resolve()
            if not path.is_relative_to(self.source_root.resolve()) or digest(path) != expected:
                raise ValueError('Frozen implementation changed: ' + relative)

    def check_approval(self):
        if digest(self.protocol) != self.sha256 or digest(self.approval) != self.approval_sha256:
            raise PermissionError('Protocol or authorization changed')
        approval = json.loads(self.approval.read_text())
        if (approval.get('approved') is not True or approval.get('id') != BATCH
                or approval.get('protocol_sha256') != self.sha256 or approval.get('episodes') != 32
                or approval.get('owner_authorization') != 'start with the 32-probe pilot on the server.'
                or approval.get('total_usd') != '40' or approval.get('execution_environment') != 'cluster_slurm'):
            raise PermissionError('Missing or out-of-scope diagnostic authorization')
        return approval

    def args(self, output):
        model, provider = MODELS[self.assignment['model']]
        return SimpleNamespace(model=model, provider_only=provider, max_output_tokens=16384, effort='low',
                               api_timeout=600, output=str(output))

    def validate_dispatch(self, accounting):
        approval = self.check_approval()
        if (not os.environ.get('LAKEBENCH_SLURM_JOB_ID', '').isdigit()
                or accounting.pool != self.pool or accounting.ledger.protocol_sha256 != self.sha256
                or accounting.ledger.path != Path(approval['ledger_path']).resolve()):
            raise PermissionError('Diagnostic dispatch must use its matching Cluster ledger and assignment')
        snapshot = accounting.ledger.snapshot()
        if (snapshot['cap_nano_usd'] != 40_000_000_000
                or snapshot['max_extra_transport_attempts'] != 20
                or {name: row['cap_nano_usd'] for name, row in snapshot['pools'].items()}
                != {row['id']: 1_250_000_000 for row in assignments()}):
            raise PermissionError('The separate diagnostic spending pools changed')

    def validate_request(self, payload, used, remaining):
        from lakebench.core import feedback_request_payload
        if type(used) is not int or not 0 <= used < 100 or remaining != 100 - used:
            raise PermissionError('Incorrect returned-decision counters')
        messages = payload['input']
        state = json.loads(messages[1]['content'][0]['text'])
        current = messages[1]['content'][-1]
        if current.get('type') != 'input_image':
            raise PermissionError('Missing current screenshot')
        png = base64.b64decode(current['image_url'].removeprefix('data:image/png;base64,'), validate=True)
        if png[:8] != b'\x89PNG\r\n\x1a\n' or len(png) < 24 or struct.unpack('>II', png[16:24]) != (800, 480):
            raise PermissionError('The model must observe the unchanged 800 by 480 game crop')
        expected = messages_for(self.manifest, self.assignment, png, state['recent_actions'],
                                state['persistent_notes'], used, state.get('last_action_error'), self.evidence_root)
        args = self.args('unused')
        if payload != feedback_request_payload(args.model, expected, 16384, 'low', args.provider_only):
            raise PermissionError('Actual request differs from the matched diagnostic protocol')
