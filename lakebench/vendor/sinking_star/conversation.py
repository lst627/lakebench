"""The conversation with the model, behind one interface:

    observe(text, png)      a user message with a new screenshot
    say(text)               a user message without one (nudges)
    ask() -> ModelTurn      one model call on the history; the reply joins the history
    answer(call_id, text)   the result of one of the model's tool calls
    replay(output, usage)   a reply from a transcript joins the history as if it had just come in (continuing an
                            unfinished attempt, episode.py); adopt_compaction(item) likewise for a logged compaction

ResponsesConversation (default) keeps the model's working memory: every output item it returns, including
its encrypted reasoning, is sent back on the next turn (store=false, include=reasoning.encrypted_content),
as in OpenAI's ARC-AGI-3 "Provider Adapter" harness and the BALROG/glyphbox continuous agents. When the
context nears `compact_threshold` tokens, the history is compacted server-side into one encrypted
`compaction` item; the newest observation turns (up to `retained_tokens`) are kept verbatim after it.

ChatConversation (Chat Completions) sends back only the model's visible text and tool calls: its reasoning
is lost between turns. Use it only for providers without a /responses endpoint.

Both only append to the history by default, as OpenAI's ARC-AGI-3 Provider Adapter does: every screenshot stays
until compaction, so each request extends the last one and the provider's prompt cache covers it. (Editing an
earlier item, even to drop an old image, makes the Codex backend miss its cache for the whole request: measured
0% cached from the first edit on, against 70-83% append-only.) With `images_in_context` = N, images stay on the
N most recent observations only and older ones become a placeholder.
"""
from __future__ import annotations

import base64
import copy
import math
import time
import uuid
from dataclasses import dataclass

from .providers import chat_usage, responses_usage

OLD_SCREENSHOT = "[earlier screenshot omitted]"
IMAGE_TOKENS = 1500                  # estimate per 1280x720 screenshot (measured ~1,100)
COMPACTION_HEADROOM = 1024


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str


@dataclass
class ModelTurn:
    calls: list[ToolCall]
    text: str | None
    reasoning: str | None                    # readable summary, if the provider returns one
    usage: dict                              # prompt/completion/reasoning/cached tokens of this call
    model: str
    seconds: float
    output: list | dict                      # raw output items (responses) or message (chat), for the log
    compaction: dict | None = None           # set when the history was compacted before this call


def data_url(png: bytes) -> str:
    return "data:image/png;base64," + base64.b64encode(png).decode()


def estimate_tokens(item: dict) -> int:
    """Rough token count of one item (4 characters per token; images at IMAGE_TOKENS)."""
    t = item.get("type", "message")
    if t in ("reasoning", "compaction"):
        return math.ceil(len(item.get("encrypted_content") or "") / 4)
    if t == "function_call":
        return math.ceil(len(item.get("arguments") or "") / 4)
    if t == "function_call_output":
        return math.ceil(len(str(item.get("output") or "")) / 4)
    total = 0
    content = item.get("content")
    for part in content if isinstance(content, list) else [{"text": content or ""}]:
        if part.get("type") in ("input_image", "image_url"):
            total += IMAGE_TOKENS
        else:
            total += math.ceil(len(part.get("text") or "") / 4)
    return total


def _summary(items: list[dict]) -> str | None:
    texts = [s.get("text", "") for i in items if i.get("type") == "reasoning" for s in i.get("summary") or []]
    return "\n\n".join(t for t in texts if t) or None


def _strip_old_images(items: list[dict], keep: int, image_type: str) -> None:
    """Replace images in all but the `keep` most recent image-bearing user messages by a placeholder."""
    seen = 0
    for item in reversed(items):
        content = item.get("content")
        if item.get("role") != "user" or not isinstance(content, list):
            continue
        if not any(p.get("type") == image_type for p in content):
            continue
        seen += 1
        if seen > keep:
            item["content"] = [p if p.get("type") != image_type else {"type": "input_text" if image_type ==
                               "input_image" else "text", "text": OLD_SCREENSHOT} for p in content]


