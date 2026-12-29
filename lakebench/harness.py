from __future__ import annotations

import base64
from dataclasses import dataclass

from .core import Action, request_messages
from .reasoning import retained_observation
from .sinking_star_adapter import SYSTEM_PROMPT as SINKING_STAR_SYSTEM, FIRST_MESSAGE as SINKING_STAR_FIRST, AFTER_ACTIONS as SINKING_STAR_AFTER


# --------------------------------------------------------------------------- #
# Context passed to every harness each decision
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class HarnessContext:
    """Everything a harness may condition on for one decision."""

    png: bytes
    crop: dict                     # {"x","y","width","height"} of the game crop
    history: tuple                 # recent_actions entries (already windowed)
    memory: str                    # model's evolving memory string (notes cond.)
    condition: str                 # "notes" | "history"
    action_budget: dict | None     # {"actions_used","actions_remaining"} or None
    last_action_error: dict | None
    step: int = 0                  # 0-based returned-decision index

    def crop_dict(self):
        return {"x": self.crop["x"], "y": self.crop["y"],
                "width": self.crop["width"], "height": self.crop["height"]}


# --------------------------------------------------------------------------- #
# Harness base
# --------------------------------------------------------------------------- #
class Harness:
    """Base class; subclasses override ``build_messages`` and/or ``postprocess``."""

    name = "harness"
    priority = "P3"
    source = ""
    port_cost = "prompt"

    def build_messages(self, ctx: HarnessContext):
        raise NotImplementedError

    def postprocess(self, action: Action, ctx: HarnessContext) -> Action:
        return action

    def meta(self):
        return {"name": self.name, "priority": self.priority, "source": self.source,
                "port_cost": self.port_cost}


# --------------------------------------------------------------------------- #
# Stateless (must equal core.request_messages)
# --------------------------------------------------------------------------- #
class StatelessHarness(Harness):
    name = "stateless"
    priority = "P0"
    port_cost = "prompt"
    source = "LakeBench runner"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        return request_messages(ctx.png, ctx.crop_dict(), list(ctx.history), ctx.memory,
                                ctx.condition, ctx.action_budget, ctx.last_action_error,
                                explicit_action_schema=self.explicit_action_schema)


class Paradigm3Harness(Harness):
    """Upstream Sinking Star conversation with a browser-game control adapter."""

    name = "paradigm3"
    priority = "P0"
    port_cost = "upstream-conversation"
    source = "Paradigm 3 Institute Sinking Star, pinned commit 01f66eb"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        text = SINKING_STAR_FIRST if ctx.step == 0 else SINKING_STAR_AFTER
        return [{"role": "system", "content": SINKING_STAR_SYSTEM},
                {"role": "user", "content": [
                    {"type": "input_text", "text": text},
                    {"type": "input_image", "image_url": "data:image/png;base64," + base64.b64encode(ctx.png).decode()}]}]


class RetainAllHistoryHarness(Harness):
    """Earlier LakeBench retained arm, recorded under the old ID `paradigm3`.

    The runner pairs this prompt with ``core.decide_retained`` and
    ``reasoning.RetainedConversation``. The system prompt matches stateless;
    prior turns replace the rolling recent-action window and text note.
    """

    name = "retain_all_history"
    priority = "P0"
    port_cost = "loop"
    source = "LakeBench retained-history implementation (formerly paradigm3)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        # Turn 1 of the retained loop. The system string is derived through
        # request_messages so it matches stateless exactly (including the efficiency
        # text when a budget is shown); the observation is
        # reasoning.retained_observation, which carries the screenshot and budget but
        # no rolling history window or notes -- those are what the retained history
        # replaces. Later turns append to this pair inside
        # reasoning.RetainedConversation rather than rebuilding it.
        messages = request_messages(
            ctx.png, ctx.crop_dict(), [], "", ctx.condition,
            action_budget={} if ctx.action_budget is not None else None,
            explicit_action_schema=self.explicit_action_schema)
        return [{"role": "system", "content": messages[0]["content"]},
                retained_observation(ctx.png, ctx.crop_dict(), ctx.action_budget, ctx.last_action_error)]

    def instructions(self, ctx):
        """The system prompt a RetainedConversation is seeded with."""
        return self.build_messages(ctx)[0]["content"]


# Only these three are selectable for new episodes. Historical run IDs remain
# unchanged in preserved evidence and are mapped in the provenance report.
REGISTRY = {
    "stateless": StatelessHarness,
    "paradigm3": Paradigm3Harness,
    "retain_all_history": RetainAllHistoryHarness,
}
PRIORITY = list(REGISTRY)
PERFORMANCE = list(REGISTRY)
CONTROLS = []


def build(name, **kwargs):
    if name not in REGISTRY:
        raise KeyError(f"Unknown harness {name!r}; known: {', '.join(PRIORITY)}")
    return REGISTRY[name](**kwargs)


def describe():
    return [REGISTRY[name]().meta() for name in PRIORITY]
