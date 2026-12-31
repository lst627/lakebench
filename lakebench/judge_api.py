import base64
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import struct
import sys
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from pydantic import VERSION as PYDANTIC_VERSION

from .config import load_api_key
from .judge_contract import response_schema, validate_verdict
from .judge_evidence import canonical, digest, load_packet, read_json, safe_file, write_json
from .spending import SpendLedger, money_units


ENDPOINT = 'https://openrouter.ai/api/v1/chat/completions'
VERDICT_CONSTRAINTS = '''Structural requirements, not extra scoring dimensions:
Every event's start_decision/end_decision must enclose every cited frame and classified input.
Its anchor_decision must be in this packet's core. Earlier context is never a new scored input.
The end_decision and every frame cited by a scored event must be at or before packet.core_end.
Frames after packet.core_end are context for orientation only; score them in their own core packet.
Only interface_control events may have nonempty ui_attempt_decisions or ui_success_decisions.
Only error_recovery events may have nonempty unjustified_repeat_decisions; leave other diagnostic arrays empty.
Each individually classified input must cite its before AND after frame. UI successes must be a subset of attempts.
Classification IDs must be executed core inputs. Every scored dimension must have an event, and unobservable or
no_opportunity dimensions must not have scored events. If evidence is insufficient, mark unobservable rather than
inventing observations or assigning a score to satisfy the format. Return the complete JSON verdict.'''


def implementation_digest():
    directory = Path(__file__).resolve().parent
    files = {name: digest((directory / name).read_bytes())
             for name in ('judge.py', 'judge_contract.py', 'judge_evidence.py', 'judge_api.py', 'judge_policy.py', 'spending.py', 'config.py')}
    return digest(canonical({'files': files, 'python': list(sys.version_info[:3]), 'pydantic': PYDANTIC_VERSION}))


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        raise PermissionError('Judge credentials must not follow an HTTP redirect')


def validate_approval(approval, bundle):
    if approval.get('approved') is not True or approval.get('scope') != 'retrospective_judge_only':
        raise PermissionError('External judge calls require separate explicit owner approval and a judge-only cap')
    if not isinstance(approval.get('owner_authorization'), str) or not approval['owner_authorization'].strip():
        raise PermissionError('Record the actual owner authorization; do not self-authorize')
    bundle = Path(bundle).resolve()
    if not isinstance(approval.get('bundle_path'), str) or Path(approval['bundle_path']).resolve() != bundle:
        raise PermissionError('Approval is bound to one absolute evidence bundle and ledger')
    if approval.get('bundle_manifest_sha256') != digest((bundle / 'manifest.json').read_bytes()):
        raise PermissionError('Approval does not match the immutable bundle manifest')
    if approval.get('implementation_sha256') != implementation_digest():
        raise PermissionError('Judge implementation changed or was not approved')
    cap, reservation = money_units(approval.get('cap_usd')), money_units(approval.get('max_request_usd'))
    if not 0 < reservation <= cap:
        raise ValueError('Positive conservative per-request reservation must fit the judge cap')
    for key in ('judge_model', 'provider_only', 'reviewer_id', 'pricing_and_capability_review'):
        if not isinstance(approval.get(key), str) or not approval[key].strip():
            raise ValueError(f'Approval needs {key}')
    if approval.get('schema_profile', 'full') not in {'full', 'gemini_subset_v1'}:
        raise ValueError('Unknown provider schema profile')
    if ('max_request_bytes' in approval and (type(approval['max_request_bytes']) is not int
            or not 1 <= approval['max_request_bytes'] <= 20_000_000)):
        raise ValueError('Invalid request byte allowance')
    repairs = approval.get('max_verdict_repairs', 0)
    if type(repairs) is not int or not 0 <= repairs <= 2:
        raise ValueError('At most two bounded verdict corrections are supported')
    if 'explicit_validator_contract' in approval and type(approval['explicit_validator_contract']) is not bool:
        raise ValueError('Explicit validator contract must be boolean')
    for key, minimum, maximum in (('max_calls', 1, 10000), ('max_output_tokens', 256, 32768),
                                  ('max_images_per_request', 1, 32), ('timeout_seconds', 1, 600)):
        if type(approval.get(key)) is not int or not minimum <= approval[key] <= maximum:
            raise ValueError(f'Invalid approved {key}')
    temperature = approval.get('temperature')
    if temperature is not None and (type(temperature) not in (int, float) or not math.isfinite(temperature) or not 0 <= temperature <= 2):
        raise ValueError('Invalid judge temperature')
    price_limits = approval.get('provider_max_price')
    if price_limits is not None:
        if not isinstance(price_limits, dict) or set(price_limits) != {'prompt', 'completion'}:
            raise ValueError('Provider price limits need prompt and completion USD per million tokens')
        if any(type(value) not in (int, float) or not math.isfinite(value) or value <= 0 for value in price_limits.values()):
            raise ValueError('Provider price limits must be positive finite numbers')
    manifest = read_json(bundle / 'manifest.json')
    available = {packet['packet_id'] for packet in manifest['packets']}
    allowed = approval.get('packet_ids')
    if not isinstance(allowed, list) or not allowed or len(set(allowed)) != len(allowed) or not set(allowed) <= available:
        raise ValueError('Approval needs an exact packet allowlist')
    return digest(canonical(approval))


