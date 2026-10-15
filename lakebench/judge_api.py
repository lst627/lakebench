import base64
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


def implementation_digest():
    directory = Path(__file__).resolve().parent
    files = {name: digest((directory / name).read_bytes())
             for name in ('judge.py', 'judge_contract.py', 'judge_evidence.py', 'judge_api.py', 'spending.py', 'config.py')}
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
        content.append({'type': 'image_url', 'image_url': {'url': 'data:image/png;base64,' + base64.b64encode(data).decode()}})
    payload = {'model': approval['judge_model'], 'stream': False,
        'messages': [{'role': 'system', 'content': spec['system_prompt']}, {'role': 'user', 'content': content}],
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
    return payload


def post_completion(payload, api_key, timeout):
    request = Request(ENDPOINT, data=canonical(payload), headers={
        'Authorization': 'Bearer ' + api_key, 'Content-Type': 'application/json'}, method='POST')
    opener = build_opener(ProxyHandler({}), NoRedirects())
    with opener.open(request, timeout=timeout) as response:
        return json.load(response)


def run_approved(bundle, approval_path, env_file, sender=None):
    from .judge import reviewer_directory, save_review

    bundle = Path(bundle).resolve()
    approval = read_json(approval_path)
    policy_hash = validate_approval(approval, bundle)
    reviewer_directory(bundle, approval['reviewer_id'])
    write_json(bundle / 'api-policy.json', {'policy_sha256': policy_hash, 'approval': approval})
    ledger_path = bundle / 'judge-ledger.sqlite'
    ledger = SpendLedger(ledger_path, policy_hash) if ledger_path.exists() else SpendLedger.create(
        ledger_path, policy_hash, approval['cap_usd'], {'judge': approval['cap_usd']}, max_extra_attempts=0)
    receipts = bundle / 'api-receipts'
    receipts.mkdir(mode=0o700, exist_ok=True)
    if not receipts.resolve().is_relative_to(bundle):
        raise ValueError('Receipt directory escapes bundle')
    completed = cached = 0
    for packet_id in approval['packet_ids']:
        packet, packet_hash, spec = load_packet(bundle, packet_id)
        payload = build_request(bundle, packet, packet_hash, spec, approval)
        request_hash = digest(canonical(payload))
        receipt_path = receipts / (packet_id + '.json')
        if receipt_path.exists():
            receipt = read_json(receipt_path)
            snapshot = ledger.snapshot()
            attempt = next((item for item in snapshot['attempts'] if item['request_id'] == packet_id), None)
            if receipt['request_sha256'] != request_hash or not attempt or attempt['state'] != 'settled' or snapshot['halted']:
                raise ValueError('Cached/unknown request needs accounting reconciliation; no automatic resend')
            if receipt.get('validated_verdict') is None:
                raise ValueError('Prior judge response failed validation; no automatic retry')
            save_review(bundle, receipt['validated_verdict'], approval['reviewer_id'], 'api_llm', 'identity_masked')
            cached += 1
            continue
        snapshot = ledger.snapshot()
        if any(item['state'] != 'settled' for item in snapshot['attempts']):
            raise ValueError('Unresolved judge liability remains; reconcile before additional calls')
        if len(snapshot['attempts']) >= approval['max_calls']:
            break
        if sender is None:
            load_api_key(env_file)
            if not os.environ.get('OPENROUTER_API_KEY'):
                raise PermissionError('Authorized judge key is unavailable')
        ledger.reserve('judge', packet_id, 0, request_hash, approval['max_request_usd'])
        try:
            response = sender(payload) if sender else post_completion(payload, os.environ['OPENROUTER_API_KEY'], approval['timeout_seconds'])
        except BaseException as error:
            status_code = error.code if isinstance(error, HTTPError) else None
            if isinstance(error, HTTPError):
                body = error.read(65536).decode(errors='replace')
                credential = os.environ.get('OPENROUTER_API_KEY')
                if credential:
                    body = body.replace(credential, '[redacted credential]')
                write_json(receipts / (packet_id + '-transport-error.json'), {
                    'request_sha256': request_hash, 'packet_sha256': packet_hash,
                    'http_status': status_code, 'error_body': body,
                    'billing_state': 'unknown_until_reconciled', 'automatic_retry': False})
            ledger.mark_unknown('judge', packet_id, 0, type(error).__name__, status_code)
            raise
        response = response if isinstance(response, dict) else {}
        usage = response.get('usage') or {}
        usage = usage if isinstance(usage, dict) else {}
        cost = usage.get('cost')
        invalid_cost = False
        if cost is not None:
            try:
                money_units(cost)
            except ValueError:
                cost, invalid_cost = None, True
        content = ''
        verdict = None
        error_kind = None
        finish_reason = None
        try:
            choice = response['choices'][0]
            finish_reason = choice['finish_reason']
            if finish_reason != 'stop' or choice['message'].get('refusal'):
                raise ValueError('Judge did not return a complete ordinary response')
            content = choice['message']['content']
            verdict = validate_verdict(json.loads(content), packet, packet_hash)
        except (AttributeError, KeyError, IndexError, TypeError, ValueError) as error:
            error_kind = type(error).__name__
        receipt = {'request_sha256': request_hash, 'packet_sha256': packet_hash,
            'response_id': response.get('id'), 'finish_reason': finish_reason,
            'requested_model': approval['judge_model'], 'returned_model': response.get('model'),
            'requested_provider_only': approval['provider_only'], 'returned_provider': response.get('provider'),
            'usage': {**{key: usage.get(key) for key in ('prompt_tokens', 'completion_tokens', 'total_tokens')}, 'cost': cost},
            'invalid_cost_returned': invalid_cost,
            'content_sha256': digest(content.encode()) if isinstance(content, str) else None,
            'validated_verdict': verdict, 'validation_error_type': error_kind,
            'provider_reasoning_retained': False}
        write_json(receipt_path, receipt)
        if cost is None:
            ledger.mark_returned_unpriced('judge', packet_id, 0)
        else:
            ledger.settle('judge', packet_id, 0, cost, str(response.get('id') or request_hash))
        if verdict is not None:
            save_review(bundle, verdict, approval['reviewer_id'], 'api_llm', 'identity_masked')
            completed += 1
        if cost is None:
            raise ValueError('Returned judge response is unpriced; reservation retained and further calls stopped')
        if verdict is None:
            raise ValueError('Judge verdict rejected; actual cost retained and no automatic retry made')
    snapshot = ledger.snapshot()
    return {'completed_new_reviews': completed, 'cached_reviews': cached,
            'settled_usd': snapshot['settled_nano_usd'] / 1e9,
            'held_usd': snapshot['held_nano_usd'] / 1e9, 'halted': snapshot['halted'],
            'billing_limit_warning': 'Conservative reservations are not a provider-side billing guarantee'}
