#!/usr/bin/env python3
"""Experimental arm: chunked sliding-window retained conversation with batch image trimming.

Installed at runtime with `experiments.retrained_chunked.install()`. The benchmark
package is not edited.

Design (zero priors, prefix-cache friendly):
* Inherits the system prompt, action schema, and per-turn observation verbatim from
  Paradigm3Harness (byte-identical to baseline; zero extra prompt instructions, zero extra
  JSON state fields, zero game or interface assumptions).
* Multi-turn retained conversation (--memory retained): every prior turn's observation,
  model thinking block (round-tripped by scripts/m4_responses_shim.py), and Action JSON
  (carrying the player's own rolling `memory` string) stay in context.
* Chunked turn eviction: instead of dropping 1 turn on every step (which shifts the message
  prefix every step and busts gateway prefix caching), we wait until committed history
  reaches `max_turns` (default 36) and drop the oldest `max_turns - keep_turns` (default 18)
  complete turns at once. The remaining `keep_turns` turns preserve continuous thinking and
  the player's latest `memory` note across the cut.
* Batch image trimming: instead of stripping 1 old screenshot on every step (which mutates
  an interior message and invalidates the KV cache for all subsequent live screenshots), we
  let live screenshots in committed history grow up to `image_high` (default 7, i.e. 8 live
  frames sent including the current screenshot) and then strip older ones down to
  `image_low` (default 2, i.e. 3 consecutive frames [t-2, t-1, t] sent) in one batch,
  synchronized with turn-eviction boundaries. On 5 out of every 6 steps, zero committed
  messages are mutated and the entire prior prefix hits gateway KV cache.
"""
from __future__ import annotations

import lakebench.harness as lb_harness
from lakebench.reasoning import RetainedConversation, _has_image, _is_observation, _strip_image

DEFAULT_MAX_TURNS = 36
DEFAULT_KEEP_TURNS = 18
DEFAULT_IMAGE_LOW = 2    # committed live frames kept after a strip -> >= 3 frames sent with current turn
DEFAULT_IMAGE_HIGH = 7   # committed live frames allowed before a strip -> <= 8 frames sent with current turn


def make_harness(
    max_turns: int = DEFAULT_MAX_TURNS,
    keep_turns: int = DEFAULT_KEEP_TURNS,
    image_low: int = DEFAULT_IMAGE_LOW,
    image_high: int = DEFAULT_IMAGE_HIGH,
):
    if keep_turns < 1 or max_turns <= keep_turns:
        raise ValueError(f"require 1 <= keep_turns < max_turns, got keep_turns={keep_turns}, max_turns={max_turns}")
    if image_low < 0 or image_high < image_low:
        raise ValueError(f"require 0 <= image_low <= image_high, got image_low={image_low}, image_high={image_high}")

    class RetrainedChunkedHarness(lb_harness.Paradigm3Harness):
        name = "retrained_chunked"
        priority = "experiment"
        port_cost = "loop"
        source = "Chunked sliding-window retained conversation (2026-12-10)"

        def prepare_conversation(self, conversation: RetainedConversation) -> dict:
            positions = [i for i, item in enumerate(conversation.base) if _is_observation(item)]
            dropped_turns = 0
            if len(positions) >= max_turns:
                dropped_turns = len(positions) - keep_turns
                conversation.base = conversation.base[positions[dropped_turns]:]
                conversation.obs_refs = conversation.obs_refs[dropped_turns:]
                positions = [i for i, item in enumerate(conversation.base) if _is_observation(item)]

            live_ordinals = [
                ordinal for ordinal, pos in enumerate(positions)
                if _has_image(conversation.base[pos])
            ]
            stripped_images = 0
            # Strip down to image_low when live frames exceed image_high, or synchronize with a turn cut
            if len(live_ordinals) > image_high or (dropped_turns > 0 and len(live_ordinals) > image_low):
                to_strip = live_ordinals[: max(0, len(live_ordinals) - image_low)]
                for ordinal in to_strip:
                    if _strip_image(conversation.base[positions[ordinal]]):
                        conversation.obs_refs[ordinal] = None
                        conversation.trimmed_images += 1
                        stripped_images += 1
            return {"dropped_turns": dropped_turns, "stripped_images": stripped_images}

    return RetrainedChunkedHarness


def install(
    max_turns: int = DEFAULT_MAX_TURNS,
    keep_turns: int = DEFAULT_KEEP_TURNS,
    image_low: int = DEFAULT_IMAGE_LOW,
    image_high: int = DEFAULT_IMAGE_HIGH,
) -> dict:
    harness_cls = make_harness(
        max_turns=max_turns,
        keep_turns=keep_turns,
        image_low=image_low,
        image_high=image_high,
    )
    lb_harness.REGISTRY[harness_cls.name] = harness_cls
    return {
        "harness": harness_cls.name,
        "memory": "retained",
        "base": "paradigm3",
        "zero_priors": True,
        "system_prompt_identical_to_baseline": True,
        "chunked_turns": {
            "max_turns": max_turns,
            "keep_turns": keep_turns,
            "evict_batch": max_turns - keep_turns,
        },
        "batch_images": {
            "committed_low": image_low,
            "committed_high": image_high,
            "sent_min": image_low + 1,
            "sent_max": image_high + 1,
            "strip_batch": image_high - image_low + 1,
        },
    }
