"""Retained-reasoning memory: unit tests and an offline end-to-end episode.

No network: the episode runs against an httpx2 MockTransport, and the API key is a
placeholder. These tests assert request *shape* (what the model is sent), never a
provider's reasoning behaviour, which must be validated on a live route separately.
"""
import json
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx2

from lakebench.__main__ import run
from lakebench.config import create_client
from lakebench.core import Action, decide_retained, EFFICIENCY_INSTRUCTION
from lakebench.reasoning import (
    RetainedConversation, OBSERVATION_PLACEHOLDER, IMAGE_TOKENS,
    estimate_tokens, retained_observation,
)
from lakebench.retrying import TransientRetryPolicy
from lakebench.core import _send


ROOT = Path(__file__).resolve().parent.parent


def observation(marker="first"):
    return {"role": "user", "content": [
        {"type": "input_text", "text": json.dumps({"screenshot_width": 800, "screenshot_height": 480})},
        {"type": "input_image", "image_url": "data:image/png;base64,AAAA", "detail": "high"}]}


def reasoning_item(payload="cipher"):
    return {"id": "rs_1", "type": "reasoning", "summary": [], "encrypted_content": payload}


def message_item(text):
    return {"id": "msg_1", "type": "message", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": text, "annotations": []}]}


class RetainedConversationTests(unittest.TestCase):
    def test_first_turn_is_system_then_observation(self):
        conv = RetainedConversation(instructions="SYS")
        sent = conv.turn_input(observation())
        self.assertEqual(sent[0], {"role": "system", "content": "SYS"})
        self.assertEqual(sent[1], observation())
        self.assertEqual(conv.turns, 0)          # turn_input is pure

    def test_commit_keeps_observations_and_model_output_items(self):
        conv = RetainedConversation(instructions="SYS")
        conv.commit(observation("a"), [reasoning_item(), message_item("{\"kind\":\"wait\"}")])
        sent = conv.turn_input(observation("b"))
        # system + (observation + reasoning + message) + the new observation
        self.assertEqual(len(sent), 5)
        self.assertEqual(sent[2]["encrypted_content"], "cipher")
        self.assertEqual(sent[3]["content"][0]["text"], '{"kind":"wait"}')
        self.assertEqual(conv.turns, 1)

    def test_model_dump_items_are_accepted(self):
        class Item:
            def model_dump(self, exclude_none=False):
                return {"type": "reasoning", "encrypted_content": "x"}
        conv = RetainedConversation(instructions="SYS")
        conv.commit(observation(), [Item()])
        self.assertEqual(conv.turn_input(observation()) [2]["type"], "reasoning")

    def test_turn_input_does_not_mutate_state(self):
        conv = RetainedConversation(instructions="SYS")
        conv.commit(observation("a"), [reasoning_item()])
        before = json.dumps(conv.base)
        conv.turn_input(observation("b"))
        self.assertEqual(json.dumps(conv.base), before)

    def test_image_keep_drops_older_screenshots_only(self):
        conv = RetainedConversation(instructions="SYS", image_keep=1)
        conv.commit(observation("a"), [reasoning_item()])
        conv.commit(observation("b"), [reasoning_item()])
        conv.commit(observation("c"), [reasoning_item()])
        trimmed = conv.enforce_image_limit()
        self.assertEqual(trimmed, 2)
        images = [item for item in conv.base if isinstance(item.get("content"), list)
                  and any(p.get("type") == "input_image" for p in item["content"])]
        placeholders = [item for item in conv.base if isinstance(item.get("content"), list)
                        and any(p.get("text") == OBSERVATION_PLACEHOLDER for p in item["content"])]
        self.assertEqual(len(images), 1)
        self.assertEqual(len(placeholders), 2)
        # enforcing again is a no-op
        self.assertEqual(conv.enforce_image_limit(), 0)

    def test_image_keep_none_keeps_every_screenshot(self):
        conv = RetainedConversation(instructions="SYS")
        conv.commit(observation(), [])
        self.assertEqual(conv.enforce_image_limit(), 0)

    def test_size_hint_counts_images(self):
        conv = RetainedConversation(instructions="")
        conv.commit(observation(), [])
        self.assertGreaterEqual(conv.size_hint(), IMAGE_TOKENS)
        self.assertEqual(estimate_tokens([observation()]), IMAGE_TOKENS + estimate_tokens(
            [{"content": [{"type": "input_text", "text": json.dumps({"screenshot_width": 800, "screenshot_height": 480})}]}]))


class RetainedObservationTests(unittest.TestCase):
    CROP = {"x": 0, "y": 0, "width": 800, "height": 480}

    def test_carries_screenshot_and_budget_but_no_history_or_notes(self):
        msg = retained_observation(b"\x89PNG", self.CROP, action_budget={"actions_used": 3, "actions_remaining": 997})
        state = json.loads(msg["content"][0]["text"])
        self.assertEqual(state["actions_used"], 3)
        self.assertNotIn("recent_actions", state)
        self.assertNotIn("persistent_notes", state)
        self.assertEqual(msg["content"][1]["type"], "input_image")

    def test_surfaces_last_action_error_without_notes(self):
        msg = retained_observation(b"\x89PNG", self.CROP, last_action_error={"message": "rejected"})
        state = json.loads(msg["content"][0]["text"])
        self.assertEqual(state["last_action_error"]["message"], "rejected")


class RetainedDecideTests(unittest.TestCase):
    def handler(self, captured, reasoning=True):
        def handle(request):
            captured.append(json.loads(request.content))
            items = [message_item('{"kind": "wait", "x": null, "y": null, "end_x": null, "end_y": null,'
                                  ' "key": null, "milliseconds": 0, "note": "n", "memory": ""}')]
            if reasoning:
                items.insert(0, reasoning_item())
            body = {"id": "resp", "object": "response", "created_at": 0, "status": "completed",
                    "model": "fixture", "usage": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7},
                    "output": items}
            return httpx2.Response(200, json=body)
        return handle

    def test_every_turn_resends_prior_items_and_requests_reasoning(self):
        captured = []
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline"}):
            with create_client(mock_transport=httpx2.MockTransport(self.handler(captured))) as client:
                conv = RetainedConversation(instructions="SYS")
                for i in range(3):
                    action, record = decide_retained(client, "fixture", conv, observation(str(i)),
                                                     max_output_tokens=100)
                    self.assertIsNotNone(action)
                    self.assertEqual(record["reasoning_retained"], 1)
        self.assertEqual(len(captured), 3)
        for body in captured:
            self.assertEqual(body["store"], False)
            self.assertIn("reasoning.encrypted_content", body["include"])
            self.assertEqual(body["input"][0], {"role": "system", "content": "SYS"})
        # Each committed turn adds observation + reasoning + message, so the input grows by 3.
        self.assertEqual(len(captured[0]["input"]), 2)
        self.assertEqual(len(captured[1]["input"]), 5)
        self.assertEqual(len(captured[2]["input"]), 8)
        # the encrypted reasoning sent back is the one that came in
        self.assertEqual(captured[2]["input"][2]["encrypted_content"], "cipher")

    def test_reasoning_retained_is_zero_when_provider_omits_reasoning(self):
        captured = []
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline"}):
            with create_client(mock_transport=httpx2.MockTransport(self.handler(captured, reasoning=False))) as client:
                conv = RetainedConversation(instructions="SYS")
                _, record = decide_retained(client, "fixture", conv, observation(), max_output_tokens=100)
        self.assertEqual(record["reasoning_retained"], 0)

    def test_failed_turn_is_not_committed(self):
        captured = []
        def handle(request):
            captured.append(json.loads(request.content))
            return httpx2.Response(200, json={"id": "r", "status": "failed", "model": "fixture",
                                              "usage": {"input_tokens": 1, "output_tokens": 0, "total_tokens": 1},
                                              "output": []})
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline"}):
            with create_client(mock_transport=httpx2.MockTransport(handle)) as client:
                conv = RetainedConversation(instructions="SYS")
                action, record = decide_retained(client, "fixture", conv, observation(), max_output_tokens=100)
        self.assertIsNone(action)
        self.assertEqual(conv.turns, 0)
        self.assertEqual(conv.base, [])


