"""Model providers: HTTP clients for the two OpenAI-style APIs the harness speaks.

  ResponsesClient   /responses   retained (encrypted) reasoning and server-side compaction. The default.
  ChatClient        /chat/completions   no reasoning carried between turns; for providers without /responses.

Provider kinds (configs/local.toml, see configs/local.example.toml):
  openai-compatible   base_url + an API key from an environment variable
  cliproxy            a local CLIProxyAPI; the key is read from the proxy's own config.yaml at start-up,
                      so it is never copied into this repo

Rate limits: HTTP 429 (and CLIProxy's 503 credential cooldowns) are waited out, honouring the server's reset
hint, for up to `quota_wait_max` seconds per request; other transient errors are retried with backoff.

Parallel episodes share one Limiter per provider: at most `max_concurrent` requests in flight (default 4), and
when one request is told to wait (429 / cooldown), every request to that provider waits until the same time
instead of hammering the server. Retry delays are jittered so parallel episodes do not retry in step. Time
spent waiting for a free slot or for a rate limit is counted per thread (waited_seconds()), so an episode's
time budget does not pay for other episodes' requests.
"""
from __future__ import annotations

import json
import os
import random
import re
import threading
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from email.utils import parsedate_to_datetime
from pathlib import Path

RETRY_STATUS = {408, 409, 500, 502, 503, 504, 520, 521, 522, 523, 524}   # 52x: Cloudflare in front of the server
QUOTA_WAIT_SCHEDULE = (60, 300, 900, 1800, 3600)
COOLDOWN_MARKERS = ("auth_unavailable", "no auth available", "cooldown", "quota", "usage limit", "usage_limit")


class ProviderError(RuntimeError):
    pass


def weighted_tokens(prompt_tokens: int, completion_tokens: int, cached_tokens: int) -> float:
    """CAISI's weighted tokens (Evaluation of DeepSeek AI Models, 2025, appendix A2): output tokens (reasoning
    included) at 100%, input tokens not read from the prompt cache at 23%, and every input token at 2%, roughly
    what each kind costs. One budget then means about the same spend for every model, with or without a cache."""
    return completion_tokens + 0.23 * (prompt_tokens - cached_tokens) + 0.02 * prompt_tokens


@dataclass
class Usage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    reasoning_tokens: int = 0
    cached_tokens: int = 0
    requests: int = 0

    def add(self, u: dict | None) -> None:
        u = u or {}
        self.requests += 1
        self.prompt_tokens += u.get("prompt_tokens") or 0
        self.completion_tokens += u.get("completion_tokens") or 0
        self.reasoning_tokens += u.get("reasoning_tokens") or 0
        self.cached_tokens += u.get("cached_tokens") or 0

    @property
    def weighted(self) -> float:
        return weighted_tokens(self.prompt_tokens, self.completion_tokens, self.cached_tokens)


def chat_usage(raw: dict | None) -> dict:
    raw = raw or {}
    return {"prompt_tokens": raw.get("prompt_tokens") or 0, "completion_tokens": raw.get("completion_tokens") or 0,
            "reasoning_tokens": (raw.get("completion_tokens_details") or {}).get("reasoning_tokens") or 0,
            "cached_tokens": (raw.get("prompt_tokens_details") or {}).get("cached_tokens") or 0}


def responses_usage(raw: dict | None) -> dict:
    raw = raw or {}
    return {"prompt_tokens": raw.get("input_tokens") or 0, "completion_tokens": raw.get("output_tokens") or 0,
            "reasoning_tokens": (raw.get("output_tokens_details") or {}).get("reasoning_tokens") or 0,
            "cached_tokens": (raw.get("input_tokens_details") or {}).get("cached_tokens") or 0}


def _quota_wait(status: int, body: str, headers, attempt: int) -> float | None:
    """Seconds to wait for a rate limit / quota error, or None if it is not one."""
    if status == 503 and any(m in body.lower() for m in COOLDOWN_MARKERS):
        return float(QUOTA_WAIT_SCHEDULE[min(attempt, len(QUOTA_WAIT_SCHEDULE) - 1)])
    if status != 429:
        return None
    retry_after = headers.get("retry-after") if headers else None
    if retry_after:
        try:
            return float(retry_after) + 5
        except ValueError:
            try:
                return max(0.0, parsedate_to_datetime(retry_after).timestamp() - time.time()) + 5
            except (TypeError, ValueError):
                pass
    m = re.search(r'"(?:resets_in_seconds|reset_after|retry_after(?:_seconds)?)"\s*:\s*([0-9.]+)', body)
    if m:
        return float(m.group(1)) + 5
    return float(QUOTA_WAIT_SCHEDULE[min(attempt, len(QUOTA_WAIT_SCHEDULE) - 1)])


