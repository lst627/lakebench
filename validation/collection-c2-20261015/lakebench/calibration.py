"""Compile calibration episode arguments without authorizing or launching calls."""
import argparse
import json
from pathlib import Path

from .core import EFFICIENCY_INSTRUCTION
from .protocol import TrialContract, integer, unique_object, validate_manifest


def calibration_args(path, model_id, game_id, output, *, smoke=False):
    proposal = json.loads(Path(path).read_text(), object_pairs_hook=unique_object)
    return proposal_args(proposal, model_id, game_id, output, smoke=smoke)


def proposal_args(proposal, model_id, game_id, output, *, smoke=False):
    if proposal['stage'] != 'cheap_model_calibration' or proposal['schema_version'] != 1:
        raise ValueError('Unsupported calibration proposal')
    settings = proposal['settings']
    expected_fields = {'condition', 'efficient', 'efficiency_instruction', 'decision_ceiling',
        'count_invalid_wait_and_terminal_responses', 'visible_cumulative_counters', 'history',
        'max_output_tokens', 'total_token_cutoff', 'viewport', 'crop', 'image_detail',
        'audio_observations', 'game_clock', 'start_state', 'settle_ms', 'play_minutes',
        'request_timeout_seconds', 'sdk_retries', 'provider_fallbacks', 'require_parameters',
        'invalid_action_policy', 'explicit_action_schema', 'token_limit_feedback'}
    if set(settings) != expected_fields:
        raise ValueError('Missing or unsupported calibration settings')
    required = {'condition':'notes', 'efficient':True, 'efficiency_instruction':EFFICIENCY_INSTRUCTION,
        'decision_ceiling':1000, 'count_invalid_wait_and_terminal_responses':True,
        'visible_cumulative_counters':['actions_used', 'actions_remaining'], 'image_detail':'high',
        'audio_observations':False, 'sdk_retries':0, 'provider_fallbacks':False,
        'require_parameters':True, 'invalid_action_policy':'feedback',
        'explicit_action_schema':True, 'token_limit_feedback':True}
    if any(settings[key] != value or type(settings[key]) is not type(value) for key, value in required.items()):
        raise ValueError('Unsupported calibration observation or decision contract')
    models = [model for model in proposal['models'] if model['id'] == model_id]
    games = [game for game in proposal['games'] if game['id'] == game_id]
    if len(models) != 1 or len(games) != 1 or model_id in proposal['excluded_from_this_batch']:
        raise ValueError('Undeclared calibration cell')
    model, game = models[0], games[0]
    for name in ('max_output_tokens', 'play_minutes', 'request_timeout_seconds'):
        integer(settings[name], name)
    for name in ('history', 'settle_ms'):
        integer(settings[name], name, 0)
    if settings['total_token_cutoff'] is not None:
        integer(settings['total_token_cutoff'], 'total_token_cutoff')
    viewport, crop = settings['viewport'], settings['crop']
    if len(viewport) != 2 or len(crop) != 4:
        raise ValueError('Invalid calibration viewport/crop')
    for dimension in viewport + crop[2:]:
        integer(dimension, 'dimension')
    for origin in crop[:2]:
        integer(origin, 'origin', 0)
    if crop[0] + crop[2] > viewport[0] or crop[1] + crop[3] > viewport[1]:
        raise ValueError('Calibration crop exceeds viewport')
    steps, cap = settings['decision_ceiling'], model['trial_cap_usd']
    if smoke:
        gate = proposal['smoke']
        if (model_id, game_id) != (gate['model'], gate['game']):
            raise ValueError('Undeclared calibration smoke cell')
        steps, cap = gate['decision_ceiling'], gate['cap_usd']
        integer(steps, 'smoke decisions')
        if steps > settings['decision_ceiling']:
            raise ValueError('Smoke exceeds trial ceiling')
    return argparse.Namespace(mode='model', model=model_id, url=game['url'],
        provider_only=model['provider_only'], effort=model['effort'], condition=settings['condition'],
        efficient=settings['efficient'], invalid_action_policy=settings['invalid_action_policy'],
        explicit_action_schema=settings['explicit_action_schema'], token_limit_feedback=settings['token_limit_feedback'],
        history=settings['history'], max_output_tokens=settings['max_output_tokens'],
        token_budget=settings['total_token_cutoff'], steps=steps, minutes=settings['play_minutes'],
        api_timeout=settings['request_timeout_seconds'], estimated_cost_budget=cap,
        width=viewport[0], height=viewport[1], crop=crop, settle_ms=settings['settle_ms'],
        setup_console=True, setup_target='first-scene', headless=True, skip_setup=False,
        env_file='.env', resume_run=None, resume_storage_from=None, output=str(output))


