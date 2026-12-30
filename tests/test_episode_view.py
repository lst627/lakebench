import hashlib
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path

from PIL import Image

from lakebench.episode_view import compose
from lakebench.outcome_judge import verify_run_frames
from lakebench.package_judge_bundle import build


class ResumedEpisodeViewTests(unittest.TestCase):
    def make_segment(self, root, name, count, *, parent=None, status="interrupted"):
        run = root / name
        run.mkdir()
        config = {"url": "https://example.invalid/game", "model": "openai/test",
                  "provider_only": "openai", "harness": "paradigm3", "steps": 3}
        if parent is not None:
            config["resume_run"] = str(parent)
        (run / "config.json").write_text(json.dumps(config))
        (run / "summary.json").write_text(json.dumps({"status": status, "decisions_received": count,
                                                        "estimated_cost_usd": 0.01}))
        rows = []
        for step in range(count):
            row = {"step": step}
            for role in ("before", "after"):
                name = f"{step:04d}-{role}.png"
                stream = BytesIO()
                Image.new("RGB", (2, 2), (step, 0 if role == "before" else 100,
                                         0 if parent is None else 100)).save(stream, format="PNG")
                frame = stream.getvalue()
                (run / name).write_bytes(frame)
                row[role] = name
                row[f"{role}_sha256"] = hashlib.sha256(frame).hexdigest()
            rows.append(row)
        (run / "steps.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))
        return run

    def test_composes_verified_frames_without_changing_sources(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self.make_segment(root, "source", 2)
            child = self.make_segment(root, "child", 1, parent=source, status="action_budget")
            original = (source / "steps.jsonl").read_bytes()
            view = root / "view"
            manifest = compose(child, view)
            self.assertEqual(manifest["decisions"], 3)
            self.assertEqual(verify_run_frames(view), 3)
            self.assertFalse((view / "0002-after.png").is_symlink())
            self.assertEqual(json.loads((view / "config.json").read_text())["steps"], 3)
            self.assertNotIn("resume_run", json.loads((view / "config.json").read_text()))
            self.assertEqual(json.loads((view / "summary.json").read_text())["estimated_cost_usd"], 0.02)
            self.assertEqual(json.loads((view / "steps.jsonl").read_text().splitlines()[-1])["step"], 2)
            self.assertEqual((source / "steps.jsonl").read_bytes(), original)
            with self.assertRaises(FileExistsError):
                compose(child, view)

    def test_rejects_changed_source_frame(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self.make_segment(root, "source", 2)
            child = self.make_segment(root, "child", 1, parent=source, status="blocked")
            (source / "0001-before.png").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "before frame"):
                compose(child, root / "view")
            self.assertFalse((root / "view").exists())

    def test_rejects_terminal_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self.make_segment(root, "source", 2, status="blocked")
            child = self.make_segment(root, "child", 1, parent=source, status="action_budget")
            with self.assertRaisesRegex(ValueError, "model-terminal segment"):
                compose(child, root / "view")

    def test_process_judge_uses_one_combined_trajectory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self.make_segment(root, "source", 2)
            child = self.make_segment(root, "child", 1, parent=source, status="blocked")
            view = root / "view"
            compose(child, view)
            item = {"id": "view", "game": "the-mill", "run": str(view),
                    "rubric": "rubrics/core-five-v1-draft/the-mill.json"}
            repository = Path(__file__).resolve().parents[1]
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"evaluation_scope": "fixture", "runs": [item]}))
            bundle = build(manifest, root, repository, root / "bundle")
            self.assertEqual(bundle["cases"][0]["stats"]["returned_decisions"], 3)
            self.assertEqual(len(bundle["cases"][0]["sources"]), 1)
            self.assertEqual(len(json.loads((view / "view-manifest.json").read_text())["segments"]), 2)

    def test_no_action_is_a_terminal_model_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self.make_segment(root, "source", 2)
            child = self.make_segment(root, "child", 1, parent=source, status="no_action")
            view = root / "view"
            self.assertEqual(compose(child, view)["decisions"], 3)
            item = {"id": "view", "game": "the-mill", "run": str(view),
                    "rubric": "rubrics/core-five-v1-draft/the-mill.json"}
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"runs": [item]}))
            bundle = build(manifest, root, Path(__file__).resolve().parents[1], root / "bundle")
            self.assertEqual(bundle["cases"][0]["phase"], "no_action")

    def test_upstream_weighted_token_ceiling_is_terminal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = self.make_segment(root, "source", 2)
            child = self.make_segment(root, "child", 1, parent=source,
                                      status="weighted_token_budget")
            view = root / "view"
            self.assertEqual(compose(child, view)["decisions"], 3)
            item = {"id": "view", "game": "the-mill", "run": str(view),
                    "rubric": "rubrics/core-five-v1-draft/the-mill.json"}
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps({"runs": [item]}))
            bundle = build(manifest, root, Path(__file__).resolve().parents[1], root / "bundle")
            self.assertEqual(bundle["cases"][0]["phase"], "weighted_token_budget")