def retain_for_compaction(items: list[dict], budget: int) -> list[dict]:
    """Newest complete observation turns (a user message and the tool calls/results after it) within `budget`
    tokens. Reasoning, assistant text and older compactions are dropped (Codex build_v2_compacted_history)."""
    turns: list[list[dict]] = []
    for item in items:
        if item.get("role") == "user":
            turns.append([item])
        elif turns and item.get("type") in ("function_call", "function_call_output"):
            turns[-1].append(item)
    kept: list[list[dict]] = []
    for turn in reversed(turns):
        cost = sum(estimate_tokens(i) for i in turn)
        if cost > budget:
            break
        kept.append(turn)
        budget -= cost
    return [i for turn in reversed(kept) for i in turn]


def _calls_answered(items: list[dict]) -> bool:
    calls = {i["call_id"] for i in items if i.get("type") == "function_call"}
    answered = {i["call_id"] for i in items if i.get("type") == "function_call_output"}
    return calls <= answered


class ResponsesConversation:
    """`items` is the accepted history (what the next request starts with); `pending` holds the user messages
    added since the last call. Compaction runs on `items` before `pending` joins it, as in Codex."""

    def __init__(self, client, instructions: str, chat_tools: list[dict], images_in_context: int | None = None,
                 compact_threshold: int = 175_000, retained_tokens: int = 64_000, cache_key: str | None = None):
        self.client, self.instructions = client, instructions
        self.tools = [{"type": "function", "name": t["function"]["name"],
                       "description": t["function"]["description"], "parameters": t["function"]["parameters"]}
                      for t in chat_tools]
        self.images_in_context = images_in_context
        self.compact_threshold, self.retained_tokens = compact_threshold, retained_tokens
        self.cache_key = cache_key or f"ootss-{uuid.uuid4().hex}"
        self.items: list[dict] = []
        self.pending: list[dict] = []
        self.last_input = self.last_output = 0
        self.compactions = 0

    def observe(self, text: str, png: bytes) -> None:
        self.pending.append({"role": "user", "content": [{"type": "input_text", "text": text},
                                                         {"type": "input_image", "image_url": data_url(png)}]})
        if self.images_in_context is not None:
            _strip_old_images(self.items + self.pending, self.images_in_context, "input_image")

    def say(self, text: str) -> None:
        self.pending.append({"role": "user", "content": [{"type": "input_text", "text": text}]})

    def answer(self, call_id: str, text: str) -> None:
        self.items.append({"type": "function_call_output", "call_id": call_id, "output": text})

    def _should_compact(self) -> bool:
        if not self.items or not self.last_input or not _calls_answered(self.items):
            return False
        projected = sum(estimate_tokens(i) for i in self.pending)
        return self.last_input + self.last_output + projected + COMPACTION_HEADROOM >= self.compact_threshold

    def compact(self) -> dict:
        """Compact the history server-side. The result, item included, is logged (a continuation adopts it)."""
        started = time.monotonic()
        before = len(self.items)
        item, final = self.client.compact(self.instructions, self.items, self.cache_key)
        item = {k: v for k, v in item.items() if k not in ("status", "created_by")}
        self.adopt_compaction(item)
        return {"items_before": before, "items_after": len(self.items), "seconds": round(time.monotonic() - started, 1),
                "usage": responses_usage(final.get("usage")), "item": item}

    def adopt_compaction(self, item: dict) -> None:
        self.items = retain_for_compaction(self.items, self.retained_tokens) + [dict(item)]
        self.compactions += 1
        self.last_input = self.last_output = 0

    def replay(self, output: list[dict], usage: dict) -> None:
        self.items += self.pending
        self.pending = []
        self.items.extend(copy.deepcopy(output))
        self.last_input, self.last_output = usage.get("prompt_tokens") or 0, usage.get("completion_tokens") or 0

    def ask(self) -> ModelTurn:
        compaction = self.compact() if self._should_compact() else None
        self.items += self.pending
        self.pending = []
        started = time.monotonic()
        data = self.client.respond(self.instructions, self.items, self.tools, self.cache_key)
        output = [{k: v for k, v in i.items() if k != "status"} for i in data["output"]]
        self.items.extend(output)
        usage = responses_usage(data.get("usage"))
        self.last_input, self.last_output = usage["prompt_tokens"], usage["completion_tokens"]
        calls = [ToolCall(i["call_id"], i.get("name", ""), i.get("arguments", "")) for i in output
                 if i.get("type") == "function_call"]
        text = "".join(p.get("text", "") for i in output if i.get("type") == "message"
                       for p in i.get("content") or [] if p.get("type") == "output_text") or None
        return ModelTurn(calls, text, _summary(output), usage, data.get("model", ""),
                         round(time.monotonic() - started, 1), output, compaction)


