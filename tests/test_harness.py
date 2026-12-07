import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from pydantic import ValidationError
from lakebench.core import Action, decide, execute, request_messages, astra_cost, EFFICIENCY_INSTRUCTION
from lakebench.__main__ import run, score, resume_sources
from lakebench.config import load_api_key, create_client

ROOT = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(ROOT / ".browsers"))


def action(**fields):
    return Action.model_validate(dict(kind="wait", x=None, y=None, end_x=None, end_y=None,
                                     key=None, milliseconds=50, note="test", memory="") | fields)


class CoreTests(unittest.TestCase):
    def test_openrouter_credential_and_endpoint_are_explicit(self):
        with patch.dict(os.environ, {"OPENROUTER_API_KEY": "router-test-key",
                                    "OPENAI_API_KEY": "wrong-test-key",
                                    "OPENAI_BASE_URL": "https://wrong.invalid/v1"}):
            with create_client(timeout=10) as client:
                self.assertEqual(client.api_key, "router-test-key")
                self.assertEqual(str(client.base_url), "https://openrouter.ai/api/v1/")

    def test_astra_cost_counts_cached_and_written_inputs_once(self):
        self.assertAlmostEqual(astra_cost({"input_tokens":1000,"output_tokens":100,
            "input_tokens_details":{"cached_tokens":200,"cache_write_tokens":300}}), .01395)

    def test_resume_ancestry_and_cycle_rejection(self):
        with tempfile.TemporaryDirectory() as d:
            root, child = Path(d) / "root", Path(d) / "child"
            root.mkdir()
            child.mkdir()
            (root / "config.json").write_text('{}')
            (child / "config.json").write_text(json.dumps({"resume_run": str(root)}))
            self.assertEqual([p for p, _ in resume_sources(child)], [root, child])
            (root / "config.json").write_text(json.dumps({"resume_run": str(child)}))
            with self.assertRaises(ValueError):
                resume_sources(child)

    def test_env_loads_key_without_executing_or_loading_other_variables(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {}, clear=True):
            path = Path(d) / ".env"
            path.write_text('export OPENROUTER_API_KEY="test-$(not-executed)" # comment\nOTHER_SECRET=unused\n')
            load_api_key(path)
            self.assertEqual(os.environ["OPENROUTER_API_KEY"], "test-$(not-executed)")
            self.assertNotIn("OTHER_SECRET", os.environ)
            path.write_text('OPENROUTER_API_KEY=other')
            load_api_key(path)
            self.assertEqual(os.environ["OPENROUTER_API_KEY"], "test-$(not-executed)")

    def test_reject_bad_drag_before_mouse_down(self):
        page = Mock()
        with self.assertRaises(ValueError):
            execute(page, action(kind="drag", x=10, y=10, end_x=600, end_y=20),
                    {"x": 100, "y": 80, "width": 600, "height": 400})
        page.mouse.down.assert_not_called()

    def test_required_coordinates_and_forbidden_keys(self):
        for fields in [{"kind": "click"}, {"kind": "key", "key": "Control+l"}]:
            with self.assertRaises(ValidationError):
                action(**fields)

    def test_mouse_released_after_failure(self):
        page = Mock()
        page.wait_for_timeout.side_effect = RuntimeError("closed")
        with self.assertRaises(RuntimeError):
            execute(page, action(kind="click", x=10, y=10), {"x":0,"y":0,"width":100,"height":100})
        page.mouse.up.assert_called_once()

    def test_history_condition_excludes_memory(self):
        args = (b"png", {"width": 600, "height": 400}, [], "SECRET CLUE")
        self.assertNotIn("SECRET CLUE", json.dumps(request_messages(*args, "history")))
        self.assertIn("SECRET CLUE", json.dumps(request_messages(*args, "notes")))

    def test_original_prompt_and_state_remain_unchanged(self):
        messages = request_messages(b"png", {"width":800,"height":480}, [], "", "notes")
        self.assertEqual(hashlib.sha256(messages[0]["content"].encode()).hexdigest(),
                         "c6328c5a929b6bd325005bfa4054800b3313ea1cc6c3e9f48b6393ad3ce3c287")
        self.assertEqual(json.loads(messages[1]["content"][0]["text"]), {
            "screenshot_width":800, "screenshot_height":480, "recent_actions":[], "persistent_notes":""})

    def test_efficiency_prompt_adds_budget_without_history_memory_leak(self):
        messages = request_messages(b"png", {"width":800,"height":480}, [], "SECRET CLUE", "history",
                                    {"actions_used":169,"actions_remaining":831})
        self.assertTrue(messages[0]["content"].endswith(EFFICIENCY_INSTRUCTION))
        state = json.loads(messages[1]["content"][0]["text"])
        self.assertEqual(state["actions_used"], 169)
        self.assertEqual(state["actions_remaining"], 831)
        self.assertNotIn("SECRET CLUE", json.dumps(messages))

    def test_api_adapter_preserves_model_and_records_usage(self):
        client = Mock()
        client.responses.parse.return_value = SimpleNamespace(id="test", status="completed", model="resolved-model", output_parsed=action(),
            usage=SimpleNamespace(model_dump=lambda: {"input_tokens": 80, "output_tokens": 20, "total_tokens":100}))
        _, record = decide(client, "requested-model", [], 32768, "max")
        self.assertEqual(client.responses.parse.call_args.kwargs["model"], "requested-model")
        self.assertFalse(client.responses.parse.call_args.kwargs["store"])
        self.assertEqual(client.responses.parse.call_args.kwargs["reasoning"], {"effort":"max"})
        self.assertEqual(client.responses.parse.call_args.kwargs["max_output_tokens"], 32768)
        self.assertEqual(record["usage"]["total_tokens"], 100)
        self.assertEqual(record["requested_model"], "requested-model")
        self.assertEqual(record["response_model"], "resolved-model")

    def test_scoring_requires_ending_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            (folder / "summary.json").write_text('{}')
            (folder / "rubric.json").write_text('{"milestones":["Door opens"]}')
            with patch("builtins.input", side_effect=["n", "", "y", ""]):
                with self.assertRaises(ValueError):
                    score(SimpleNamespace(run=d, rubric=str(folder / "rubric.json")))
            self.assertFalse((folder / "evaluation.json").exists())


class BrowserTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from playwright.sync_api import sync_playwright
        cls.p = sync_playwright().start()
        try:
            cls.browser = cls.p.chromium.launch(headless=True)
        except Exception:
            cls.p.stop()
            raise

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.p.stop()

    def test_pixels_click_drag_key_and_fresh_context(self):
        crop = {"x":100,"y":80,"width":600,"height":400}
        c = self.browser.new_context(viewport={"width":900,"height":600})
        page = c.new_page()
        page.goto((ROOT / "tests/fixture.html").as_uri())
        before = page.screenshot(clip=crop)
        execute(page, action(kind="click", x=250, y=180), crop)
        self.assertEqual(page.evaluate("localStorage.getItem('opened')"), "yes")
        self.assertNotEqual(before, page.screenshot(clip=crop))
        execute(page, action(kind="drag", x=50, y=50, end_x=100, end_y=90), crop)
        self.assertEqual(page.locator("canvas").get_attribute("data-down"), "no")
        execute(page, action(kind="key", key="ArrowLeft"), crop)
        self.assertEqual(page.locator("canvas").get_attribute("data-key"), "ArrowLeft")
        c.close()
        fresh = self.browser.new_context(viewport={"width":900,"height":600})
        page = fresh.new_page()
        page.goto((ROOT / "tests/fixture.html").as_uri())
        self.assertIsNone(page.evaluate("localStorage.getItem('opened')"))
        self.assertEqual(before, page.screenshot(clip=crop))
        fresh.close()