_waits = threading.local()


def waited_seconds() -> float:
    """Seconds this thread has spent waiting for a provider slot or a rate limit, so far."""
    return getattr(_waits, "seconds", 0.0)


def _count_wait(seconds: float) -> None:
    _waits.seconds = waited_seconds() + seconds


class Limiter:
    """Shared by every request to one provider: a cap on requests in flight and a common "not before" time."""

    def __init__(self, max_concurrent: int = 4, sleep=time.sleep, clock=time.monotonic):
        self.max_concurrent = max(1, int(max_concurrent))
        self._slots = threading.BoundedSemaphore(self.max_concurrent)
        self._lock = threading.Lock()
        self.not_before = 0.0
        self.sleep, self.clock = sleep, clock
        self.in_flight = self.peak = 0

    def acquire(self) -> None:
        started = self.clock()
        self._slots.acquire()
        while True:
            with self._lock:
                delay = self.not_before - self.clock()
            if delay <= 0:
                break
            self.sleep(min(delay, 60.0))
        with self._lock:
            self.in_flight += 1
            self.peak = max(self.peak, self.in_flight)
        _count_wait(self.clock() - started)

    def release(self) -> None:
        with self._lock:
            self.in_flight -= 1
        self._slots.release()

    def hold_off(self, seconds: float) -> None:
        """No request to this provider before `seconds` from now."""
        with self._lock:
            self.not_before = max(self.not_before, self.clock() + seconds)


_limiters: dict[str, Limiter] = {}
_limiters_lock = threading.Lock()


def limiter_for(name: str, max_concurrent: int) -> Limiter:
    with _limiters_lock:
        if name not in _limiters:
            _limiters[name] = Limiter(max_concurrent)
        return _limiters[name]


def jittered(seconds: float) -> float:
    return seconds * random.uniform(0.8, 1.2)


@dataclass
class _Http:
    base_url: str
    api_key: str
    timeout: float = 900.0
    retries: int = 5
    quota_wait_max: float = 8 * 3600
    log: object = None                      # callable(str) for waits and retries, optional
    limiter: Limiter | None = None

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}

    def get(self, path: str):
        req = urllib.request.Request(self.base_url.rstrip("/") + path, headers=self._headers())
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)

    def post(self, path: str, body: dict, stream: bool = False):
        """JSON response, or for stream=True the list of SSE event objects."""
        payload = json.dumps(body).encode()
        failures = quota_waits = 0
        waited = 0.0
        while True:
            req = urllib.request.Request(self.base_url.rstrip("/") + path, data=payload, headers=self._headers())
            wait = None
            if self.limiter:
                self.limiter.acquire()
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    if not stream:
                        return json.load(resp)
                    return [json.loads(line[5:]) for line in (raw.decode("utf-8").strip() for raw in resp)
                            if line.startswith("data:") and line[5:].strip() not in ("", "[DONE]")]
            except urllib.error.HTTPError as e:
                detail = e.read().decode("utf-8", "replace")[:2000]
                wait = _quota_wait(e.code, detail, e.headers, quota_waits)
                if wait is None or waited + wait > self.quota_wait_max:
                    wait = None
                    failures += 1
                    if e.code not in RETRY_STATUS or failures > self.retries:
                        raise ProviderError(f"HTTP {e.code}: {detail}") from None
                else:
                    quota_waits, waited = quota_waits + 1, waited + wait
                    self._say(f"rate limited (HTTP {e.code}); waiting {wait:.0f}s")
                    if self.limiter:
                        self.limiter.hold_off(wait)               # everyone on this provider waits too
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
                failures += 1
                if failures > self.retries:
                    raise ProviderError(f"request failed: {e}") from None
            finally:
                if self.limiter:
                    self.limiter.release()
            if wait is not None:
                self._sleep(wait)
                continue
            delay = jittered(min(60, 2 ** failures))
            self._say(f"request failed, retry {failures}/{self.retries} in {delay:.0f}s")
            self._sleep(delay)

    @staticmethod
    def _sleep(seconds: float) -> None:
        time.sleep(seconds)
        _count_wait(seconds)

    def _say(self, text: str) -> None:
        if self.log:
            self.log(text)