class RetainedEpisodeTests(unittest.TestCase):
    """End-to-end: run() in retained mode against a mock transport."""

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.args = SimpleNamespace(
            mode="model", url=(ROOT / "tests/fixture.html").as_uri(), model="fixture-model",
            crop=[100, 80, 600, 400], headless=True, skip_setup=True,
            output=str(self.root / "runs"), width=900, height=600, steps=3, minutes=1,
            token_budget=1000, max_output_tokens=100, history=12, settle_ms=0,
            condition="notes", effort="low", efficient=True, invalid_action_policy="feedback",
            provider_only="fixture-provider", explicit_action_schema=True,
            memory="retained", memory_images=None, token_limit_feedback=True,
            harness="retain_all_history")

    def response(self, action):
        body = {"id": "resp", "object": "response", "created_at": 0, "status": "completed",
                "model": self.args.model, "usage": {"input_tokens": 5, "output_tokens": 2, "total_tokens": 7},
                "output": [reasoning_item(),
                           message_item(json.dumps(action))]}
        return httpx2.Response(200, json=body)

    def test_episode_sends_growing_history_and_writes_memory_marker(self):
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            return self.response({"kind": "wait", "x": None, "y": None, "end_x": None, "end_y": None,
                                  "key": None, "milliseconds": 0, "note": "fixture", "memory": ""})

        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline-only"}):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch("lakebench.__main__.create_client", return_value=client):
                    run(self.args)
        folder = next((self.root / "runs").iterdir())
        self.assertTrue((folder / "memory.json").exists())
        marker = json.loads((folder / "memory.json").read_text())
        self.assertEqual(marker["mode"], "retained")
        # every turn past the first carries the prior reasoning + message
        self.assertGreater(len(captured[1]["input"]), len(captured[0]["input"]))
        self.assertIn("reasoning.encrypted_content", captured[-1]["include"])
        request = json.loads((folder / "0001-request.json").read_text())
        self.assertEqual(request["memory"], "retained")
        self.assertEqual(request["retained_turns"], 1)

    def test_retained_and_stateless_system_prompts_match(self):
        captured = []

        def handler(request):
            captured.append(json.loads(request.content))
            return self.response({"kind": "wait", "x": None, "y": None, "end_x": None, "end_y": None,
                                  "key": None, "milliseconds": 0, "note": "f", "memory": ""})

        def episode(memory):
            run(SimpleNamespace(**{**vars(self.args), "memory": memory,
                                   "output": str(self.root / memory),
                                   "harness": "stateless" if memory == "stateless" else "retain_all_history"}))
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline-only"}):
            with create_client(mock_transport=httpx2.MockTransport(handler)) as client:
                with patch("lakebench.__main__.create_client", return_value=client):
                    episode("stateless")
                    stateless_system = captured[0]["input"][0]["content"]
                    stateless_state = json.loads(captured[0]["input"][1]["content"][0]["text"])
                    del captured[:]
                    episode("retained")
                    retained_system = captured[0]["input"][0]["content"]
                    retained_state = json.loads(captured[0]["input"][1]["content"][0]["text"])
        self.assertEqual(stateless_system, retained_system)
        self.assertIn(EFFICIENCY_INSTRUCTION, retained_system)
        # stateless carries the rolling window and notes; retained carries neither
        self.assertIn("recent_actions", stateless_state)
        self.assertIn("persistent_notes", stateless_state)
        self.assertNotIn("recent_actions", retained_state)
        self.assertNotIn("persistent_notes", retained_state)

    def test_retained_is_rejected_in_non_model_mode(self):
        args = SimpleNamespace(**{**vars(self.args), "mode": "manual"})
        with self.assertRaisesRegex(ValueError, "model-mode condition"):
            run(args)

    def test_retained_cannot_resume_a_stateless_run(self):
        args = SimpleNamespace(**{**vars(self.args), "resume_run": str(self.root)})
        with self.assertRaisesRegex(ValueError, "resume"):
            run(args)


