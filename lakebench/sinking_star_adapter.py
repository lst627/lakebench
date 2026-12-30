"""Browser-game boundary for Sinking Star's ResponsesConversation.

The upstream conversation implementation lives in vendor/sinking_star.  This
module supplies only the controls that differ between its keyboard puzzle and
LakeBench's screenshot-and-pointer games.  It makes no network requests.
"""

from __future__ import annotations

import json
import os
import time
import base64
import hashlib

from .core import Action
from .vendor.sinking_star.conversation import (
    ModelTurn, ResponsesConversation, ToolCall, _summary,
)
from .vendor.sinking_star.providers import ResponsesClient, _Http, responses_usage, weighted_tokens


UPSTREAM_COMMIT = "01f66eb02b8a4c11646debbf4c1e717116a03cc1"
COMPACT_THRESHOLD_TOKENS = 175_000
RETAINED_TOKENS = 64_000
MAX_WEIGHTED_TOKENS = 1_000_000
MAX_NUDGES = 3
OPENROUTER_URL = "https://openrouter.ai/api/v1"

SYSTEM_PROMPT = """\
You are playing a puzzle game. You see the game screen as an image after every action.

Your goal: solve the puzzle on the screen. Use the `act` tool to interact with it.
Coordinates are integer pixels relative to the screenshot, with (0, 0) at the top left.

Controls:
  click   Click a point on the screen.
  drag    Drag from one point to another.
  key     Press one of ArrowLeft, ArrowRight, ArrowUp, ArrowDown, Enter, Escape, Space.
  wait    Let time pass (up to 5 seconds).
  done    Report that the screen shows the game is complete.
  blocked Report a browser or game obstacle that prevents further play.
"""

FIRST_MESSAGE = "Here is the game screen. Solve the puzzle."
AFTER_ACTIONS = "The screen after your actions:"
NUDGE = "Act with the `act` tool."


def tool_schemas() -> list[dict]:
    """The one game-specific function tool; upstream handles its call and result."""
    return [{"type": "function", "function": {
        "name": "act",
        "description": "Perform one player action, then see the game screen.",
        "parameters": {
            "type": "object", "additionalProperties": False,
            "required": ["kind"],
            "properties": {
                "kind": {"type": "string", "enum": ["click", "drag", "key", "wait", "done", "blocked"]},
                "x": {"type": ["integer", "null"]},
                "y": {"type": ["integer", "null"]},
                "end_x": {"type": ["integer", "null"]},
                "end_y": {"type": ["integer", "null"]},
                "key": {"type": ["string", "null"], "enum": ["ArrowLeft", "ArrowRight", "ArrowUp",
                                                        "ArrowDown", "Enter", "Escape", "Space", None]},
                "milliseconds": {"type": "integer", "minimum": 0, "maximum": 5000},
            },
        },
    }}]


def parse_action(name: str, arguments: str) -> Action:
    if name != "act":
        raise ValueError("unknown tool; use act")
    try:
        values = json.loads(arguments or "{}")
    except json.JSONDecodeError as error:
        raise ValueError(f"tool arguments are not valid JSON: {error}") from None
    if not isinstance(values, dict):
        raise ValueError("tool arguments must be an object")
    allowed = {"kind", "x", "y", "end_x", "end_y", "key", "milliseconds"}
    unknown = set(values) - allowed
    if unknown:
        raise ValueError(f"unknown tool arguments: {', '.join(sorted(unknown))}")
    return Action.model_validate({"x": None, "y": None, "end_x": None, "end_y": None,
                                  "key": None, "milliseconds": 0, "note": "", "memory": "", **values})


def new_conversation(client, *, cache_key: str | None = None, images_in_context: int | None = None):
    return ResponsesConversation(
        client, SYSTEM_PROMPT, tool_schemas(), images_in_context=images_in_context,
        compact_threshold=COMPACT_THRESHOLD_TOKENS, retained_tokens=RETAINED_TOKENS,
        cache_key=cache_key)


