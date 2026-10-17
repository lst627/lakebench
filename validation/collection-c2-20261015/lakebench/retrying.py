"""Bounded request-only retries; never executes or repeats a game action."""
from datetime import timezone
from email.utils import parsedate_to_datetime
import hashlib
import json
import math
import time
from types import SimpleNamespace

import httpx2
from openai import APIConnectionError, APIStatusError


class ReturnedResponseError(RuntimeError):
    def __init__(self, response):
        super().__init__('Response returned but accounting failed; record the decision and stop, never retry it silently')
        self.response = response


def retry_after_seconds(error, wall_time):
    response = getattr(error, 'response', None)
    header = response.headers.get('retry-after') if response is not None else None
    if header is None:
        return None
    try:
        delay = float(header)
    except ValueError:
        try:
            date = parsedate_to_datetime(header)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            delay = date.timestamp() - wall_time
        except (ValueError, TypeError, OverflowError):
            return None
    return delay if math.isfinite(delay) and delay >= 0 else None


def retry_delay(error, fallback, wall_time):
    delay = retry_after_seconds(error, wall_time)
    return fallback if delay is None else max(fallback, delay)


def retryable(error, wall_time=None):
    if isinstance(error, APIStatusError):
        bodies = [error.body]
        try:
            bodies.append(error.response.json())
        except ValueError:
            pass
        nodes = []
        for body in bodies:
            if isinstance(body, dict):
                nodes.append(body)
                if isinstance(body.get('error'), dict):
                    nodes.append(body['error'])
        nodes += [node['metadata'] for node in list(nodes) if isinstance(node.get('metadata'), dict)]
        policy_stops = {'refusal','content_filter','content_policy_violation','safety','guardrail_violation'}
        if any(isinstance(node.get(key), str) and node[key].lower() in policy_stops
               for node in nodes for key in ('code','type','finish_reason','stop_reason')):
            return False
        categories = [node['error_type'] for node in nodes if node.get('error_type') is not None]
        if error.status_code == 402:
            delay = retry_after_seconds(error, time.time() if wall_time is None else wall_time)
            return (all(category == 'payment_required' for category in categories)
                    and any(node.get('limit_source') == 'openrouter_in_flight_budget' for node in nodes)
                    and delay is not None and delay > 0)
        transient = {'server','timeout','provider_unavailable','provider_overloaded','rate_limit_exceeded'}
        if any(not isinstance(category, str) or category not in transient for category in categories):
            return False
        return error.status_code in {408, 429, 500, 502, 503, 504, 524, 529}
    if isinstance(error, APIConnectionError):
        return not isinstance(error.__cause__, (httpx2.LocalProtocolError, httpx2.UnsupportedProtocol))
    return isinstance(error, (httpx2.TimeoutException, httpx2.NetworkError, httpx2.RemoteProtocolError))


def bounded_request(operation, payload, ledger, pool, request_id, maximum_usd, usage,
                    deadline, sleep=time.sleep, monotonic=time.monotonic, wall_clock=time.time, request_timeout=600,
                    on_response=None):
    if type(deadline) not in (int, float) or not math.isfinite(deadline):
        raise ValueError('A finite wall-time deadline is required')
    if type(request_timeout) not in (int, float) or not math.isfinite(request_timeout) or request_timeout <= 0:
        raise ValueError('A finite positive request timeout is required')
    canonical = json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False)
    request_sha256 = hashlib.sha256(canonical.encode()).hexdigest()
    for retry_number in range(3):
        if monotonic() >= deadline:
            raise TimeoutError('Request/retry wall-time budget exhausted')
        ledger.reserve(pool, request_id, retry_number, request_sha256, maximum_usd)
        remaining = deadline - monotonic()
        if remaining <= 0:
            ledger.settle(pool, request_id, retry_number, 0, 'local:not-dispatched-deadline')
            raise TimeoutError('Deadline expired before dispatch; no request sent')
        try:
            response = operation(json.loads(canonical), min(request_timeout, remaining))
        except BaseException as error:
            ledger.mark_unknown(pool, request_id, retry_number, type(error).__name__, getattr(error, 'status_code', None))
            if not isinstance(error, Exception) or not retryable(error, wall_clock()) or retry_number == 2:
                raise
            delay = retry_delay(error, (5, 15)[retry_number], wall_clock())
            if monotonic() + delay >= deadline:
                raise TimeoutError('Retry-After/backoff exceeds remaining wall-time budget') from error
            sleep(delay)
            continue
        try:
            if on_response is not None:
                on_response(response)
            cost, evidence = usage(response)
            if cost is None:
                ledger.mark_returned_unpriced(pool, request_id, retry_number)
            else:
                ledger.settle(pool, request_id, retry_number, cost, evidence)
        except Exception as error:
            try:
                snapshot = ledger.snapshot()
                attempt = next(row for row in snapshot['attempts'] if (row['pool'],row['request_id'],row['retry_number']) == (pool,request_id,retry_number))
                if attempt['actual'] is None:
                    ledger.mark_returned_unpriced(pool, request_id, retry_number)
            except Exception:
                pass
            raise ReturnedResponseError(response) from error
        return response


