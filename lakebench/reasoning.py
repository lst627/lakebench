"""Retained-reasoning memory for a rollout (opt-in ``--memory retained``).

The default rollout is *stateless*: every turn rebuilds one request from a system
message, the current screenshot, a short window of recent actions and a
model-written note. Nothing the model "thinks" survives to the next turn.

This module implements the alternative used by Paradigm 3's Sinking Star harness
and OpenAI's ARC-AGI-3 provider adapter: one running conversation per episode in
which every reply the model returns -- including its encrypted reasoning -- is
sent back on the next turn (``store=false``,
``include=["reasoning.encrypted_content"]``). The model then keeps its own plans
and partial conclusions across turns the way a human player does.

The class here is pure: it only orders input items, so it is unit-testable
offline. Provider capability is the caller's concern. A route that ignores or
rejects ``include`` must be validated before a paid run rather than silently
scored as "retained".

A conversation can be serialised to a checkpoint (``to_state`` / ``from_state``)
so a long episode survives an aborted request. Screenshots are stored by
reference (the step's ``*-before.png``), never as base64 inside the checkpoint,
so the checkpoint stays small and every image is hash-verifiable where it lives.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import base64
import hashlib
import json

OBSERVATION_PLACEHOLDER = "[earlier screenshot omitted]"
IMAGE_TOKENS = 1100          # one 800x480 crop, estimated
CHARS_PER_TOKEN = 4


def _as_dict(item):
    if isinstance(item, dict):
        return item
    if hasattr(item, "model_dump"):
        return item.model_dump(exclude_none=True)
    return dict(item)


def _canonical_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      ensure_ascii=False, default=str).encode('utf-8')


def sent_input_sha256(items) -> str:
    """Digest the exact ordered Python input objects passed to the client."""
    return hashlib.sha256(_canonical_bytes(items)).hexdigest()


def request_manifest(conversation, sent, current_ref, image_loader):
    """Audit an ordered retained request without copying images or output text.

    Each live image is checked against its immutable saved PNG reference before
    a paid request. The full-list digest covers the raw request objects, while
    the manifest itself contains only hashes, types, and source references.
    """
    if len(sent) != len(conversation.base) + 2:
        raise ValueError('Retained request length differs from conversation state')
    entries = []
    observation_index = 0
    for index, item in enumerate(sent):
        entry = {'index': index, 'role': item.get('role'), 'type': item.get('type'),
                 'sha256': hashlib.sha256(_canonical_bytes(item)).hexdigest()}
        if isinstance(item.get('id'), str):
            entry['item_id'] = item['id']
        parts = item.get('content')
        if isinstance(parts, str):
            entry['content_sha256'] = hashlib.sha256(parts.encode('utf-8')).hexdigest()
        elif isinstance(parts, list):
            described = []
            is_observation = _is_observation(item)
            ref = None
            if is_observation:
                ref = (current_ref if index == len(sent) - 1 else
                       conversation.obs_refs[observation_index])
                observation_index += 1
            for part in parts:
                kind = part.get('type')
                detail = {'type': kind}
                if kind == 'input_image':
                    if ref is None or not part.get('image_url', '').startswith('data:image/png;base64,'):
                        raise ValueError('Live retained image lacks a saved PNG reference')
                    png = base64.b64decode(part['image_url'].split(',', 1)[1], validate=True)
                    digest = hashlib.sha256(png).hexdigest()
                    if hashlib.sha256(image_loader(ref)).hexdigest() != digest:
                        raise ValueError('Retained image differs from its saved PNG reference')
                    detail.update(image=ref, image_sha256=digest, detail=part.get('detail'))
                else:
                    detail['sha256'] = hashlib.sha256(_canonical_bytes(part)).hexdigest()
                described.append(detail)
            entry['parts'] = described
        entries.append(entry)
    return {'schema_version': 1, 'sent_input_sha256': sent_input_sha256(sent),
            'input_items': len(sent), 'items': entries}


def verify_request_manifest_images(manifest, image_loader):
    """Fail closed if any image named by a saved request has changed or vanished."""
    if manifest.get('schema_version') != 1 or manifest.get('input_items') != len(manifest.get('items', [])):
        raise ValueError('Invalid retained request manifest')
    for index, item in enumerate(manifest['items']):
        if item.get('index') != index:
            raise ValueError('Retained request manifest item order changed')
        for part in item.get('parts', []):
            if part.get('type') != 'input_image':
                continue
            ref, expected = part.get('image'), part.get('image_sha256')
            if not isinstance(expected, str) or len(expected) != 64:
                raise ValueError('Retained request manifest lacks image SHA-256')
            if hashlib.sha256(image_loader(ref)).hexdigest() != expected:
                raise ValueError('Retained request image differs from its manifest')


def _is_observation(item) -> bool:
    """A retained turn's observation.

    Recognised by its screenshot *or* by the placeholder left behind when that
    screenshot was trimmed, so an observation keeps its identity (and its slot in
    ``obs_refs``) for the life of the episode.
    """
    if not (isinstance(item, dict) and item.get("role") == "user"
            and isinstance(item.get("content"), list)):
        return False
    return any(part.get("type") == "input_image" or part.get("text") == OBSERVATION_PLACEHOLDER
               for part in item["content"])


def _item_tokens(item) -> int:
    if not isinstance(item, dict):
        return 0
    content = item.get("content")
    if isinstance(content, list):
        total = 0
        for part in content:
            if part.get("type") == "input_image":
                total += IMAGE_TOKENS
            else:
                total += max(1, len(json.dumps(part, default=str)) // CHARS_PER_TOKEN)
        return total
    return max(1, len(json.dumps(item, default=str)) // CHARS_PER_TOKEN)


def estimate_tokens(items) -> int:
    """Rough size of an input-item list: 4 characters per token, every image at IMAGE_TOKENS."""
    return sum(_item_tokens(item) for item in items)


def _strip_image(item) -> bool:
    """Replace the images of one observation with a text placeholder. True if anything changed."""
    changed = False
    for part in item.get("content", []):
        if part.get("type") == "input_image":
            part.clear()
            part.update({"type": "input_text", "text": OBSERVATION_PLACEHOLDER})
            changed = True
    return changed


def retained_observation(png, crop, action_budget=None, last_action_error=None):
    """The user message for a retained-reasoning turn: the screenshot plus only what the
    provider cannot already know from the retained history.

    Deliberately omits the rolling ``recent_actions`` window and ``persistent_notes`` used
    by the stateless prompt: in this condition the model keeps its own record, and resending
    a window of the same actions would double-count the episode in its context.
    """
    import base64
    state = {"screenshot_width": crop["width"], "screenshot_height": crop["height"]}
    if action_budget is not None:
        state.update(action_budget)
    if last_action_error is not None:
        state["last_action_error"] = last_action_error
    return {"role": "user", "content": [
        {"type": "input_text", "text": json.dumps(state)},
        {"type": "input_image", "image_url": "data:image/png;base64," + base64.b64encode(png).decode(),
         "detail": "high"}]}


CHECKPOINT_SCHEMA_VERSION = 1


def _observation_state_text(item) -> str:
    """The JSON state string carried by an observation's input_text part."""
    for part in item.get("content", []):
        if part.get("type") == "input_text":
            return part["text"]
    raise ValueError("observation item has no input_text part")