class CalibrationContract(TrialContract):
    @staticmethod
    def parse_manifest(raw):
        proposal = json.loads(raw, object_pairs_hook=unique_object)
        for model in proposal['models']:
            if set(model) != {'id', 'provider_only', 'effort', 'trial_cap_usd'}:
                raise ValueError('Missing or unsupported calibration model settings')
            for game in proposal['games']:
                proposal_args(proposal, model['id'], game['id'], 'unused')
        settings = proposal['settings']
        retry = proposal['recovery']
        returned = retry['returned_transient_continuations']
        if returned != {'max_consecutive':2, 'max_total':20, 'consume_decisions':True}:
            raise ValueError('Unsupported calibration returned-failure policy')
        matrix = proposal['matrix']
        if matrix['kind'] != 'all two models on all three games':
            raise ValueError('Unsupported calibration matrix')
        if len(proposal['models']) != 2 or len(proposal['games']) != 3:
            raise ValueError('Calibration matrix dimensions differ')
        player = {key:settings[key] for key in ('condition', 'efficient', 'efficiency_instruction',
            'decision_ceiling', 'history', 'max_output_tokens', 'invalid_action_policy',
            'explicit_action_schema', 'token_limit_feedback', 'viewport', 'crop', 'settle_ms',
            'audio_observations', 'image_detail')}
        player.update(visible_budget_fields=settings['visible_cumulative_counters'],
            budget_unit='returned_decisions_including_invalid_and_terminal',
            token_budget_per_trial=settings['total_token_cutoff'],
            proposed_start_state=settings['start_state'], setup_target='first-scene',
            wall_play_minutes_per_trial=settings['play_minutes'])
        spending, smoke = proposal['development_spending_only'], proposal['smoke']
        manifest = {
            'schema_version':1, 'player':player,
            'transport':{'api':'OpenRouter Responses', 'allow_fallbacks':settings['provider_fallbacks'],
                'require_parameters':settings['require_parameters'], 'sdk_retries':settings['sdk_retries'],
                'request_timeout_seconds':settings['request_timeout_seconds']},
            'models':[{'role':'calibration', 'id':model['id'], 'provider_only':model['provider_only'],
                'effort':model['effort'], 'proposed_trial_cap_usd':model['trial_cap_usd']}
                for model in proposal['models']],
            'games':proposal['games'],
            'run_matrix':{'kind':'all listed models crossed with all listed games',
                'primary_repetitions_per_cell':matrix['repetitions'], 'primary_cells':matrix['trials']},
            'smoke_gate':{'model':smoke['model'], 'game':smoke['game'],
                'max_decisions':smoke['decision_ceiling'], 'cap_usd':smoke['cap_usd']},
            'spending_proposal_not_approval':{'total_cap_usd':spending['total_cap_usd'],
                'primary_run_caps_usd':spending['six_trial_caps_total_usd'],
                'smoke_cap_usd':spending['smoke_cap_usd'], 'retry_reserve_usd':spending['recovery_allowance_usd']},
            'retry_policy_proposal':{
                'max_transport_retries_per_unreturned_decision':retry['transport_retries_per_unreturned_decision'],
                'max_extra_transport_attempts_per_trial':retry['extra_transport_attempts_per_trial'],
                'backoff_seconds':retry['backoff_seconds'], 'respect_retry_after':retry['respect_retry_after'],
                'returned_failed_response_consumes_decision':returned['consume_decisions'],
                'invalid_action_feedback_consumes_decision':settings['count_invalid_wait_and_terminal_responses'],
                'explicit_wait_consumes_decision':settings['count_invalid_wait_and_terminal_responses'],
                'typed_transient_categories':['server', 'timeout', 'provider_unavailable', 'provider_overloaded', 'rate_limit_exceeded'],
                'returned_failure_continuation':{
                    'eligible_error_codes':['server_error', 'rate_limit_exceeded'], 'required_status':'failed',
                    'max_consecutive_continuations':returned['max_consecutive'],
                    'max_total_continuations':returned['max_total'], 'backoff_seconds':retry['backoff_seconds'],
                    'respect_retry_after':retry['respect_retry_after'],
                    'separate_from_unreturned_transport_retry_allowance':True,
                    'new_decision_with_updated_counters':True, 'refusal_policy_unknown_or_unpriced':'stop'}}}
        validate_manifest(manifest)
        return manifest

    def metadata(self):
        return super().metadata() | {'stage':'cheap_model_calibration'}