@dataclass
class ResponsesClient:
    """Stateless /responses calls (store=false) returning encrypted reasoning to be sent back next turn."""
    http: _Http
    model: str
    reasoning_effort: str | None = None
    reasoning_summary: str | None = "detailed"
    params: dict = field(default_factory=dict)
    api = "responses"

    def _body(self, instructions: str, items: list[dict], tools: list[dict] | None, cache_key: str | None) -> dict:
        body = {"model": self.model, "instructions": instructions, "input": items, "store": False,
                "include": ["reasoning.encrypted_content"], **self.params}
        reasoning = {k: v for k, v in (("effort", self.reasoning_effort), ("summary", self.reasoning_summary)) if v}
        if reasoning:
            body["reasoning"] = reasoning
        if tools:
            body["tools"] = tools
        if cache_key:
            body["prompt_cache_key"] = cache_key
        return body

    def respond(self, instructions: str, items: list[dict], tools: list[dict], cache_key: str | None) -> dict:
        data = self.http.post("/responses", self._body(instructions, items, tools, cache_key))
        if not data.get("output"):
            raise ProviderError(f"empty response: {str(data)[:500]}")
        return data

    def compact(self, instructions: str, items: list[dict], cache_key: str | None) -> tuple[dict, dict]:
        """Server-side compaction (Codex RemoteCompaction V2): a streamed call ending with a compaction trigger.
        Returns (the single compaction item, the final response)."""
        body = {**self._body(instructions, items + [{"type": "compaction_trigger"}], None, cache_key), "stream": True}
        events = self.http.post("/responses", body, stream=True)
        done = [e["item"] for e in events if e.get("type") == "response.output_item.done"]
        final = next((e["response"] for e in events if e.get("type") == "response.completed"), None)
        failed = [e.get("type") for e in events if e.get("type") in ("response.failed", "response.incomplete", "error")]
        compactions = [i for i in done if i.get("type") == "compaction"]
        if failed or final is None or len(compactions) != 1:
            raise ProviderError(f"compaction failed: events {failed}, items {[i.get('type') for i in done]}")
        return compactions[0], final

    def list_models(self) -> list[str]:
        return sorted(m["id"] for m in self.http.get("/models").get("data", []))


@dataclass
class ChatClient:
    """/chat/completions. The model's reasoning is not carried between turns: prefer ResponsesClient."""
    http: _Http
    model: str
    reasoning_effort: str | None = None
    params: dict = field(default_factory=dict)
    api = "chat"

    def complete(self, messages: list[dict], tools: list[dict]) -> dict:
        body = {"model": self.model, "messages": messages, "tools": tools, "tool_choice": "auto", **self.params}
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        data = self.http.post("/chat/completions", body)
        if not data.get("choices"):
            raise ProviderError(f"unexpected response: {str(data)[:500]}")
        return data

    def list_models(self) -> list[str]:
        return sorted(m["id"] for m in self.http.get("/models").get("data", []))


def cliproxy_api_key(config_path: str | Path) -> str:
    """First entry of `api-keys:` in a CLIProxyAPI config.yaml."""
    text = Path(config_path).read_text(encoding="utf-8")
    block = re.search(r"^api-keys:\s*\n((?:[ \t]+-.*\n?|[ \t]*#.*\n|[ \t]*\n)+)", text, re.M)
    if block:
        for line in block.group(1).splitlines():
            m = re.match(r"""\s*-\s*["']?([^"'\s#]+)""", line)
            if m:
                return m.group(1)
    raise ValueError(f"no api-keys entry in {config_path}")


def make_http(provider: dict, log=None, name: str | None = None) -> _Http:
    """`provider` is one [providers.<name>] table of configs/local.toml. `name` shares its Limiter
    (max_concurrent requests in flight, default 4) with every other client of that provider."""
    kind = provider.get("kind", "openai-compatible")
    if kind == "cliproxy":
        key = cliproxy_api_key(provider["config_path"])
    elif kind == "scripted":
        raise ValueError("a scripted provider has no HTTP endpoint")
    elif kind == "openai-compatible":
        env = provider.get("api_key_env", "")
        key = os.environ.get(env, "") if env else ""
        if not key:
            raise ValueError(f"set api_key_env for this provider and export that variable (now {env!r})")
    else:
        raise ValueError(f"unknown provider kind {kind!r}")
    limiter = limiter_for(name or provider["base_url"], int(provider.get("max_concurrent", 4)))
    return _Http(provider["base_url"], key, timeout=float(provider.get("timeout", 900)),
                 retries=int(provider.get("retries", 5)), quota_wait_max=float(provider.get("quota_wait_max", 8 * 3600)),
                 log=log, limiter=limiter)


def make_client(provider: dict, model, log=None, name: str | None = None):
    """`model` is a config.ModelConfig: name, api ("responses" | "chat"), reasoning settings, extra params."""
    if provider.get("kind") == "scripted":
        from .scripted import ScriptedClient
        return ScriptedClient.from_provider(provider, model)
    http = make_http(provider, log, name)
    if model.api == "responses":
        return ResponsesClient(http, model.name, model.reasoning_effort, model.reasoning_summary, dict(model.params))
    if model.api == "chat":
        return ChatClient(http, model.name, model.reasoning_effort, dict(model.params))
    raise ValueError(f"unknown api {model.api!r} (responses or chat)")