def _has_image(item) -> bool:
    return any(part.get("type") == "input_image" for part in item.get("content", []))


def _observation_message(state_text: str, png: bytes | None):
    """Rebuild one observation. ``png=None`` yields the placeholder (trimmed) form."""
    parts = [{"type": "input_text", "text": state_text}]
    if png is None:
        parts.append({"type": "input_text", "text": OBSERVATION_PLACEHOLDER})
    else:
        import base64
        parts.append({"type": "input_image",
                      "image_url": "data:image/png;base64," + base64.b64encode(png).decode(),
                      "detail": "high"})
    return {"role": "user", "content": parts}


@dataclass
class RetainedConversation:
    """The input-item history for one episode. ``base`` holds committed items only.

    ``turn_input`` never mutates state, so a retried request (a returned
    infrastructure failure) resends exactly the same input it would have sent
    the first time.
    """

    instructions: str
    image_keep: int | None = None      # keep images on the newest N observations; None keeps all
    base: list = field(default_factory=list)
    turns: int = 0
    trimmed_images: int = 0
    # Parallel to the observation items in ``base`` (same order): each entry is a
    # {"run", "file"} image reference, or None once that screenshot was trimmed.
    obs_refs: list = field(default_factory=list)

    def turn_input(self, observation: dict) -> list:
        """The full input for the current turn: system, every committed item, then the new observation."""
        return [{"role": "system", "content": self.instructions}, *self.base, observation]

    def commit(self, observation: dict, output_items=None, ref=None) -> None:
        """Accept one completed turn: keep the observation and the model's own output items.

        ``ref`` is the ``{"run", "file"}`` reference for this observation's screenshot,
        used only for checkpointing; it never enters the request sent to the model.
        """
        self.base.append(observation)
        self.obs_refs.append(ref)
        for item in output_items or []:
            self.base.append(_as_dict(item))
        self.turns += 1

    def enforce_image_limit(self) -> int:
        """Drop images older than the newest ``image_keep`` observations. Returns how many were trimmed."""
        if self.image_keep is None:
            return 0
        positions = [i for i, item in enumerate(self.base) if _is_observation(item)]
        trimmed = 0
        keep = max(0, len(positions) - self.image_keep)
        for ordinal, i in enumerate(positions[:keep]):
            if _strip_image(self.base[i]):
                trimmed += 1
                if ordinal < len(self.obs_refs):
                    self.obs_refs[ordinal] = None
        self.trimmed_images += trimmed
        return trimmed

    def size_hint(self) -> int:
        """Estimated tokens of the next request's input."""
        return estimate_tokens([{"role": "system", "content": self.instructions}, *self.base])

    # -- checkpointing ------------------------------------------------------ #
    def to_state(self) -> dict:
        """JSON-safe snapshot of the conversation.

        Screenshots are stored by reference (``{"run", "file"}``), never as base64:
        the reference names the run folder that produced the frame, so a
        conversation resumed across several runs still resolves every image and
        every frame stays hash-verifiable where it lives.
        """
        items = []
        ordinal = 0
        for item in self.base:
            item = _as_dict(item)
            if _is_observation(item):
                entry = {"kind": "observation", "state": _observation_state_text(item)}
                if _has_image(item):
                    ref = self.obs_refs[ordinal] if ordinal < len(self.obs_refs) else None
                    if ref is None:
                        raise ValueError("a live observation needs an image reference")
                    entry["image"] = ref
                items.append(entry)
                ordinal += 1
            else:
                items.append({"kind": "item", "item": item})
        return {"schema_version": CHECKPOINT_SCHEMA_VERSION,
                "instructions": self.instructions, "image_keep": self.image_keep,
                "turns": self.turns, "trimmed_images": self.trimmed_images, "items": items}

    @classmethod
    def from_state(cls, state: dict, image_loader):
        """Rebuild a conversation from ``to_state`` output.

        ``image_loader(ref)`` takes an ``{"run", "file"}`` reference and returns
        the PNG bytes, raising if the referenced frame is missing.
        """
        if state.get("schema_version") != CHECKPOINT_SCHEMA_VERSION:
            raise ValueError(f"Unsupported retained-conversation checkpoint "
                             f"schema {state.get('schema_version')!r}")
        conv = cls(instructions=state["instructions"], image_keep=state.get("image_keep"))
        conv.turns = state.get("turns", 0)
        conv.trimmed_images = state.get("trimmed_images", 0)
        for entry in state["items"]:
            if entry["kind"] == "observation":
                ref = entry.get("image")
                png = image_loader(ref) if ref else None
                conv.base.append(_observation_message(entry["state"], png))
                conv.obs_refs.append(ref)
            else:
                conv.base.append(entry["item"])
        return conv

    def observation_count(self) -> int:
        return sum(1 for item in self.base if _is_observation(item))