class ChatConversation:
    def __init__(self, client, instructions: str, chat_tools: list[dict], images_in_context: int | None = None, **_):
        self.client, self.tools, self.images_in_context = client, chat_tools, images_in_context
        self.messages: list[dict] = [{"role": "system", "content": instructions}]
        self.compactions = 0

    def observe(self, text: str, png: bytes) -> None:
        self.messages.append({"role": "user", "content": [{"type": "text", "text": text},
                                                          {"type": "image_url", "image_url": {"url": data_url(png)}}]})
        if self.images_in_context is not None:
            _strip_old_images(self.messages, self.images_in_context, "image_url")

    def say(self, text: str) -> None:
        self.messages.append({"role": "user", "content": text})

    def answer(self, call_id: str, text: str) -> None:
        self.messages.append({"role": "tool", "tool_call_id": call_id, "content": text})

    def _join(self, message: dict) -> list[dict]:
        raw_calls = message.get("tool_calls") or []
        sent_back = {"role": "assistant", "content": message.get("content")}   # reasoning is not sent back
        if raw_calls:
            sent_back["tool_calls"] = copy.deepcopy(raw_calls)
        self.messages.append(sent_back)
        return raw_calls

    def replay(self, output: dict, usage: dict) -> None:
        self._join(output)

    def ask(self) -> ModelTurn:
        started = time.monotonic()
        data = self.client.complete(self.messages, self.tools)
        message = data["choices"][0].get("message") or {}
        raw_calls = self._join(message)
        calls = [ToolCall(c.get("id", ""), (c.get("function") or {}).get("name", ""),
                          (c.get("function") or {}).get("arguments", "")) for c in raw_calls]
        reasoning = next((message[k] for k in ("reasoning_content", "reasoning")
                          if isinstance(message.get(k), str) and message[k].strip()), None)
        return ModelTurn(calls, message.get("content"), reasoning, chat_usage(data.get("usage")), data.get("model", ""),
                         round(time.monotonic() - started, 1), message)


def make_conversation(client, instructions: str, chat_tools: list[dict], images_in_context: int | None,
                      compact_threshold: int, retained_tokens: int):
    cls = ResponsesConversation if client.api == "responses" else ChatConversation
    return cls(client, instructions, chat_tools, images_in_context=images_in_context,
               compact_threshold=compact_threshold, retained_tokens=retained_tokens)


def loggable(output) -> list | dict:
    """Output items for the transcript: image data replaced by a marker (frames are saved as files)."""
    def clean(v):
        if isinstance(v, dict):
            return {k: ("<image>" if k == "image_url" and isinstance(v[k], str) and v[k].startswith("data:")
                        else clean(x)) for k, x in v.items()}
        if isinstance(v, list):
            return [clean(x) for x in v]
        return v
    return clean(output)
