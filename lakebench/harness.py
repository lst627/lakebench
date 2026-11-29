"""Unified harness interface for LakeBench.

A *harness* is the scaffold around a fixed model: it decides what the model
sees each turn (observation framing, memory representation, reflection
scaffolds) and, optionally, how its raw action is post-processed before
execution. Model choice and harness choice are orthogonal -- the runner selects
both by name, so any harness can run against any model.

This module is import-only: it performs no network or browser work, so every
harness can be unit-tested and price-estimated offline. Paid execution stays
gated in ``config.create_client``.

Design contract
---------------
* ``build_messages(ctx)`` is a pure function returning the OpenAI-style message
  list for one decision. It must not mutate ``ctx``.
* ``postprocess(action, ctx)`` returns an ``Action`` (default identity). Only
  harnesses that correct grounding override it.
* ``baseline`` MUST reproduce ``core.request_messages`` exactly, so the frozen
  protocol contract and every existing run remain valid.
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import base64
import json

from .core import Action, EFFICIENCY_INSTRUCTION, SYSTEM, explicit_action_instruction, request_messages
from .reasoning import RetainedConversation, _is_observation, retained_observation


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
    unsolved: tuple = ()           # harness-maintained subgoal list
    long_term_summary: str = ""    # tiered-memory rolling summary (H7/H18)
    state_tree_path: tuple = ()    # ordered (summary, status) nodes (H18)
    skills: tuple = ()             # curated reusable procedures (H8/H9)
    verified_facts: tuple = ()     # externally-confirmed facts (H19)
    notes_flag: bool = True        # whether the notes channel is active
    # Composable module switches (H11) and interface labels (H2).
    modules: dict = field(default_factory=dict)
    interface: str = "pixel"       # "pixel" (default) or "element-id" (H2)

    def crop_dict(self):
        return {"x": self.crop["x"], "y": self.crop["y"],
                "width": self.crop["width"], "height": self.crop["height"]}


def _state(ctx: HarnessContext, extra=None):
    """Base JSON state block shared by every harness."""
    state = {"screenshot_width": ctx.crop["width"], "screenshot_height": ctx.crop["height"],
             "recent_actions": list(ctx.history)}
    if ctx.notes_flag:
        state["persistent_notes"] = ctx.memory
    if ctx.action_budget is not None:
        state.update(ctx.action_budget)
    if ctx.last_action_error is not None:
        state["last_action_error"] = ctx.last_action_error
    if extra:
        state.update(extra)
    return state


def _messages(system, state, png):
    return [{"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "input_text", "text": json.dumps(state)},
                {"type": "input_image",
                 "image_url": "data:image/png;base64," + base64.b64encode(png).decode(),
                 "detail": "high"}]}]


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
# Baseline (must equal core.request_messages)
# --------------------------------------------------------------------------- #
class BaselineHarness(Harness):
    name = "baseline"
    priority = "baseline"
    port_cost = "prompt"
    source = "LakeBench runner"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        return request_messages(ctx.png, ctx.crop_dict(), list(ctx.history), ctx.memory,
                                ctx.condition, ctx.action_budget, ctx.last_action_error,
                                explicit_action_schema=self.explicit_action_schema)


# --------------------------------------------------------------------------- #
# H7 -- Claude Plays Pokemon: two separable factors
# --------------------------------------------------------------------------- #
H7_SYSTEM = SYSTEM + (
    "\nMaintain two memory tiers. In memory, write exactly two labelled lines:\n"
    "LONG-TERM: stable facts established so far (areas visited, items held, locks and "
    "their keys, confirmed failed attempts). Carry these forward and keep them compact.\n"
    "SHORT-TERM: what changed in the last few turns and the next step you intend.\n"
    "Do not repeat raw turn lists in memory; summarise. The recent_actions field already "
    "shows the last few turns verbatim."
)


class ShortHistoryHarness(Harness):
    """Factor 1 of H7: a shorter recent-turn window (control for history length).

    Prompt is baseline; only the number of recent turns shown changes. This
    isolates 'fewer raw turns' from 'long-term summary'.
    """

    name = "short_history"
    priority = "P1"
    port_cost = "loop"
    source = "Claude Plays Pokemon (history-window factor)"

    def __init__(self, explicit_action_schema=True, history_window=6):
        self.explicit_action_schema = explicit_action_schema
        self.history_window = history_window
        self._baseline = BaselineHarness(explicit_action_schema)

    def build_messages(self, ctx):
        windowed = tuple(list(ctx.history)[-self.history_window:]) if self.history_window else ()
        return self._baseline.build_messages(replace(ctx, history=windowed))


class TieredMemoryHarness(Harness):
    """Factor 2 of H7: explicit long-term running summary, baseline history window."""

    name = "cpk_tiered"
    priority = "P0"
    port_cost = "loop"
    source = "Claude Plays Pokemon (tiered-memory factor)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = H7_SYSTEM
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        return _messages(system, _state(ctx), ctx.png)


# --------------------------------------------------------------------------- #
# H1 -- EscapeAgent: Foresight + Reflection
# --------------------------------------------------------------------------- #
H1_SYSTEM = SYSTEM + (
    "\nBefore acting, do two explicit things and record them in memory:\n"
    "REFLECTION: list any subgoals still unsolved and the evidence that they are open "
    "(a locked door with no key, a code with no source, an item with no use yet).\n"
    "FORESIGHT: propose at least one unconventional use for an item you hold or a "
    "non-obvious combination of clues, even if it seems unlikely, and say when you would "
    "try it. Prefer testing an untried hypothesis over repeating a failed action.\n"
    "memory must contain the labelled sections GOAL, UNSOLVED, FORESIGHT, where UNSOLVED lists open subgoals separated by \";\". "
)


class EscapeAgentHarness(Harness):
    """H1: Foresight (novel tool use) + Reflection (unsolved-task tracking)."""

    name = "escapeagent"
    priority = "P0"
    port_cost = "prompt"
    source = "EscapeBench / EscapeAgent (ACL 2025)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = H1_SYSTEM
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        ctx = derive_context_fields(ctx)
        extra = {}
        if ctx.unsolved:
            extra["open_subgoals"] = list(ctx.unsolved)
        return _messages(system, _state(ctx, extra), ctx.png)


# --------------------------------------------------------------------------- #
# H18 -- MAGE: memory as execution-state tree
# --------------------------------------------------------------------------- #
H18_SYSTEM = SYSTEM + (
    "\nYour work is organised as a state tree. Each completed subgoal becomes one node; "
    "the active path is the chain of nodes that led to the present screen. Use memory to "
    "hold: ACTIVE PATH (ordered subgoal summaries), CURRENT NODE (the subgoal you are on "
    "and what would mark it complete), and BRANCHES TO RETRY (dead ends you abandoned, with "
    "the reason). Put the path on a line \"TREE: summary [status] > summary [status]\". "
    "When a subgoal is abandoned, compress it to one line and start a new branch rather "
    "than re-exploring it identically."
)


class MageStateTreeHarness(Harness):
    """H18: hierarchical state tree (Grow/Compress/Maintain/Revise)."""

    name = "mage_tree"
    priority = "P0"
    port_cost = "full"
    source = "MAGE (Microsoft Research)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = H18_SYSTEM
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        ctx = derive_context_fields(ctx)
        extra = {}
        if ctx.state_tree_path:
            extra["active_path"] = [{"summary": s, "status": st} for s, st in ctx.state_tree_path]
        return _messages(system, _state(ctx, extra), ctx.png)


# --------------------------------------------------------------------------- #
# H8 -- Cradle: modular scaffold
# --------------------------------------------------------------------------- #
H8_SYSTEM = SYSTEM + (
    "\nFollow six internal stages every turn and reflect them concisely in memory:\n"
    "1 INFORMATION GATHERING: what is newly visible this turn.\n"
    "2 SELF-REFLECTION: what your last action achieved or failed.\n"
    "3 TASK INFERENCE: the single most useful subgoal right now, and why.\n"
    "4 SKILL CURATION: reuse a known procedure if one fits, else note a new one that worked.\n"
    "5 ACTION PLANNING: the concrete next click/drag/key and its expected effect.\n"
    "6 MEMORY: update LONG-TERM facts; record any reusable procedure on a SKILL: line. "
    "Prefer a curated reusable procedure over ad-hoc clicks."
)


class CradleHarness(Harness):
    """H8: modular Information->Reflection->Inference->Skill->Planning->Memory."""

    name = "cradle"
    priority = "P1"
    port_cost = "full"
    source = "Cradle (ICML 2025)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = H8_SYSTEM
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        ctx = derive_context_fields(ctx)
        extra = {}
        if ctx.skills:
            extra["curated_skills"] = list(ctx.skills)
        return _messages(system, _state(ctx, extra), ctx.png)


# --------------------------------------------------------------------------- #
# H19 -- LongHorizon-Harness: externalized verified task state
# --------------------------------------------------------------------------- #
H19_SYSTEM = SYSTEM + (
    "\nKeep an external task state in memory that contains ONLY facts you have confirmed "
    "from the screenshot, not guesses. Use two labelled sections:\n"
    "VERIFIED: facts confirmed by an observed effect (an item appeared, a door opened, a "
    "code was accepted). One line each.\n"
    "OPEN: things you still need to confirm, phrased as a question.\n"
    "List each verified fact on its own \"FACT: ...\" line. Never write a fact into VERIFIED "
    "unless the screen showed the effect. Correct a wrong fact by removing it, not by "
    "stacking a contradiction."
)


class LongHorizonHarness(Harness):
    """H19: task state updated only with independently verified facts."""

    name = "longhorizon"
    priority = "P1"
    port_cost = "loop"
    source = "LongHorizon-Harness (2026)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = H19_SYSTEM
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        ctx = derive_context_fields(ctx)
        extra = {}
        if ctx.verified_facts:
            extra["confirmed_facts"] = list(ctx.verified_facts)
        return _messages(system, _state(ctx, extra), ctx.png)


# --------------------------------------------------------------------------- #
# Deterministic grounding correction (makes H13 a real mechanism, not a stub)
# --------------------------------------------------------------------------- #
def snap_to_history(action, ctx, tolerance=24):
    """Snap a click to the nearest previously-successful click in the same region.

    A lightweight, model-free stand-in for template/OCR correction: if the model
    clicks within ``tolerance`` px of a location whose last attempt changed the
    image, reuse that exact coordinate (a known-good target). Returns a new Action.
    """
    if action.kind not in ("click", "drag") or action.x is None:
        return action
    best = None
    for entry in ctx.history:
        prior = entry.get("action") or {}
        if prior.get("kind") != "click" or prior.get("x") is None:
            continue
        if not entry.get("image_changed"):
            continue
        dx, dy = prior["x"] - action.x, prior["y"] - action.y
        if dx * dx + dy * dy <= tolerance * tolerance:
            best = (prior["x"], prior["y"])
    if best is None:
        return action
    return action.model_copy(update={"x": best[0], "y": best[1]})


class LMGameModulesControl(Harness):
    """H11 isolation: a single lmgame module toggled on top of baseline."""

    name = "lmgame_module"
    priority = "P1"
    port_cost = "loop"
    source = "lmgame-Bench (single-module factor)"

    def __init__(self, module="memory", explicit_action_schema=True):
        if module not in {"perception", "memory", "reasoning"}:
            raise ValueError("Unknown lmgame module")
        self.module = module
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        return LMGameHarness(
            perception=self.module == "perception", memory=self.module == "memory",
            reasoning=self.module == "reasoning", explicit_action_schema=self.explicit_action_schema,
        ).build_messages(ctx)



# --------------------------------------------------------------------------- #
# H16-adjacent -- action verification (grounding correction)
# --------------------------------------------------------------------------- #
class ActionVerificationHarness(Harness):
    """H13: correct clicks via template-match/OCR before execution.

    Prompt is the baseline. ``postprocess`` is a hook: when an optional
    ``corrector`` (callable ``(action, ctx) -> Action``) is supplied -- e.g. an
    OpenCV template/OCR snap-to-feature routine -- it runs before execution.
    Default is identity, so this harness is offline-safe.
    """

    name = "action_verify"
    priority = "P1"
    port_cost = "loop"
    source = "GameCLI-Agent (community)"

    def __init__(self, corrector=snap_to_history, explicit_action_schema=True):
        self.corrector = corrector
        self._baseline = BaselineHarness(explicit_action_schema)

    def build_messages(self, ctx):
        return self._baseline.build_messages(ctx)

    def postprocess(self, action, ctx):
        if self.corrector is None:
            return action
        return self.corrector(action, ctx)


# --------------------------------------------------------------------------- #
# H2 -- VisEscape: hypothesize -> test, element-id interface
# --------------------------------------------------------------------------- #
H2_SYSTEM = SYSTEM + (
    "\nWork in hypothesize-then-test cycles. In memory keep:\n"
    "HYPOTHESIS: one concrete, falsifiable idea (e.g. 'the polygon clue matches the number "
    "of sides of the door pattern').\n"
    "TEST: the single action that would confirm or refute it, and the expected result.\n"
    "After the action, state whether the hypothesis was confirmed. Track a step budget: "
    "prefer the cheapest test that most reduces uncertainty."
)


class VisEscapeHarness(Harness):
    """H2: hypothesize->test loop; optional element-id interface label."""

    name = "visescape"
    priority = "P1"
    port_cost = "loop"
    source = "VisEscape (EMNLP 2025)"

    def __init__(self, explicit_action_schema=True, interface="pixel"):
        self.explicit_action_schema = explicit_action_schema
        self.interface = interface

    def build_messages(self, ctx):
        system = H2_SYSTEM
        if self.interface == "element-id":
            system += ("\nFor this condition, address targets by element id from "
                       "available_elements; still emit the required pixel coordinates.")
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        extra = {}
        if self.interface == "element-id":
            extra["available_elements"] = _elements_from_history(ctx)
        return _messages(system, _state(ctx, extra), ctx.png)


def _elements_from_history(ctx):
    """Deterministic element ids for already-visited crops (no vision dependency)."""
    seen = {}
    for entry in ctx.history:
        act = entry.get("action") or {}
        if act.get("kind") == "click" and act.get("x") is not None:
            key = (act["x"] // 40, act["y"] // 40)
            seen.setdefault(key, {"id": f"e{len(seen)+1}", "x": act["x"], "y": act["y"]})
    return list(seen.values())


# --------------------------------------------------------------------------- #
# H11 -- lmgame-Bench: composable perception/memory/reasoning modules
# --------------------------------------------------------------------------- #
class LMGameHarness(Harness):
    """H11: toggleable perception/memory/reasoning modules over baseline framing."""

    name = "lmgame"
    priority = "P1"
    port_cost = "loop"
    source = "lmgame-Bench (ICLR 2026)"

    def __init__(self, perception=False, memory=True, reasoning=False, explicit_action_schema=True):
        self.perception, self.memory, self.reasoning = perception, memory, reasoning
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = SYSTEM
        if self.perception:
            system += ("\nPERCEPTION: before acting, enumerate the distinct interactive "
                       "objects you can see and their screen regions.")
        if self.memory and ctx.condition == "notes":
            system += ("\nMEMORY: keep concise clue, inventory, location and failed-attempt "
                       "notes in memory.")
        else:
            system += "\nSet memory to an empty string."
        if self.reasoning:
            system += ("\nREASONING: briefly state the plan and the expected effect of the "
                       "action before choosing it.")
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        ctx = replace(ctx, notes_flag=bool(self.memory))
        return _messages(system, _state(ctx), ctx.png)


# --------------------------------------------------------------------------- #
# Isolation controls -- decompose confounded harnesses into single factors
# --------------------------------------------------------------------------- #
class PromptOnlyControl(Harness):
    """Applies only extra instructions on top of the baseline prompt.

    Used to attribute a harness's effect to prompting versus its mechanism. The
    section text is configurable so a companion mechanism harness can share it.
    """

    name = "prompt_only"
    priority = "P1"
    port_cost = "prompt"
    source = "isolation control"

    def __init__(self, instruction="", explicit_action_schema=True):
        self.instruction = instruction
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = SYSTEM + ("\n" + self.instruction if self.instruction else "")
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        return _messages(system, _state(ctx), ctx.png)


class VisEscapeElementFromPixelHarness(Harness):
    """Isolation control for H2: element-id state deri(ved from pixel history only.

    Prompt is baseline (no hypothesize/test instructions) so the only difference
    from baseline is the added ``available_elements`` block.
    """

    name = "visescape_elements_only"
    priority = "P1"
    port_cost = "loop"
    source = "VisEscape (element-id factor)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema
        self._baseline = BaselineHarness(explicit_action_schema)

    def build_messages(self, ctx):
        messages = self._baseline.build_messages(ctx)
        state = json.loads(messages[1]["content"][0]["text"])
        state["available_elements"] = _elements_from_history(ctx)
        messages[1]["content"][0]["text"] = json.dumps(state)
        return messages


class VisEscapeHypothesisHarness(Harness):
    """Isolation control for H2: hypothesize/test prompt only, pixel interface."""

    name = "visescape_hypothesis_only"
    priority = "P1"
    port_cost = "prompt"
    source = "VisEscape (hypothesize/test factor)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        system = H2_SYSTEM
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        return _messages(system, _state(ctx), ctx.png)


# --------------------------------------------------------------------------- #
# Stacked "SOTA-candidate" harness: union of the strongest measured mechanisms.
# This is the performance arm -- what is the best score achievable? Attribution
# is deliberately NOT the goal here; use the single-feature harnesses for that.
# --------------------------------------------------------------------------- #
STACKED_SYSTEM = SYSTEM + (
    "\nMaintain a structured memory with these labelled sections:\n"
    "GOAL: the current objective.\n"
    "UNSOLVED: open subgoals, separated by ';' (locks with no key, codes with no source).\n"
    "TREE: the active path of completed subgoals as 'summary [status] > summary [status]'.\n"
    "SKILL: any reusable procedure that worked, one per line.\n"
    "FACT: facts confirmed by an observed effect, one per line.\n"
    "REFLECTION: what your last action achieved or failed.\n"
    "FORESIGHT: one unconventional idea worth testing next, and when to try it.\n"
    "Keep each section concise; prefer testing an untried hypothesis over repeating a "
    "failed action."
)


class StackedHarness(Harness):
    """Union of tiered memory + reflection/foresight + state tree + skills + verified facts."""

    name = "stacked"
    priority = "P0"
    port_cost = "full"
    source = "composed (CPK + EscapeAgent + MAGE + Cradle + LongHorizon)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        ctx = derive_context_fields(ctx)
        system = STACKED_SYSTEM
        if self.explicit_action_schema:
            system = explicit_action_instruction(system)
        extra = {
            "open_subgoals": list(ctx.unsolved),
            "active_path": [{"summary": s, "status": st} for s, st in ctx.state_tree_path],
            "curated_skills": list(ctx.skills),
            "confirmed_facts": list(ctx.verified_facts),
        }
        return _messages(system, _state(ctx, extra), ctx.png)


# --------------------------------------------------------------------------- #
# Paradigm 3 -- retained-reasoning loop (external post, 2026-11-16)
# --------------------------------------------------------------------------- #
class Paradigm3Harness(Harness):
    """One running conversation per episode; every reply, encrypted reasoning included, is resent.

    Ported from Paradigm 3's Order of the Sinking Star harness (and OpenAI's ARC-AGI-3
    provider adapter). This is a *loop* port, not a prompt port: its mechanism is
    cross-turn state, which the per-turn ``build_messages`` contract cannot express
    alone. ``build_messages`` therefore fixes the one thing that must stay stable --
    the system prompt, byte-identical to baseline -- and the runner pairs it with
    ``core.decide_retained`` and a ``reasoning.RetainedConversation``. The per-turn
    observation is ``reasoning.retained_observation``: the screenshot plus what the
    provider cannot already know from the retained history, so the rolling
    ``recent_actions`` window and ``persistent_notes`` are omitted (the model keeps
    its own record).

    The system prompt is deliberately byte-identical to baseline, notes instruction
    included, so the retained channel is the only variable between the two arms.
    """

    name = "paradigm3"
    priority = "P0"
    port_cost = "loop"
    source = "Paradigm 3, Order of the Sinking Star harness (2026-11-16)"

    def __init__(self, explicit_action_schema=True):
        self.explicit_action_schema = explicit_action_schema

    def build_messages(self, ctx):
        # Turn 1 of the retained loop. The system string is derived through
        # request_messages so it matches baseline exactly (including the efficiency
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


EVIDENCE_LEDGER_INSTRUCTION = (
    "\nKeep the action.memory field as a compact evidence ledger, at most 1800 "
    "characters. Use these labels: GOAL (current subgoal); SEEN (facts directly "
    "visible in screenshots); POSSIBLE (uncertain interpretations); TESTED "
    "(recent action and its observed effect); SEQUENCE (ordered steps being tested "
    "and the current position, if any); OPEN (unresolved questions); NEXT (one "
    "action and the visible result you expect). Distinguish observed effects from "
    "guesses. After a multi-step attempt, check its result before repeating it. "
    "After leaving a view or making a failed move, verify whether partial visual "
    "state persisted before continuing the plan. Repeated inputs with no apparent "
    "progress are a cue to reconsider the clue or interaction, but an ordered "
    "sequence can legitimately repeat an input. Use only the displayed game and "
    "interaction record; do not look up a walkthrough."
)


class Paradigm3EvidenceHarness(Paradigm3Harness):
    """Game-agnostic evidence ledger layered on the retained conversation.

    The runner uses ``build_messages`` to seed the conversation and build each
    observation, and calls ``prepare_conversation`` before each decision.
    """

    name = "paradigm3_evidence"
    source = "Paradigm 3 plus LakeBench trajectory-derived evidence bookkeeping"
    recent_turns = 32

    def prepare_conversation(self, conversation: RetainedConversation) -> int:
        """Keep complete recent turns; preserve total decision count and checkpoints.

        The model-written ledger is reinjected by ``observation`` on every turn.
        The removed prefix therefore has no live images or references in the
        checkpoint. The return value is the number of complete turns removed.
        """
        positions = [i for i, item in enumerate(conversation.base) if _is_observation(item)]
        dropped = max(0, len(positions) - self.recent_turns)
        if dropped:
            conversation.base = conversation.base[positions[dropped]:]
            conversation.obs_refs = conversation.obs_refs[dropped:]
        return dropped

    def build_messages(self, ctx):
        messages = super().build_messages(ctx)
        messages[0]["content"] += EVIDENCE_LEDGER_INSTRUCTION
        messages[1] = self.observation(ctx)
        return messages

    def observation(self, ctx):
        observation = retained_observation(
            ctx.png, ctx.crop_dict(), ctx.action_budget, ctx.last_action_error)
        state = json.loads(observation["content"][0]["text"])
        if ctx.condition == "notes":
            state["persistent_notes"] = ctx.memory[:1800]
        observation["content"][0]["text"] = json.dumps(state)
        return observation


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #
REGISTRY = {
    "baseline": BaselineHarness,
    "paradigm3": Paradigm3Harness,
    "paradigm3_evidence": Paradigm3EvidenceHarness,
    "short_history": ShortHistoryHarness,
    "cpk_tiered": TieredMemoryHarness,
    "escapeagent": EscapeAgentHarness,
    "mage_tree": MageStateTreeHarness,
    "cradle": CradleHarness,
    "action_verify": ActionVerificationHarness,
    "longhorizon": LongHorizonHarness,
    "visescape": VisEscapeHarness,
    "visescape_elements_only": VisEscapeElementFromPixelHarness,
    "visescape_hypothesis_only": VisEscapeHypothesisHarness,
    "prompt_only": PromptOnlyControl,
    "lmgame_module": LMGameModulesControl,
    "lmgame": LMGameHarness,
    "stacked": StackedHarness,
}

# Ordered test priority (from the harness test plan).
PRIORITY = ["baseline", "short_history", "cpk_tiered", "escapeagent", "mage_tree",
            "cradle", "action_verify", "longhorizon", "visescape", "lmgame", "stacked",
            "paradigm3", "paradigm3_evidence"]
# Performance-arm candidates = the harnesses worth a paid score on LakeBench.
PERFORMANCE = ["baseline", "cpk_tiered", "escapeagent", "mage_tree", "cradle",
               "action_verify", "longhorizon", "visescape", "lmgame", "stacked",
               "paradigm3", "paradigm3_evidence"]
# Isolation controls are offline/attribution only -- NOT part of the score batch.
CONTROLS = ["prompt_only", "visescape_elements_only", "visescape_hypothesis_only", "short_history", "lmgame_module"]
# Extra isolation controls, run alongside the primary matrix (not in PRIORITY).


def build(name, **kwargs):
    """Instantiate a harness by name."""
    if name not in REGISTRY:
        raise KeyError(f"Unknown harness {name!r}; known: {', '.join(PRIORITY)}")
    return REGISTRY[name](**kwargs)


def describe():
    return [REGISTRY[n]().meta() for n in PRIORITY]


# --------------------------------------------------------------------------- #
# Deterministic memory-panel parser: turns the model's memory string into the
# structured state a harness re-injects next turn. This is what makes H1/H8/H18/
# H19 mechanisms *live* rather than prompt-only, with no extra model calls.
# --------------------------------------------------------------------------- #
SECTION_PREFIXES = {
    "unsolved": ("UNSOLVED:",),
    "skills": ("SKILL:", "SKILLS:"),
    "facts": ("FACT:", "FACTS:", "VERIFIED:"),
    "tree": ("TREE:", "ACTIVE PATH:"),
    "long_term": ("LONG-TERM:", "LONG TERM:"),
    "short_term": ("SHORT-TERM:", "SHORT TERM:"),
}


def _split_items(text):
    return tuple(part.strip() for part in text.replace("|", ";").split(";") if part.strip())


def parse_memory_panel(memory):
    """Extract labelled sections from a memory string. Pure, deterministic."""
    found = {key: None for key in SECTION_PREFIXES}
    if not memory:
        return found
    for raw in memory.splitlines():
        line = raw.strip()
        for key, prefixes in SECTION_PREFIXES.items():
            for prefix in prefixes:
                if line.upper().startswith(prefix):
                    found[key] = line[len(prefix):].strip()
                    break
    result = {}
    for key, value in found.items():
        if value is None:
            continue
        if key == "tree":
            nodes = []
            for node in value.split(">"):
                node = node.strip()
                if not node:
                    continue
                summary, _, status = node.rpartition("[")
                if summary:
                    nodes.append((summary.strip(), status.rstrip("]").strip() or "active"))
                else:
                    nodes.append((node, "active"))
            result["tree"] = tuple(nodes)
        elif key in ("long_term", "short_term"):
            result[key] = value
        else:
            result[key] = _split_items(value)
    return result


def derive_context_fields(ctx: HarnessContext) -> HarnessContext:
    """Return a ctx enriched with parsed sections. Idempotent; no model calls."""
    panel = parse_memory_panel(ctx.memory)
    updates = {}
    if panel.get("unsolved") and not ctx.unsolved:
        updates["unsolved"] = panel["unsolved"]
    if panel.get("skills") and not ctx.skills:
        updates["skills"] = panel["skills"]
    if panel.get("facts") and not ctx.verified_facts:
        updates["verified_facts"] = panel["facts"]
    if panel.get("tree") and not ctx.state_tree_path:
        updates["state_tree_path"] = panel["tree"]
    if panel.get("long_term") and not ctx.long_term_summary:
        updates["long_term_summary"] = panel["long_term"]
    return replace(ctx, **updates) if updates else ctx


# --------------------------------------------------------------------------- #
# Liveness: a harness is only a real experimental condition if its mechanism is
# actually applied. Classify without needing a model.
# --------------------------------------------------------------------------- #
def liveness(name, ctx=None):
    """Return how a harness differs from baseline for a probe ctx."""
    long_history = tuple({"step": i, "action": {"kind": "click", "x": 10, "y": 20}, "image_changed": True}
                         for i in range(12))
    probe = ctx or HarnessContext(
        png=b"\x89PNG\r\n\x1a\n" + b"\x00" * 8,
        crop={"x": 0, "y": 0, "width": 800, "height": 480}, history=long_history,
        memory="UNSOLVED: a; b\nTREE: x [done] > y [active]\nSKILL: s\nFACT: f\nLONG-TERM: lt",
        condition="notes", action_budget={"actions_used": 0, "actions_remaining": 100},
        last_action_error=None)
    harness = build(name, **({} if name == "baseline" else {"explicit_action_schema": True}))
    baseline = build("baseline", explicit_action_schema=True)
    messages = harness.build_messages(probe)
    base_messages = baseline.build_messages(probe)
    prompt_differs = messages[0]["content"] != base_messages[0]["content"]
    state_differs = messages[1]["content"][0]["text"] != base_messages[1]["content"][0]["text"]
    hook = type(harness).postprocess is not Harness.postprocess
    return {"harness": name, "prompt_differs": prompt_differs, "state_differs": state_differs,
            "has_runtime_hook": hook,
            "live": prompt_differs or state_differs or hook}
