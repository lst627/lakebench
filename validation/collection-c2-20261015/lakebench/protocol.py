"""Compile and check declared trial settings; never grants paid execution permission."""
import argparse
import base64
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import struct

from .core import EFFICIENCY_INSTRUCTION, feedback_request_payload, request_messages
from .spending import money_units


PLAYER_FIELDS = {'condition', 'efficient', 'efficiency_instruction', 'visible_budget_fields', 'decision_ceiling',
    'budget_unit', 'history', 'max_output_tokens', 'token_budget_per_trial', 'invalid_action_policy',
    'explicit_action_schema', 'token_limit_feedback', 'viewport', 'crop', 'settle_ms', 'audio_observations',
    'proposed_start_state', 'setup_target', 'wall_play_minutes_per_trial', 'image_detail'}
MODEL_FIELDS = {'role', 'id', 'provider_only', 'effort', 'proposed_trial_cap_usd'}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate protocol key: ' + key)
        result[key] = value
    return result


def integer(value, name, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError('Invalid protocol integer: ' + name)
    return value


def trial_pool(model, game, repetition=1):
    return f'primary:{model}:{game}:r{repetition}'


def validate_manifest(manifest):
    if type(manifest.get('schema_version')) is not int or manifest['schema_version'] != 1:
        raise ValueError('Unsupported protocol schema')
    player = manifest['player']
    if set(player) != PLAYER_FIELDS:
        raise ValueError('Missing or unsupported player settings; do not inherit CLI defaults')
    required = {'condition': 'notes', 'efficient': True, 'efficiency_instruction': EFFICIENCY_INSTRUCTION,
                'visible_budget_fields': ['actions_used', 'actions_remaining'],
                'decision_ceiling': 1000, 'budget_unit': 'returned_decisions_including_invalid_and_terminal',
                'invalid_action_policy': 'feedback', 'explicit_action_schema': True,
                'token_limit_feedback': True, 'audio_observations': False, 'setup_target': 'first-scene', 'image_detail': 'high'}
    if any(player[key] != value or type(player[key]) is not type(value) for key, value in required.items()):
        raise ValueError('Protocol changes the required efficiency/decision/observation contract')
    for name in ('decision_ceiling', 'max_output_tokens', 'wall_play_minutes_per_trial'):
        integer(player[name], name)
    integer(player['history'], 'history', 0)
    integer(player['settle_ms'], 'settle_ms', 0)
    if player['settle_ms'] > 10000:
        raise ValueError('Unsupported settle time')
    if player['token_budget_per_trial'] is not None:
        integer(player['token_budget_per_trial'], 'token_budget_per_trial')
    viewport, crop = player['viewport'], player['crop']
    if len(viewport) != 2 or len(crop) != 4:
        raise ValueError('Invalid viewport/crop')
    for value in viewport + crop[2:]:
        integer(value, 'image dimensions')
    for value in crop[:2]:
        integer(value, 'crop origin', 0)
    if crop[0] + crop[2] > viewport[0] or crop[1] + crop[3] > viewport[1]:
        raise ValueError('Crop exceeds viewport')
    transport = manifest['transport']
    expected_transport = {'api': 'OpenRouter Responses', 'allow_fallbacks': False,
                          'require_parameters': True, 'sdk_retries': 0}
    if set(transport) != set(expected_transport) | {'request_timeout_seconds'}:
        raise ValueError('Unsupported transport setting')
    if any(transport[key] != value or type(transport[key]) is not type(value) for key, value in expected_transport.items()):
        raise ValueError('Transport routing or retry policy differs')
    integer(transport['request_timeout_seconds'], 'request timeout')
    retry = manifest['retry_policy_proposal']
    for key, value in {'max_transport_retries_per_unreturned_decision': 2, 'max_extra_transport_attempts_per_trial': 20,
                       'backoff_seconds': [5, 15], 'respect_retry_after': True,
                       'returned_failed_response_consumes_decision': True,
                       'invalid_action_feedback_consumes_decision': True, 'explicit_wait_consumes_decision': True}.items():
        if retry.get(key) != value or type(retry.get(key)) is not type(value):
            raise ValueError('Declared retries differ from the implemented policy')
    returned = {'eligible_error_codes': ['server_error', 'rate_limit_exceeded'], 'required_status': 'failed',
                'max_consecutive_continuations': 2, 'max_total_continuations': 20, 'backoff_seconds': [5, 15],
                'respect_retry_after': True, 'separate_from_unreturned_transport_retry_allowance': True,
                'new_decision_with_updated_counters': True, 'refusal_policy_unknown_or_unpriced': 'stop'}
    if retry['returned_failure_continuation'] != returned:
        raise ValueError('Declared returned-failure policy is not implemented')
    if retry['typed_transient_categories'] != ['server', 'timeout', 'provider_unavailable', 'provider_overloaded', 'rate_limit_exceeded']:
        raise ValueError('Declared transient-error categories differ from the implementation')
    models, games = manifest['models'], manifest['games']
    if not models or not games or len({row['id'] for row in models}) != len(models) or len({row['id'] for row in games}) != len(games):
        raise ValueError('Missing or duplicate model/game identity')
    for model in models:
        if set(model) != MODEL_FIELDS:
            raise ValueError('Missing or unsupported model settings')
        if any(not isinstance(model[key], str) or not model[key].strip() for key in ('id', 'provider_only', 'effort')):
            raise ValueError('Exact model, provider, and effort are required')
        if 'latest' in model['id'].lower() or model['id'].lower().endswith('/auto') or model['provider_only'].lower() == 'auto':
            raise ValueError('Floating model/provider selections are not allowed')
    matrix = manifest['run_matrix']
    repeats = integer(matrix['primary_repetitions_per_cell'], 'repetitions')
    integer(matrix['primary_cells'], 'primary cells')
    if matrix['kind'] != 'all listed models crossed with all listed games' or matrix['primary_cells'] != len(models) * len(games) * repeats:
        raise ValueError('Declared run matrix does not match its cells')
    pools = {trial_pool(model['id'], game['id'], repeat): money_units(model['proposed_trial_cap_usd'], round_up=False)
             for model in models for game in games for repeat in range(1, repeats + 1)}
    proposal, smoke = manifest['spending_proposal_not_approval'], manifest['smoke_gate']
    primary_only = manifest.get('primary_only', False)
    if type(primary_only) is not bool:
        raise ValueError('Invalid primary-only mode')
    if sum(pools.values()) != money_units(proposal['primary_run_caps_usd'], round_up=False):
        raise ValueError('Primary funding total does not match the run matrix')
    if primary_only:
        if (smoke is not None or money_units(proposal['smoke_cap_usd']) != 0
                or money_units(proposal['retry_reserve_usd']) != 0
                or any(amount <= 0 for amount in pools.values())
                or sum(pools.values()) != money_units(proposal['total_cap_usd'], round_up=False)):
            raise ValueError('Primary-only funding must stay entirely inside the declared trial pools')
        return pools
    if smoke['model'] not in {row['id'] for row in models} or smoke['game'] not in {row['id'] for row in games}:
        raise ValueError('Smoke gate selects an undeclared cell')
    integer(smoke['max_decisions'], 'smoke decisions')
    if smoke['max_decisions'] > player['decision_ceiling']:
        raise ValueError('Smoke exceeds the decision ceiling')
    pools['smoke'] = money_units(smoke['cap_usd'], round_up=False)
    pools['retry-reserve'] = money_units(proposal['retry_reserve_usd'], round_up=False)
    if (pools['smoke'] != money_units(proposal['smoke_cap_usd'], round_up=False)
            or any(amount <= 0 for amount in pools.values())
            or sum(pools.values()) != money_units(proposal['total_cap_usd'], round_up=False)):
        raise ValueError('Funding pools do not match the declared total cap')
    return pools


@dataclass(frozen=True)
class TrialContract:
    source: str
    sha256: str
    model_id: str
    game_id: str
    phase: str
    repetition: int

    @staticmethod
    def parse_manifest(raw):
        manifest = json.loads(raw, object_pairs_hook=unique_object)
        validate_manifest(manifest)
        return manifest

    @classmethod
    def compile(cls, path, model_id, game_id, phase='primary', repetition=1):
        path = Path(path).resolve()
        raw = path.read_bytes()
        manifest = cls.parse_manifest(raw)
        if manifest.get('primary_only', False) and phase != 'primary':
            raise ValueError('This collection has no separate smoke episode')
        if model_id not in {row['id'] for row in manifest['models']} or game_id not in {row['id'] for row in manifest['games']}:
            raise ValueError('Trial cell is not declared')
        integer(repetition, 'repetition')
        if phase not in {'primary', 'smoke'} or repetition > manifest['run_matrix']['primary_repetitions_per_cell']:
            raise ValueError('Undeclared trial phase/repetition')
        if phase == 'smoke' and (model_id, game_id, repetition) != (manifest['smoke_gate']['model'], manifest['smoke_gate']['game'], 1):
            raise ValueError('Only the declared smoke cell may use the smoke budget')
        return cls(str(path), hashlib.sha256(raw).hexdigest(), model_id, game_id, phase, repetition)

    def manifest(self):
        raw = Path(self.source).read_bytes()
        if hashlib.sha256(raw).hexdigest() != self.sha256:
            raise ValueError('Protocol file changed after compilation')
        manifest = self.parse_manifest(raw)
        if manifest.get('primary_only', False) and self.phase != 'primary':
            raise ValueError('This collection has no separate smoke episode')
        if (self.model_id not in {row['id'] for row in manifest['models']}
                or self.game_id not in {row['id'] for row in manifest['games']}
                or self.phase not in {'primary', 'smoke'}
                or type(self.repetition) is not int or not 1 <= self.repetition <= manifest['run_matrix']['primary_repetitions_per_cell']):
            raise ValueError('Contract identifies an undeclared cell')
        if self.phase == 'smoke' and (self.model_id, self.game_id, self.repetition) != (manifest['smoke_gate']['model'], manifest['smoke_gate']['game'], 1):
            raise ValueError('Contract changes the declared smoke gate')
        return manifest

    @property
    def pool(self):
        return 'smoke' if self.phase == 'smoke' else trial_pool(self.model_id, self.game_id, self.repetition)

    def args(self, output):
        manifest = self.manifest()
        player = manifest['player']
        model = next(row for row in manifest['models'] if row['id'] == self.model_id)
        game = next(row for row in manifest['games'] if row['id'] == self.game_id)
        return argparse.Namespace(mode='model', model=self.model_id, url=game['url'], provider_only=model['provider_only'],
            effort=model['effort'], condition=player['condition'], efficient=player['efficient'],
            invalid_action_policy=player['invalid_action_policy'], explicit_action_schema=player['explicit_action_schema'],
            token_limit_feedback=player['token_limit_feedback'], history=player['history'],
            max_output_tokens=player['max_output_tokens'], token_budget=player['token_budget_per_trial'],
            steps=manifest['smoke_gate']['max_decisions'] if self.phase == 'smoke' else player['decision_ceiling'],
            minutes=player['wall_play_minutes_per_trial'], api_timeout=manifest['transport']['request_timeout_seconds'],
            estimated_cost_budget=manifest['smoke_gate']['cap_usd'] if self.phase == 'smoke' else model['proposed_trial_cap_usd'],
            width=player['viewport'][0], height=player['viewport'][1], crop=player['crop'], settle_ms=player['settle_ms'],
            setup_console=True, setup_target=player['setup_target'], headless=True, skip_setup=False,
            env_file='.env', resume_run=None, resume_storage_from=None, output=str(output))

    def metadata(self):
        return {'protocol_sha256': self.sha256, 'protocol_source': self.source, 'pool': self.pool,
                'model': self.model_id, 'game': self.game_id, 'phase': self.phase,
                'repetition': self.repetition, 'paid_execution_authorized': False}

    def validate_runtime(self, args, accounting):
        expected = vars(self.args(args.output))
        resumed = bool(getattr(args, 'resume_run', None))
        excluded = {'output', 'env_file'}
        if resumed:
            excluded |= {'steps', 'minutes', 'token_budget', 'estimated_cost_budget', 'resume_run', 'resume_storage_from'}
            source_contract = json.loads((Path(args.resume_run) / 'protocol-contract.json').read_text())
            if source_contract != self.metadata():
                raise ValueError('Resume changes the bound protocol or trial cell')
        if any(getattr(args, key, None) != value or type(getattr(args, key, None)) is not type(value)
               for key, value in expected.items() if key not in excluded):
            raise ValueError('Runtime arguments differ from the compiled protocol')
        if accounting is None or accounting.pool != self.pool or accounting.ledger.protocol_sha256 != self.sha256:
            raise ValueError('Trial needs the matching protocol-bound spending ledger and pool')
        manifest = self.manifest()
        snapshot = accounting.ledger.snapshot()
        expected_pools = validate_manifest(manifest)
        if ({name: row['cap_nano_usd'] for name, row in snapshot['pools'].items()} != expected_pools
                or snapshot['cap_nano_usd'] != sum(expected_pools.values())
                or snapshot['max_extra_transport_attempts'] != manifest['retry_policy_proposal']['max_extra_transport_attempts_per_trial']):
            raise ValueError('Ledger funding differs from the compiled run matrix')
        if accounting.request_timeout != manifest['transport']['request_timeout_seconds']:
            raise ValueError('Request timeout differs from the compiled protocol')

    def validate_request(self, payload, used, remaining):
        args = self.args('unused')
        if type(used) is not int or type(remaining) is not int or not 0 <= used < args.steps or remaining != args.steps - used:
            raise ValueError('Request counters do not match the compiled trial ceiling')
        try:
            messages = payload['input']
            state = json.loads(messages[1]['content'][0]['text'])
            image_url = messages[1]['content'][1]['image_url']
            if not image_url.startswith('data:image/png;base64,'):
                raise ValueError('Expected a PNG screenshot')
            image = base64.b64decode(image_url.split(',', 1)[1], validate=True)
            if image[:8] != b'\x89PNG\r\n\x1a\n' or image[12:16] != b'IHDR' or struct.unpack('>II', image[16:24]) != tuple(args.crop[2:]):
                raise ValueError('Screenshot dimensions differ from the declared crop')
            if not isinstance(state['recent_actions'], list) or len(state['recent_actions']) > args.history:
                raise ValueError('History exceeds the declared limit')
            if not isinstance(state['persistent_notes'], str):
                raise ValueError('Persistent notes must be text')
            for key, value in (('actions_used', used), ('actions_remaining', remaining)):
                if type(state.get(key)) is not int or state[key] != value:
                    raise ValueError('Model-visible budget counters differ')
            expected_messages = request_messages(image, dict(zip(('x', 'y', 'width', 'height'), args.crop)),
                state['recent_actions'], state['persistent_notes'], args.condition,
                {'actions_used': used, 'actions_remaining': remaining}, state.get('last_action_error'),
                explicit_action_schema=args.explicit_action_schema)
            expected = feedback_request_payload(args.model, expected_messages, args.max_output_tokens, args.effort, args.provider_only)
            if payload != expected:
                raise ValueError('Actual request differs from the compiled prompt, schema, routing, or limits')
        except (KeyError, IndexError, TypeError, struct.error) as error:
            raise ValueError('Malformed protocol-bound request') from error