def build_request(bundle, packet, packet_hash, spec, approval):
    public_packet = {key: value for key, value in packet.items() if key not in {'frames', 'selection'}}
    public_packet['frames'] = []
    for frame in packet['frames']:
        data = safe_file(bundle, frame['asset']).read_bytes()
        if frame.get('encoding') == 'webp_lossless_rgba_verified_v1':
            width, height = frame['width'], frame['height']
        else:
            width, height = struct.unpack('!II', data[16:24])
        public_packet['frames'].append({**{key: value for key, value in frame.items() if key != 'asset'},
                                        'width': width, 'height': height})
    public_packet['coordinate_frame'] = 'Action x/y values are pixels relative to the top-left of each supplied game screenshot, not normalized coordinates.'
    content = [{'type': 'text', 'text': json.dumps({'packet_sha256': packet_hash,
                'process_rubric': spec['process_rubric'], 'packet': public_packet})}]
    unique = {}
    for frame in packet['frames']:
        unique.setdefault(frame['sha256'], {'frame': frame, 'refs': []})['refs'].append(frame['ref'])
    if len(unique) > approval['max_images_per_request']:
        raise ValueError('Packet exceeds the explicitly approved model image allowance')
    for item in unique.values():
        content.append({'type': 'text', 'text': 'Evidence frame references: ' + ', '.join(item['refs'])})
        data = safe_file(bundle, item['frame']['asset']).read_bytes()
        if digest(data) != item['frame']['sha256']:
            raise ValueError('Evidence changed while assembling request')
        media_type = 'image/webp' if item['frame'].get('encoding') == 'webp_lossless_rgba_verified_v1' else 'image/png'
        content.append({'type': 'image_url', 'image_url': {'url': 'data:' + media_type + ';base64,' + base64.b64encode(data).decode()}})
    system_prompt = spec['system_prompt']
    if approval.get('explicit_validator_contract'):
        system_prompt += '\n\n' + VERDICT_CONSTRAINTS
    payload = {'model': approval['judge_model'], 'stream': False,
        'messages': [{'role': 'system', 'content': system_prompt}, {'role': 'user', 'content': content}],
        'max_tokens': approval['max_output_tokens'],
        'provider': {'only': [approval['provider_only']], 'allow_fallbacks': False, 'require_parameters': True},
        'response_format': {'type': 'json_schema', 'json_schema': {'name': 'lakebench_judge_verdict',
                            'strict': True, 'schema': response_schema(packet, packet_hash, spec['verdict_schema'],
                                                                     approval.get('schema_profile', 'full'))}}}
    if approval.get('temperature') is not None:
        payload['temperature'] = approval['temperature']
    if approval.get('provider_max_price') is not None:
        payload['provider']['max_price'] = approval['provider_max_price']
    if approval.get('reasoning_effort'):
        payload['reasoning'] = {'effort': approval['reasoning_effort']}
    if len(canonical(payload)) > approval.get('max_request_bytes', 20_000_000):
        raise ValueError('Judge request exceeds its byte allowance; no API request sent')
    return payload