class OpenRouterConversation(ResponsesConversation):
    """Upstream history loop with OpenRouter compaction and pinned routing.

    The provider may return an automatic ``context_management`` item. At the
    upstream threshold we also issue Sinking Star's explicit compaction trigger
    before the next player request, since some long image histories exceeded
    the threshold without an automatic item. Automatic items replace the input
    history; explicit items retain upstream's recent-turn window.
    """

    def compact(self) -> dict:
        result = super().compact()
        raw_usage = (getattr(self.client, "last_compaction_response", None) or {}).get("usage") or {}
        if raw_usage.get("cost") is not None:
            result["usage"]["cost"] = raw_usage["cost"]
        return result

    def prepare_for_request(self) -> dict | None:
        # OpenRouter's automatic context_management did not compact some long
        # image histories. Use Sinking Star's explicit trigger at its original
        # threshold, before the request manifest is frozen.
        if getattr(self, "_prepared_compaction", None) is not None:
            raise ValueError("a prepared compaction was not consumed")
        self._prepared_compaction = self.compact() if self._should_compact() else None
        return self._prepared_compaction

    def ask(self) -> ModelTurn:
        prepared = getattr(self, "_prepared_compaction", None)
        self.items += self.pending
        self.pending = []
        started = time.monotonic()
        data = self.client.respond(self.instructions, self.items, self.tools, self.cache_key)
        self._prepared_compaction = None
        output = [{k: v for k, v in item.items() if k != "status"} for item in data["output"]]
        compactions = [(i, item) for i, item in enumerate(output) if item.get("type") == "compaction"]
        if len(compactions) > 1:
            raise ValueError("provider returned more than one compaction item")
        compaction = prepared
        if compactions:
            index, item = compactions[0]
            before = len(self.items)
            self.items = [item] + output[index + 1:]
            self.compactions += 1
            automatic = {"items_before": before, "items_after": len(self.items), "item": item}
            compaction = {"explicit": prepared, "automatic": automatic} if prepared else automatic
        else:
            self.items.extend(output)
        usage = responses_usage(data.get("usage"))
        self.last_input, self.last_output = usage["prompt_tokens"], usage["completion_tokens"]
        calls = [ToolCall(item["call_id"], item.get("name", ""), item.get("arguments", ""))
                 for item in output if item.get("type") == "function_call"]
        text = "".join(part.get("text", "") for item in output if item.get("type") == "message"
                       for part in item.get("content") or [] if part.get("type") == "output_text") or None
        return ModelTurn(calls, text, _summary(output), usage, data.get("model", ""),
                         round(time.monotonic() - started, 1), output, compaction)


class OpenRouterResponsesClient(ResponsesClient):
    """Keep upstream request construction and expose raw usage for LakeBench logs."""

    last_response: dict | None = None
    last_compaction_response: dict | None = None

    def _body(self, instructions, items, tools, cache_key):
        body = super()._body(instructions, items, tools, cache_key)
        if items and items[-1].get("type") == "compaction_trigger":
            # OpenAI's Responses route rejects compaction requests with a
            # smaller maximum, even when the actual compacted output is short.
            body["max_output_tokens"] = max(20_000, body.get("max_output_tokens") or 0)
        return body

    def compact(self, instructions, items, cache_key):
        item, final = super().compact(instructions, items, cache_key)
        self.last_compaction_response = final
        return item, final

    def respond(self, instructions, items, tools, cache_key):
        response = super().respond(instructions, items, tools, cache_key)
        self.last_response = response
        return response