def _checkpoint_observation(state="S", image=True):
    parts = [{"type": "input_text", "text": state}]
    parts.append({"type": "input_image", "image_url": "data:image/png;base64,AAAA", "detail": "high"}
                 if image else {"type": "input_text", "text": OBSERVATION_PLACEHOLDER})
    return {"role": "user", "content": parts}


class RetainedCheckpointTests(unittest.TestCase):
    def test_round_trip_preserves_items_and_resolves_images(self):
        conv = RetainedConversation(instructions="SYS")
        conv.commit(_checkpoint_observation("a"), [reasoning_item(), message_item('{"kind":"wait"}')],
                    ref={"run": "run1", "file": "0000-before.png"})
        conv.commit(_checkpoint_observation("b"), [reasoning_item()],
                    ref={"run": "run1", "file": "0001-before.png"})
        state = json.loads(json.dumps(conv.to_state()))          # JSON-safe
        blobs = {"run1/0000-before.png": b"\x89PNG-a", "run1/0001-before.png": b"\x89PNG-b"}
        restored = RetainedConversation.from_state(state, lambda ref: blobs[f"{ref['run']}/{ref['file']}"])
        self.assertEqual(restored.turns, 2)
        self.assertEqual(restored.turns, conv.turns)
        self.assertEqual(restored.obs_refs, conv.obs_refs)
        self.assertEqual(len(restored.base), len(conv.base))
        # Same structure: the state text and the model output items are preserved
        # exactly; the image payload is re-encoded from the referenced frame.
        self.assertEqual(restored.base[0]["content"][0], conv.base[0]["content"][0])
        self.assertEqual(restored.base[1], conv.base[1])

    def test_checkpoint_stores_no_base64_image(self):
        conv = RetainedConversation(instructions="SYS")
        conv.commit(_checkpoint_observation("a"), [], ref={"run": "r", "file": "0000-before.png"})
        blob = json.dumps(conv.to_state())
        self.assertNotIn("base64", blob)
        self.assertNotIn("data:image", blob)

    def test_trimmed_image_round_trips_as_placeholder(self):
        conv = RetainedConversation(instructions="SYS", image_keep=1)
        conv.commit(_checkpoint_observation("a"), [], ref={"run": "r", "file": "0000-before.png"})
        conv.commit(_checkpoint_observation("b"), [], ref={"run": "r", "file": "0001-before.png"})
        self.assertEqual(conv.enforce_image_limit(), 1)
        state = conv.to_state()
        self.assertIsNone(state["items"][0].get("image"))
        restored = RetainedConversation.from_state(
            state, lambda ref: b"\x89PNG")     # only the live observation should ask for bytes
        self.assertEqual(restored.obs_refs[0], None)
        self.assertEqual(restored.obs_refs[1], {"run": "r", "file": "0001-before.png"})