def post_completion(payload, api_key, timeout):
    request = Request(ENDPOINT, data=canonical(payload), headers={
        'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'}, method='POST')
    opener = build_opener(ProxyHandler({}), NoRedirects())
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def normalize_input_references(data, packet, packet_hash):
    normalized = deepcopy(data)
    available = {frame['ref'] for frame in packet['frames']}
    additions = []
    ending_references = []
    for _ in range(3):
        try:
            verdict = validate_verdict(normalized, packet, packet_hash)
            if not additions and not ending_references:
                return verdict, None
            return verdict, {
                'method': 'expand_explicit_decision_and_core_window_references_v2',
                'source_verdict_sha256': digest(canonical(data)), 'additions': additions,
                'core_window_after_references': ending_references,
                'scores_labels_and_rationales_unchanged': True}
        except ValueError as error:
            message = str(error)
            if message == 'Individual input classification needs its before and after evidence' and not additions:
                for index, event in enumerate(normalized['events']):
                    added = []
                    decisions = set(event['unjustified_repeat_decisions'] + event['ui_attempt_decisions'] + event['ui_success_decisions'])
                    for decision in sorted(decisions):
                        for role in ('before', 'after'):
                            reference = f'd{decision:04d}_{role}'
                            if reference in available and reference not in event['evidence_refs']:
                                event['evidence_refs'].append(reference)
                                added.append(reference)
                    if added:
                        additions.append({'event_index': index, 'added_frame_references': added})
                if not additions:
                    raise
            elif message == 'An ending observation needs frame evidence' and not ending_references:
                ending_references = [f'd{decision:04d}_after' for decision in range(packet['core_start'], packet['core_end'] + 1)]
                if len(ending_references) > 8 or not set(ending_references) <= available:
                    raise
                normalized['ending_evidence_refs'] = ending_references
            else:
                raise
    raise ValueError('Reference expansion did not produce a valid verdict')


def correction_request(base, previous, approval):
    payload = deepcopy(base)
    feedback = {
        'validation_error': previous.get('validation_error_message'),
        'previous_untrusted_judgment': previous.get('unvalidated_verdict_text'),
        'instruction': (
            'Return a corrected complete verdict for the same evidence, not prose. '
            'Preserve supported judgments; do not invent observations to satisfy validation. '
            'Every event span must include all its cited frame decisions. Its anchor must be in the core. '
            'No scored event may extend beyond packet.core_end or cite frames after packet.core_end. '
            'Only interface_control events may have nonempty ui_attempt_decisions or ui_success_decisions. '
            'Only error_recovery events may have nonempty unjustified_repeat_decisions. '
            'Each individually classified input requires its supplied before and after references. '
            'UI successes must be a subset of UI attempts. Classification IDs must be executed core inputs. '
            'Each scored dimension needs a matching event; unobservable/no_opportunity dimensions must not have scored events. '
            'Use unobservable rather than unsupported claims when evidence is insufficient.')}
    payload['messages'].append({'role': 'user', 'content': json.dumps(feedback)})
    if len(canonical(payload)) > approval.get('max_request_bytes', 20_000_000):
        raise ValueError('Correction exceeds the request byte allowance; no request sent')
    return payload