def create_openrouter_client(model: str, effort: str | None, max_output_tokens: int,
                             provider_only: str | None, *, http=None, timeout: float = 900) -> OpenRouterResponsesClient:
    """The upstream Responses client, routed through OpenRouter's documented compaction API."""
    if not provider_only:
        raise ValueError("paradigm3 requires a pinned OpenRouter provider for compaction continuity")
    if http is None:
        api_key = os.environ.get("OPENROUTER_API_KEY")
        if not api_key:
            raise PermissionError("OPENROUTER_API_KEY is required for a Sinking Star rollout")
        http = _Http(OPENROUTER_URL, api_key, timeout=timeout, retries=0, quota_wait_max=0)
    params = {"max_output_tokens": max_output_tokens,
              "context_management": [{"type": "compaction", "compact_threshold": COMPACT_THRESHOLD_TOKENS}],
              "parallel_tool_calls": False, "max_tool_calls": 1}
    if provider_only:
        params["provider"] = {"only": [provider_only], "allow_fallbacks": False, "require_parameters": True}
    return OpenRouterResponsesClient(http=http, model=model, reasoning_effort=effort,
                                     reasoning_summary="detailed", params=params)


def new_openrouter_conversation(client, *, cache_key: str | None = None,
                                 images_in_context: int | None = None):
    return OpenRouterConversation(
        client, SYSTEM_PROMPT, tool_schemas(), images_in_context=images_in_context,
        compact_threshold=COMPACT_THRESHOLD_TOKENS, retained_tokens=RETAINED_TOKENS,
        cache_key=cache_key)


def conversation_state(conversation: ResponsesConversation) -> dict:
    """Record upstream state for exact continuation; screenshot items remain intact."""
    return {"schema_version": 1, "upstream_commit": UPSTREAM_COMMIT,
            "instructions": conversation.instructions, "tools": conversation.tools,
            "images_in_context": conversation.images_in_context,
            "compact_threshold": conversation.compact_threshold,
            "retained_tokens": conversation.retained_tokens,
            "cache_key": conversation.cache_key, "items": conversation.items,
            "pending": conversation.pending, "last_input": conversation.last_input,
            "last_output": conversation.last_output, "compactions": conversation.compactions}


def request_image_manifest(body: dict, image_refs: dict[str, dict]) -> dict:
    """Bind every screenshot sent in a paradigm3 request to a saved frame."""
    images = []
    for item in body["input"]:
        for part in item.get("content", []) if isinstance(item.get("content"), list) else []:
            if part.get("type") != "input_image":
                continue
            url = part.get("image_url", "")
            if not url.startswith("data:image/png;base64,"):
                raise ValueError("paradigm3 request contains an unsupported image")
            png = base64.b64decode(url.split(",", 1)[1], validate=True)
            digest = hashlib.sha256(png).hexdigest()
            if digest not in image_refs:
                raise ValueError("paradigm3 request image has no saved frame")
            images.append({"ref": image_refs[digest], "sha256": digest})
    canonical = json.dumps(body, sort_keys=True, separators=(",", ":"))
    return {"schema_version": 2, "harness": "paradigm3", "input_items": len(body["input"]),
            "request_sha256": hashlib.sha256(canonical.encode()).hexdigest(), "images": images}


def verify_request_image_manifest(manifest: dict, image_loader) -> None:
    if (manifest.get("schema_version") != 2 or manifest.get("harness") != "paradigm3"
            or not isinstance(manifest.get("images"), list)
            or not isinstance(manifest.get("input_items"), int)
            or not isinstance(manifest.get("request_sha256"), str)
            or len(manifest["request_sha256"]) != 64):
        raise ValueError("Invalid paradigm3 request manifest")
    for image in manifest["images"]:
        expected = image.get("sha256")
        if not isinstance(expected, str) or len(expected) != 64:
            raise ValueError("Invalid paradigm3 image digest")
        if hashlib.sha256(image_loader(image.get("ref"))).hexdigest() != expected:
            raise ValueError("paradigm3 request image differs from its saved frame")