def _status_error(status):
    response = httpx2.Response(status, request=httpx2.Request('POST', 'https://example.invalid/responses'))
    from openai import APIStatusError
    return APIStatusError('fixture', response=response, body=None)


class TransientRetryPolicyTests(unittest.TestCase):
    def test_retries_then_succeeds(self):
        calls = []

        def operation():
            calls.append(1)
            if len(calls) < 3:
                raise _status_error(500)
            return "ok"

        self.assertEqual(TransientRetryPolicy().run(operation, sleep=lambda _: None), "ok")
        self.assertEqual(len(calls), 3)

    def test_gives_up_after_attempts(self):
        def operation():
            raise _status_error(500)
        with self.assertRaises(Exception):
            TransientRetryPolicy(attempts=3).run(operation, sleep=lambda _: None)

    def test_non_transient_is_not_retried(self):
        calls = []

        def operation():
            calls.append(1)
            raise _status_error(400)

        with self.assertRaises(Exception):
            TransientRetryPolicy().run(operation, sleep=lambda _: None)
        self.assertEqual(len(calls), 1)

    def test_send_resends_the_same_payload_without_replaying_an_action(self):
        sent = []

        class Resp:
            def create(self, **kw):
                sent.append(kw)
                if len(sent) < 2:
                    raise _status_error(503)
                return "created"

        client = SimpleNamespace(responses=Resp())
        self.assertEqual(_send(client, {"model": "m"}, TransientRetryPolicy(), sleep=lambda _: None),
                         "created")
        self.assertEqual(len(sent), 2)     # identical payloads; the game action is untouched
        self.assertEqual(sent[0], sent[1])


if __name__ == "__main__":
    unittest.main()
