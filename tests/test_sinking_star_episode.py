"""A model-free browser episode through the vendored Sinking Star loop."""

import json
import hashlib
import os
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lakebench.__main__ import run
from lakebench.sinking_star_adapter import create_openrouter_client


ROOT = Path(__file__).resolve().parent.parent


class FakeHttp:
    def __init__(self):
        self.requests = []
        self.compactions = []

    def post(self, path, body, stream=False):
        if stream:
            self.compactions.append(json.loads(json.dumps(body)))
            return [
                {"type": "response.output_item.done", "item": {"type": "compaction",
                                                              "encrypted_content": "cipher-summary"}},
                {"type": "response.completed", "response": {"usage": {
                    "input_tokens": 10, "output_tokens": 2, "cost": 0.002}}},
            ]
        self.requests.append(json.loads(json.dumps(body)))
        action = ({"kind": "click", "x": 20, "y": 20} if len(self.requests) == 1
                  else {"kind": "done"})
        return {"id": f"response-{len(self.requests)}", "status": "completed", "model": "fixture",
                "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120,
                          "cost": 0.001, "input_tokens_details": {"cached_tokens": 0}},
                "output": [{"type": "reasoning", "encrypted_content": "cipher", "summary": []},
                           {"type": "function_call", "call_id": f"call-{len(self.requests)}",
                            "name": "act", "arguments": json.dumps(action)}]}


class SinkingStarEpisodeTests(unittest.TestCase):
    def test_explicit_compaction_is_checkpointed_and_billed_before_player_request(self):
        fake = FakeHttp()
        client = create_openrouter_client("fixture", "low", 100, "fixture-provider", http=fake)
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline"}):
            args = SimpleNamespace(
                mode="model", url=(ROOT / "tests/fixture.html").as_uri(), model="fixture",
                crop=[100, 80, 600, 400], headless=True, skip_setup=True,
                output=str(Path(temp) / "runs"), width=900, height=600, steps=2, minutes=1,
                token_budget=10000, max_output_tokens=100, history=12, settle_ms=0,
                condition="notes", effort="low", efficient=True, invalid_action_policy="feedback",
                provider_only="fixture-provider", explicit_action_schema=False,
                memory="retained", memory_images=None, token_limit_feedback=False,
                harness="paradigm3")
            with patch("lakebench.__main__.create_sinking_star_client", return_value=client), \
                 patch("lakebench.sinking_star_adapter.COMPACT_THRESHOLD_TOKENS", 20):
                run(args)
            folder = next((Path(temp) / "runs").iterdir())
            checkpoint = json.loads((folder / "0001-pre-request-compaction.json").read_text())
            summary = json.loads((folder / "summary.json").read_text())
            manifest = json.loads((folder / "0001-request-manifest.json").read_text())
            self.assertEqual(len(fake.compactions), 1)
            self.assertEqual(fake.compactions[0]["input"][-1]["type"], "compaction_trigger")
            self.assertEqual(checkpoint["decisions"], 1)
            self.assertAlmostEqual(checkpoint["compaction"]["usage"]["cost"], 0.002)
            self.assertAlmostEqual(summary["estimated_cost_usd"], 0.004)
            canonical = json.dumps(fake.requests[1], sort_keys=True, separators=(",", ":"))
            self.assertEqual(manifest["request_sha256"], hashlib.sha256(canonical.encode()).hexdigest())

    def test_browser_episode_uses_upstream_history_and_records_evidence(self):
        fake = FakeHttp()
        client = create_openrouter_client("fixture", "low", 100, "fixture-provider", http=fake)
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline"}):
            args = SimpleNamespace(
                mode="model", url=(ROOT / "tests/fixture.html").as_uri(), model="fixture",
                crop=[100, 80, 600, 400], headless=True, skip_setup=True,
                output=str(Path(temp) / "runs"), width=900, height=600, steps=2, minutes=1,
                token_budget=10000, max_output_tokens=100, history=12, settle_ms=0,
                condition="notes", effort="low", efficient=True, invalid_action_policy="feedback",
                provider_only="fixture-provider", explicit_action_schema=False,
                memory="retained", memory_images=None, token_limit_feedback=False,
                harness="paradigm3")
            with patch("lakebench.__main__.create_sinking_star_client", return_value=client):
                run(args)
            folder = next((Path(temp) / "runs").iterdir())
            summary = json.loads((folder / "summary.json").read_text())
            self.assertEqual(summary["decisions_received"], 2)
            self.assertEqual(summary["actions_executed"], 1)
            self.assertTrue((folder / "sinking-star-conversation.json").is_file())
            self.assertTrue((folder / "0000-request-manifest.json").is_file())
            manifest = json.loads((folder / "0000-request-manifest.json").read_text())
            self.assertEqual(manifest["harness"], "paradigm3")
            self.assertEqual(len(fake.requests), 2)
            first, second = fake.requests
            canonical = json.dumps(first, sort_keys=True, separators=(",", ":"))
            self.assertEqual(manifest["request_sha256"], hashlib.sha256(canonical.encode()).hexdigest())
            self.assertEqual(first["include"], ["reasoning.encrypted_content"])
            self.assertFalse(first["store"])
            self.assertEqual(first["context_management"][0]["type"], "compaction")
            self.assertTrue(any(item.get("type") == "reasoning" and item.get("encrypted_content") == "cipher"
                                for item in second["input"]))
            self.assertTrue(any(item.get("type") == "function_call_output" for item in second["input"]))

    def test_resume_restores_upstream_conversation_without_paid_provider(self):
        fake = FakeHttp()
        client = create_openrouter_client("fixture", "low", 100, "fixture-provider", http=fake)
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, {"OPENROUTER_API_KEY": "offline"}):
            args = SimpleNamespace(
                mode="model", url=(ROOT / "tests/fixture.html").as_uri(), model="fixture",
                crop=[100, 80, 600, 400], headless=True, skip_setup=True,
                output=str(Path(temp) / "runs"), width=900, height=600, steps=1, minutes=1,
                token_budget=10000, max_output_tokens=100, history=12, settle_ms=0,
                condition="notes", effort="low", efficient=True, invalid_action_policy="feedback",
                provider_only="fixture-provider", explicit_action_schema=False,
                memory="retained", memory_images=None, token_limit_feedback=False,
                harness="paradigm3")
            with patch("lakebench.__main__.create_sinking_star_client", return_value=client):
                run(args)
                source = next((Path(temp) / "runs").iterdir())
                args.resume_run = str(source)
                args.replay_delay_cap_ms = 5000
                def confirm(prompt):
                    return prompt.split("type '")[1].split("'")[0]
                with patch("builtins.input", side_effect=confirm):
                    run(args)
            children = [path for path in (Path(temp) / "runs").iterdir() if path != source]
            self.assertEqual(len(children), 1)
            checkpoint = json.loads((children[0] / "sinking-star-conversation.json").read_text())
            restoration = json.loads((children[0] / "restoration.json").read_text())
            self.assertEqual(checkpoint["decisions"], 2)
            self.assertEqual(restoration["replay_delay_cap_ms"], 5000)
            self.assertGreaterEqual(restoration["omitted_replay_decision_seconds"], 0)
            self.assertEqual(len(fake.requests), 2)
            self.assertTrue(any(item.get("type") == "reasoning" for item in fake.requests[1]["input"]))


if __name__ == "__main__":
    unittest.main()