def restore_conversation(client, state: dict, *, openrouter: bool = False) -> ResponsesConversation:
    if state.get("schema_version") != 1 or state.get("upstream_commit") != UPSTREAM_COMMIT:
        raise ValueError("incompatible Sinking Star conversation checkpoint")
    factory = new_openrouter_conversation if openrouter else new_conversation
    conversation = factory(client, cache_key=state["cache_key"],
                           images_in_context=state["images_in_context"])
    expected = (SYSTEM_PROMPT, conversation.tools, COMPACT_THRESHOLD_TOKENS, RETAINED_TOKENS)
    recorded = (state["instructions"], state["tools"], state["compact_threshold"], state["retained_tokens"])
    if recorded != expected:
        raise ValueError("Sinking Star checkpoint has different prompt, tools, or compaction settings")
    conversation.items = state["items"]
    conversation.pending = state["pending"]
    conversation.last_input = state["last_input"]
    conversation.last_output = state["last_output"]
    conversation.compactions = state["compactions"]
    return conversation


def weighted_usage(usage: dict) -> float:
    return weighted_tokens(usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0),
                           usage.get("cached_tokens", 0))


def decide_browser_action(conversation: ResponsesConversation, png: bytes, *, first: bool,
                          observe: bool = True, before_request=None):
    """One upstream model turn translated into LakeBench's one-action record."""
    if observe:
        conversation.observe(FIRST_MESSAGE if first else AFTER_ACTIONS, png)
    explicit_compaction = (conversation.prepare_for_request()
                           if isinstance(conversation, OpenRouterConversation) else None)
    if before_request is not None:
        before_request(conversation)
    turn = conversation.ask()
    raw = getattr(conversation.client, "last_response", None) or {}
    raw_usage = raw.get("usage") or {}
    compact_usage = (explicit_compaction or {}).get("usage") or {}
    usage = {"input_tokens": (raw_usage.get("input_tokens") or 0) + (compact_usage.get("prompt_tokens") or 0),
             "output_tokens": (raw_usage.get("output_tokens") or 0) + (compact_usage.get("completion_tokens") or 0)}
    usage["total_tokens"] = usage["input_tokens"] + usage["output_tokens"]
    if raw_usage.get("cost") is not None and (not explicit_compaction or compact_usage.get("cost") is not None):
        usage["cost"] = raw_usage["cost"] + (compact_usage.get("cost") or 0)
    record = {"response_id": raw.get("id"), "status": raw.get("status", "completed"),
              "response_model": turn.model, "usage": usage,
              "reasoning_retained": sum(item.get("type") == "reasoning" and bool(item.get("encrypted_content"))
                                        for item in turn.output),
              "reasoning_summary": turn.reasoning, "raw_output": turn.text,
              "compaction": turn.compaction,
              "upstream_weighted_tokens": weighted_usage(turn.usage) +
                                          weighted_usage(compact_usage)}
    if len(turn.calls) != 1:
        error = "Use exactly one act tool call per browser decision"
        for call in turn.calls:
            conversation.answer(call.id, error)
        if not turn.calls:
            conversation.say(NUDGE)
            record["no_action_reason"] = "model_no_action"
        else:
            record["validation_error"] = error
        return None, record, None
    call = turn.calls[0]
    try:
        action = parse_action(call.name, call.arguments)
    except ValueError as error:
        record["validation_error"] = str(error)
        record["raw_action"] = {"tool": call.name, "arguments": call.arguments}
        return None, record, call.id
    record["action"] = action.model_dump()
    return action, record, call.id


def answer_browser_action(conversation: ResponsesConversation, call_id: str | None,
                          action: Action | None, feedback: dict | None, executed: bool) -> None:
    if call_id is None:
        return
    if feedback:
        conversation.answer(call_id, "error: " + feedback.get("message", "action rejected"))
    elif action is None:
        conversation.answer(call_id, "error: invalid action")
    elif executed:
        conversation.answer(call_id, "sent: " + action.kind)
    else:
        conversation.answer(call_id, "reported: " + action.kind)
