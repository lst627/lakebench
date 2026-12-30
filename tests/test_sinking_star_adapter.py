"""Offline contract checks for the vendored Sinking Star conversation loop."""

import json
import hashlib
import unittest

from lakebench.sinking_star_adapter import (
    AFTER_ACTIONS, FIRST_MESSAGE, conversation_state, new_conversation,
    new_openrouter_conversation, parse_action, restore_conversation,
    create_openrouter_client, decide_browser_action,
    request_image_manifest, verify_request_image_manifest,
)
from lakebench.harness import HarnessContext, Paradigm3Harness, REGISTRY


class FakeResponsesClient:
    def __init__(self):
        self.requests = []
        self.compactions = []

    def respond(self, instructions, items, tools, cache_key):
        self.requests.append((instructions, json.loads(json.dumps(items)), tools, cache_key))
        return {"model": "fixture", "usage": {"input_tokens": 10, "output_tokens": 3,
                                               "input_tokens_details": {"cached_tokens": 5}},
                "output": [
                    {"type": "reasoning", "encrypted_content": "cipher", "summary": []},
                    {"type": "function_call", "call_id": f"call-{len(self.requests)}",
                     "name": "act", "arguments": '{"kind":"click","x":5,"y":9}'}]}

    def compact(self, instructions, items, cache_key):
        self.compactions.append(json.loads(json.dumps(items)))
        return ({"type": "compaction", "encrypted_content": "summary"},
                {"usage": {"input_tokens": 10, "output_tokens": 2}})