class RunTests(unittest.TestCase):
    def test_efficiency_budget_counts_executed_actions_across_resume(self):
        with tempfile.TemporaryDirectory() as directory:
            args = SimpleNamespace(mode="model", url=(ROOT / "tests/fixture.html").as_uri(),
                model="test-model", crop=[100,80,600,400], headless=True, skip_setup=True, output=directory,
                width=900,height=600,steps=2,minutes=1,token_budget=1000,max_output_tokens=100,
                history=12,settle_ms=50,condition="notes",effort="low",efficient=True)
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), \
                    patch("lakebench.__main__.decide", return_value=(action(), {"usage":{}})):
                run(args)
                folder = next(Path(directory).iterdir())
                first = json.loads((folder / "0000-request.json").read_text())["state"]
                second = json.loads((folder / "0001-request.json").read_text())["state"]
                self.assertEqual((first["actions_used"], first["actions_remaining"]), (0, 2))
                self.assertEqual((second["actions_used"], second["actions_remaining"]), (1, 1))
                args.resume_run = str(folder)
                args.steps = 1
                with patch("builtins.input", side_effect=lambda prompt: prompt.split("type '")[1].split("'")[0]):
                    run(args)
                resumed = next(path for path in Path(directory).iterdir() if path != folder)
                request = json.loads((resumed / "0000-request.json").read_text())
                self.assertEqual((request["state"]["actions_used"], request["state"]["actions_remaining"]), (2, 1))
                self.assertEqual(json.loads((resumed / "summary.json").read_text())["prior_actions"], 2)
                args.efficient = False
                with self.assertRaisesRegex(ValueError, "matching efficient prompt condition"):
                    run(args)

    def test_api_error_preserves_live_checkpoint(self):
        with tempfile.TemporaryDirectory() as d:
            args = SimpleNamespace(mode="model", url=(ROOT / "tests/fixture.html").as_uri(),
                model="gpt-6-astra", crop=[100,80,600,400], headless=True, skip_setup=True, output=d,
                width=900,height=600,steps=3,minutes=1,token_budget=1000,max_output_tokens=100,
                history=12,settle_ms=50,condition="notes",effort="high")
            responses = [(action(kind="click", x=250, y=180), {"usage":{}}), TimeoutError("simulated timeout")]
            with patch.dict(os.environ, {"OPENROUTER_API_KEY":"test-not-used"}), patch("lakebench.__main__.decide", side_effect=responses):
                with self.assertRaises(TimeoutError):
                    run(args)
            folder = next(Path(d).iterdir())
            self.assertEqual(json.loads((folder / "checkpoint.json").read_text())["actions_executed"], 1)
            self.assertTrue((folder / "final.png").exists())
            self.assertTrue((folder / "browser-storage.json").exists())

    def test_manual_run_logs_real_actions_and_never_verifies_claim(self):
        with tempfile.TemporaryDirectory() as d:
            args = SimpleNamespace(mode="manual", url=(ROOT / "tests/fixture.html").as_uri(),
                model=None, crop=[100,80,600,400], headless=True, skip_setup=True, output=d,
                width=900,height=600, steps=3,minutes=1,token_budget=1000,max_output_tokens=100,
                history=12,settle_ms=50,condition="notes",effort=None)
            with patch("builtins.input", side_effect=['{"kind":"click","x":250,"y":180}', '{"kind":"done"}']):
                run(args)
            folder = next(Path(d).iterdir())
            summary = json.loads((folder / "summary.json").read_text())
            self.assertEqual(summary["status"], "completion_claim_unverified")
            self.assertIsNone(summary["completion_verified"])
            self.assertEqual(summary["actions_executed"], 1)
            entries = [json.loads(line) for line in (folder / "steps.jsonl").read_text().splitlines()]
            self.assertNotEqual(entries[0]["before_sha256"], entries[0]["after_sha256"])
            self.assertTrue((folder / "replay.html").exists())
            # Rebuild the prior game state without asking the model to replay it.
            args.resume_run = str(folder)
            def resume_input(prompt):
                if "Compare restored.png" in prompt:
                    return prompt.split("type '")[1].split("'")[0]
                return '{"kind":"done"}'
            with patch("builtins.input", side_effect=resume_input):
                run(args)
            resumed = next(p for p in Path(d).iterdir() if p != folder)
            self.assertEqual((folder / "final.png").read_bytes(), (resumed / "initial.png").read_bytes())
            self.assertEqual(json.loads((resumed / "summary.json").read_text())["prior_actions"], 1)
            self.assertTrue((resumed / "browser-storage.json").exists())


if __name__ == "__main__":
    unittest.main()