class RequestAccounting:
    def __init__(self, ledger, pool, maximum_usd, *, request_timeout=600, sleep=time.sleep):
        self.ledger = ledger
        self.pool = pool
        self.maximum_usd = maximum_usd
        self.request_timeout = request_timeout
        self.sleep = sleep
        self.returned_failure_streak = 0
        self.returned_failure_continuations = 0
        self.returned_retry_after = None

    def metadata(self):
        return {'protocol_sha256': self.ledger.protocol_sha256, 'pool': self.pool,
                'maximum_request_usd': str(self.maximum_usd), 'request_timeout_seconds': self.request_timeout,
                'max_consecutive_returned_failure_continuations': 2, 'max_returned_failure_continuations': 20,
                'implementation': 'offline-episode-integration-not-approved-for-production'}

    def request(self, client, payload, request_id, deadline, *, on_response=None):
        self.returned_retry_after = None

        def operation(body, timeout):
            raw = client.responses.with_raw_response.create(**body, timeout=timeout)
            self.returned_retry_after = retry_after_seconds(SimpleNamespace(response=raw), time.time())
            return raw.parse()

        def usage(response):
            values = response.usage.model_dump() if response.usage else {}
            return values.get('cost'), response.id

        response = bounded_request(operation,
            payload, self.ledger, self.pool, request_id, self.maximum_usd, usage,
            deadline, sleep=self.sleep, request_timeout=self.request_timeout, on_response=on_response)
        if usage(response)[0] is None:
            raise ReturnedResponseError(response)
        return response

    def returned_failure_plan(self, record, remaining_decisions, deadline, monotonic=time.monotonic):
        error = record.get('response_error')
        eligible = (record.get('status') == 'failed' and not record.get('refusal')
                    and not record.get('accounting_error_kind') and isinstance(error, dict)
                    and error.get('code') in {'server_error', 'rate_limit_exceeded'}
                    and not any(value is not None for key, value in error.items() if key not in {'code', 'message'}))
        if not eligible:
            self.returned_failure_streak = 0
            return None
        self.returned_failure_streak += 1
        plan = {'continue': False, 'error_code': error['code'], 'consumed_decision': True,
                'consecutive_failures': self.returned_failure_streak,
                'continuations_used': self.returned_failure_continuations}
        if remaining_decisions <= 0:
            return plan | {'stop_reason': 'action_budget'}
        if self.returned_failure_streak > 2 or self.returned_failure_continuations >= 20:
            return plan | {'stop_reason': 'returned_failure_retry_budget'}
        delay = max((5, 15)[self.returned_failure_streak - 1], self.returned_retry_after or 0)
        if monotonic() + delay >= deadline:
            return plan | {'stop_reason': 'time_budget', 'required_delay_seconds': delay}
        self.returned_failure_continuations += 1
        return plan | {'continue': True, 'delay_seconds': delay,
                       'continuations_used': self.returned_failure_continuations}