class SinkingStarAdapterTests(unittest.TestCase):
    def test_only_three_current_harnesses_are_registered(self):
        self.assertEqual(set(REGISTRY), {"stateless", "paradigm3", "retain_all_history"})

    def test_paradigm3_message_builder_embeds_current_frame(self):
        context = HarnessContext(
            png=b"frame", crop={"x": 0, "y": 0, "width": 1, "height": 1},
            history=(), memory="", condition="notes", action_budget=None,
            last_action_error=None)
        messages = Paradigm3Harness().build_messages(context)
        self.assertEqual(messages[1]["content"][1]["image_url"],
                         "data:image/png;base64,ZnJhbWU=")

    def test_openrouter_compaction_requires_pinned_provider(self):
        with self.assertRaisesRegex(ValueError, "pinned OpenRouter provider"):
            create_openrouter_client("fixture", "low", 100, None, http=object())

    def test_nudge_does_not_add_a_second_screenshot(self):
        class Client(FakeResponsesClient):
            def respond(self, instructions, items, tools, cache_key):
                result = super().respond(instructions, items, tools, cache_key)
                if len(self.requests) == 1:
                    result["output"] = [{"type": "message", "content": [{"type": "output_text", "text": "thinking"}]}]
                return result

        client = Client()
        conversation = new_openrouter_conversation(client)
        action, record, _ = decide_browser_action(conversation, b"first", first=True)
        self.assertIsNone(action)
        self.assertEqual(record["no_action_reason"], "model_no_action")
        decide_browser_action(conversation, b"second", first=False, observe=False)
        self.assertEqual(sum(item.get("role") == "user" and any(part.get("type") == "input_image"
                             for part in item.get("content", [])) for item in client.requests[1][1]), 1)

    def test_request_manifest_rejects_changed_saved_frame(self):
        png = b"saved frame"
        digest = hashlib.sha256(png).hexdigest()
        body = {"input": [{"role": "user", "content": [{"type": "input_image",
                "image_url": "data:image/png;base64,c2F2ZWQgZnJhbWU="}]}]}
        manifest = request_image_manifest(body, {digest: {"run": "r", "file": "0000-before.png"}})
        verify_request_image_manifest(manifest, lambda _: png)
        with self.assertRaisesRegex(ValueError, "differs from its saved frame"):
            verify_request_image_manifest(manifest, lambda _: b"changed frame")

    def test_openrouter_compaction_replaces_prior_input(self):
        class Client(FakeResponsesClient):
            def respond(self, instructions, items, tools, cache_key):
                result = super().respond(instructions, items, tools, cache_key)
                if len(self.requests) == 2:
                    result["output"].insert(0, {"type": "compaction", "encrypted_content": "compact"})
                return result

        client = Client()
        conversation = new_openrouter_conversation(client, cache_key="fixed")
        conversation.observe(FIRST_MESSAGE, b"first")
        first = conversation.ask()
        conversation.answer(first.calls[0].id, "sent: click")
        conversation.observe(AFTER_ACTIONS, b"second")
        second = conversation.ask()
        self.assertEqual(conversation.compactions, 1)
        self.assertIsNotNone(second.compaction)
        self.assertEqual(conversation.items[0]["type"], "compaction")
        self.assertFalse(any(item.get("role") == "user" for item in conversation.items))
        self.assertTrue(any(item.get("type") == "function_call" for item in conversation.items))

    def test_openrouter_explicit_compaction_precedes_manifest_and_counts_cost(self):
        class Client(FakeResponsesClient):
            def respond(self, instructions, items, tools, cache_key):
                result = super().respond(instructions, items, tools, cache_key)
                result["usage"]["cost"] = 0.003
                self.last_response = result
                return result

            def compact(self, instructions, items, cache_key):
                item, final = super().compact(instructions, items, cache_key)
                final["usage"]["cost"] = 0.002
                self.last_compaction_response = final
                return item, final

        client = Client()
        conversation = new_openrouter_conversation(client, cache_key="fixed")
        first_action, _, first_id = decide_browser_action(conversation, b"first", first=True)
        self.assertIsNotNone(first_action)
        conversation.answer(first_id, "sent: click")
        conversation.compact_threshold = 20
        manifest_items = []
        _, record, _ = decide_browser_action(
            conversation, b"second", first=False,
            before_request=lambda state: manifest_items.extend(json.loads(json.dumps(state.items + state.pending))))
        self.assertEqual(len(client.compactions), 1)
        self.assertEqual(conversation.compactions, 1)
        self.assertTrue(any(item.get("type") == "compaction" for item in manifest_items))
        self.assertEqual(manifest_items, client.requests[1][1])
        self.assertEqual(record["usage"]["input_tokens"], 20)
        self.assertEqual(record["usage"]["output_tokens"], 5)
        self.assertAlmostEqual(record["usage"]["cost"], 0.005)
        self.assertIsNotNone(record["compaction"])

    def test_compaction_request_uses_provider_minimum_output_limit(self):
        from lakebench.sinking_star_adapter import create_openrouter_client

        client = create_openrouter_client("openai/gpt-6-astra", "low", 128, "openai")
        items = [{"role": "user", "content": [{"type": "input_text", "text": "hello"}]}]
        normal = client._body("instruction", items, None, "fixed")
        compact = client._body("instruction", items + [{"type": "compaction_trigger"}], None, "fixed")
        self.assertEqual(normal["max_output_tokens"], 128)
        self.assertEqual(compact["max_output_tokens"], 20_000)

    def test_upstream_loop_keeps_reasoning_and_tool_result(self):
        client = FakeResponsesClient()
        conversation = new_conversation(client, cache_key="fixed")
        conversation.observe(FIRST_MESSAGE, b"first")
        first = conversation.ask()
        action = parse_action(first.calls[0].name, first.calls[0].arguments)
        self.assertEqual((action.kind, action.x, action.y), ("click", 5, 9))
        conversation.answer(first.calls[0].id, "sent: click (5, 9)")
        conversation.observe(AFTER_ACTIONS, b"second")
        conversation.ask()
        sent = client.requests[1][1]
        self.assertEqual(sent[1]["encrypted_content"], "cipher")
        self.assertEqual(sent[2]["type"], "function_call")
        self.assertEqual(sent[3]["type"], "function_call_output")
        self.assertEqual(sent[4]["role"], "user")

    def test_checkpoint_continues_same_upstream_conversation(self):
        client = FakeResponsesClient()
        conversation = new_conversation(client, cache_key="fixed")
        conversation.observe(FIRST_MESSAGE, b"first")
        first = conversation.ask()
        conversation.answer(first.calls[0].id, "sent: click")
        state = json.loads(json.dumps(conversation_state(conversation)))
        restored = restore_conversation(client, state)
        restored.observe(AFTER_ACTIONS, b"second")
        restored.ask()
        self.assertEqual(client.requests[1][3], "fixed")
        self.assertEqual(client.requests[1][1][1]["encrypted_content"], "cipher")

    def test_upstream_compaction_retains_recent_turns(self):
        client = FakeResponsesClient()
        conversation = new_conversation(client, cache_key="fixed")
        conversation.compact_threshold = 20  # force the upstream branch offline
        conversation.observe(FIRST_MESSAGE, b"first")
        first = conversation.ask()
        conversation.answer(first.calls[0].id, "sent: click")
        conversation.observe(AFTER_ACTIONS, b"second")
        second = conversation.ask()
        self.assertIsNotNone(second.compaction)
        self.assertEqual(len(client.compactions), 1)
        self.assertEqual(conversation.compactions, 1)
        self.assertEqual(client.requests[1][1][-2]["type"], "compaction")

    def test_tool_arguments_are_validated_before_game_input(self):
        with self.assertRaises(ValueError):
            parse_action("act", '{"kind":"drag","x":4,"y":9}')
        with self.assertRaises(ValueError):
            parse_action("act", '{"kind":"click","x":4,"y":9,"hidden":true}')


if __name__ == "__main__":
    unittest.main()