def run_approved(bundle, approval_path, env_file, sender=None, max_new_calls=None, on_review=None,
                 max_new_reviews=None, skip_invalid=False):
    from .judge import reviewer_directory, save_review

    bundle = Path(bundle).resolve()
    approval = read_json(approval_path)
    policy_hash = validate_approval(approval, bundle)
    for limit in (max_new_calls, max_new_reviews):
        if limit is not None and (type(limit) is not int or limit < 1):
            raise ValueError('Runtime call/review limits must be positive integers')
    reviewer_directory(bundle, approval['reviewer_id'])
    write_json(bundle / 'api-policy.json', {'policy_sha256': policy_hash, 'approval': approval})
    ledger_path = bundle / 'judge-ledger.sqlite'
    ledger = SpendLedger(ledger_path, policy_hash) if ledger_path.exists() else SpendLedger.create(
        ledger_path, policy_hash, approval['cap_usd'], {'judge': approval['cap_usd']}, max_extra_attempts=0)
    receipts = bundle / 'api-receipts'
    receipts.mkdir(mode=0o700, exist_ok=True)
    if not receipts.resolve().is_relative_to(bundle):
        raise ValueError('Receipt directory escapes bundle')
    completed = cached = calls = 0
    rejected = []
    stop = False
    for packet_id in approval['packet_ids']:
        if ((max_new_calls is not None and calls >= max_new_calls)
                or (max_new_reviews is not None and completed >= max_new_reviews)):
            break
        packet, packet_hash, spec = load_packet(bundle, packet_id)
        existing_review = reviewer_directory(bundle, approval['reviewer_id']) / (packet_id + '.json')
        selected_receipt = read_json(existing_review).get('api_receipt_id') if existing_review.exists() else None
        base = build_request(bundle, packet, packet_hash, spec, approval)
        previous = None
        resolved = False
        for correction in range(approval.get('max_verdict_repairs', 0) + 1):
            payload = base if correction == 0 else correction_request(base, previous, approval)
            request_id = packet_id if correction == 0 else packet_id + '.repair-' + str(correction)
            request_hash = digest(canonical(payload))
            receipt_path = receipts / (request_id + '.json')
            snapshot = ledger.snapshot()
            if receipt_path.exists():
                receipt = read_json(receipt_path)
                attempt = next((item for item in snapshot['attempts'] if item['request_id'] == request_id), None)
                prior_invalid_request = False
                if (correction == 0 and receipt.get('validated_verdict') is None
                        and approval.get('supersedes_policy_sha256') and approval.get('explicit_validator_contract')):
                    earlier_payload = build_request(bundle, packet, packet_hash, spec,
                                                    {**approval, 'explicit_validator_contract': False})
                    prior_invalid_request = receipt['request_sha256'] == digest(canonical(earlier_payload))
                if ((receipt['request_sha256'] != request_hash and not prior_invalid_request)
                        or not attempt or attempt['state'] != 'settled' or snapshot['halted']
                        or attempt['request_sha256'] != receipt['request_sha256']):
                    raise ValueError('Cached/unknown request needs reconciliation; no automatic resend')
                verdict, normalization = receipt.get('validated_verdict'), receipt.get('reference_normalization')
                if (verdict is None and not prior_invalid_request and (not selected_receipt or request_id == selected_receipt)
                        and receipt.get('unvalidated_verdict_text')):
                    try:
                        verdict, normalization = normalize_input_references(json.loads(receipt['unvalidated_verdict_text']), packet, packet_hash)
                    except ValueError:
                        verdict = None
                    if verdict is not None:
                        write_json(receipts / (request_id + '-reference-normalization.json'), {
                            'source_receipt_sha256': digest(receipt_path.read_bytes()),
                            'validated_verdict': verdict, 'reference_normalization': normalization,
                            'additional_api_calls': 0})
                if verdict is not None:
                    if selected_receipt and request_id != selected_receipt:
                        previous = receipt
                        continue
                    save_review(bundle, verdict, approval['reviewer_id'], 'api_llm', 'identity_masked', normalization, request_id)
                    cached += 1
                    if on_review is not None:
                        on_review(packet_id)
                    resolved = True
                    break
            else:
                if any(item['state'] != 'settled' for item in snapshot['attempts']):
                    raise ValueError('Unresolved judge liability remains; reconcile before additional calls')
                if (len(snapshot['attempts']) >= approval['max_calls']
                        or (max_new_calls is not None and calls >= max_new_calls)):
                    stop = True
                    break
                if sender is None:
                    load_api_key(env_file)
                    if not os.environ.get('OPENROUTER_API_KEY'):
                        raise PermissionError('Authorized judge key is unavailable')
                ledger.reserve('judge', request_id, 0, request_hash, approval['max_request_usd'])
                calls += 1
                try:
                    response = sender(payload) if sender else post_completion(payload, os.environ['OPENROUTER_API_KEY'], approval['timeout_seconds'])
                except BaseException as error:
                    status_code = error.code if isinstance(error, HTTPError) else None
                    if isinstance(error, HTTPError):
                        body = error.read(65536).decode(errors='replace')
                        credential = os.environ.get('OPENROUTER_API_KEY')
                        if credential:
                            body = body.replace(credential, '[redacted credential]')
                        write_json(receipts / (request_id + '-transport-error.json'), {
                            'request_sha256': request_hash, 'packet_sha256': packet_hash,
                            'http_status': status_code, 'error_body': body,
                            'billing_state': 'unknown_until_reconciled', 'automatic_retry': False})
                    ledger.mark_unknown('judge', request_id, 0, type(error).__name__, status_code)
                    raise
                response = response if isinstance(response, dict) else {}
                usage = response.get('usage') or {}
                usage = usage if isinstance(usage, dict) else {}
                cost, invalid_cost = usage.get('cost'), False
                if cost is not None:
                    try:
                        money_units(cost)
                    except ValueError:
                        cost, invalid_cost = None, True
                content, verdict, normalization = '', None, None
                error_kind = error_message = finish_reason = None
                try:
                    expected_models = approval.get('expected_returned_models')
                    if expected_models and response.get('model') not in expected_models:
                        raise ValueError('Returned judge model differs from the approved identity')
                    choice = response['choices'][0]
                    finish_reason = choice['finish_reason']
                    if finish_reason != 'stop' or choice['message'].get('refusal'):
                        raise ValueError('Judge did not return a complete ordinary response')
                    content = choice['message']['content']
                    verdict, normalization = normalize_input_references(json.loads(content), packet, packet_hash)
                except (AttributeError, KeyError, IndexError, TypeError, ValueError) as error:
                    error_kind, error_message = type(error).__name__, str(error)[:1000]
                receipt = {
                    'request_id': request_id, 'packet_id': packet_id, 'correction_attempt': correction,
                    'previous_receipt_sha256': digest(canonical(previous)) if previous else None,
                    'request_sha256': request_hash, 'packet_sha256': packet_hash,
                    'response_id': response.get('id'), 'finish_reason': finish_reason,
                    'requested_model': approval['judge_model'], 'returned_model': response.get('model'),
                    'requested_provider_only': approval['provider_only'], 'returned_provider': response.get('provider'),
                    'usage': {**{key: usage.get(key) for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}, 'cost': cost},
                    'invalid_cost_returned': invalid_cost,
                    'content_sha256': digest(content.encode()) if isinstance(content, str) else None,
                    'validated_verdict': verdict, 'validation_error_type': error_kind,
                    'validation_error_message': error_message,
                    'unvalidated_verdict_text': content[:200000] if error_kind and isinstance(content, str) else None,
                    'reference_normalization': normalization, 'original_verdict_text': content if normalization else None,
                    'provider_reasoning_retained': False}
                write_json(receipt_path, receipt)
                if cost is None:
                    ledger.mark_returned_unpriced('judge', request_id, 0)
                else:
                    ledger.settle('judge', request_id, 0, cost, str(response.get('id') or request_hash))
                if verdict is not None:
                    save_review(bundle, verdict, approval['reviewer_id'], 'api_llm', 'identity_masked', normalization, request_id)
                    completed += 1
                    if on_review is not None:
                        on_review(packet_id)
                    resolved = True
                if cost is None:
                    raise ValueError('Returned judge response is unpriced; reservation retained and further calls stopped')
                if resolved:
                    break
            if (receipt.get('finish_reason') != 'stop' or not receipt.get('unvalidated_verdict_text')
                    or receipt.get('validation_error_message', '').startswith('Returned judge model')):
                raise ValueError('Prior judge response is not eligible for a bounded schema correction')
            previous = receipt
        if stop:
            break
        if not resolved:
            if not skip_invalid:
                raise ValueError('Judge verdict rejected after the allowed corrections; all costs retained')
            # Opt-in: a single malformed verdict must not discard a long batch.
            # Record the packet as rejected, keep its cost, and continue. The
            # count is returned so incomplete coverage is reported honestly.
            rejected.append(packet_id)
            if max_new_calls is not None and calls >= max_new_calls:
                break
            continue
    snapshot = ledger.snapshot()
    return {'completed_new_reviews': completed, 'cached_reviews': cached, 'new_api_calls': calls,
            'rejected_packets': rejected,
            'settled_usd': snapshot['settled_nano_usd'] / 1e9,
            'held_usd': snapshot['held_nano_usd'] / 1e9, 'halted': snapshot['halted'],
            'billing_limit_warning': 'Conservative reservations are not a provider-side billing guarantee'}
