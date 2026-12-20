import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from lakebench.metrics import compute_metrics, load_trajectory, validate_rubric


class MetricsTests(unittest.TestCase):
    def test_shipped_rubrics_are_valid_and_total_one_hundred(self):
        root = Path(__file__).resolve().parent.parent / "rubrics"
        rubrics = sorted(root.glob("*.json"))
        self.assertGreaterEqual(len(rubrics), 3)
        identities = []
        for path in rubrics:
            rubric = json.loads(path.read_text())
            milestones = validate_rubric(rubric)
            self.assertEqual(sum(milestone["weight"] for milestone in milestones), 100)
            identities.append(rubric["id"])
        self.assertEqual(len(set(identities)), len(identities))

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.folder = Path(self.directory.name)
        self.records = []
        for index in range(4):
            name = f"{index:04d}-after.png"
            data = f"fixture-{index}".encode()
            (self.folder / name).write_bytes(data)
            self.records.append((self.folder, {"step": index, "after": name,
                "after_sha256": hashlib.sha256(data).hexdigest()}))
        self.rubric = {"schema_version": 1, "id": "fixture", "version": "1", "game": "Fixture",
                      "milestones": [{"id": "key", "criterion": "key collected", "weight": 1},
                                     {"id": "door", "criterion": "door unlocked", "weight": 3}]}
        self.annotations = {"rubric_id": "fixture", "rubric_version": "1", "reviewer": "test reviewer",
                            "reviewed_through_action": 4, "milestones": {}}

    def score(self, budget=4):
        return compute_metrics(self.rubric, self.annotations, self.folder, self.records, budget)

    def test_unknown_is_interval_not_failure(self):
        result = self.score()
        self.assertEqual(result["progress_at_review"], {"lower_percent": 0, "upper_percent": 100})
        self.assertEqual(result["review_coverage_percent"], 0)
        self.assertIsNone(result["completion"]["verified"])

    def test_weighted_progress_and_exact_auc(self):
        self.annotations["milestones"] = {
            "key": {"status": "achieved", "evidence": {"action": 2, "image": "0001-after.png"}, "first_action_exact": True},
            "door": {"status": "not_achieved", "reason": "Reviewed all actions; lock remains closed."}}
        result = self.score()
        self.assertEqual(result["progress_at_review"]["lower_percent"], 25)
        self.assertEqual(result["progress_auc"], {"lower_percent": 18.75, "upper_percent": 18.75})
        self.assertEqual(result["review_coverage_percent"], 100)

    def test_nonexact_timing_and_unused_budget(self):
        self.annotations["milestones"]["key"] = {"status": "achieved", "evidence": {"action": 4, "image": "0003-after.png"}}
        result = self.score(budget=10)
        self.assertAlmostEqual(result["progress_auc"]["lower_percent"], 17.5)
        self.assertEqual(result["progress_auc"]["upper_percent"], 100)

    def test_repeated_evidence_does_not_create_new_milestones(self):
        self.annotations["milestones"]["key"] = {"status": "achieved", "evidence": {"action": 2, "image": "0001-after.png"}}
        self.assertEqual(self.score()["progress_at_review"]["lower_percent"], 25)
        self.annotations["milestones"]["key_again"] = self.annotations["milestones"]["key"]
        with self.assertRaises(ValueError):
            self.score()

    def test_reject_missing_wrong_tampered_and_out_of_range_evidence(self):
        for evidence in ({}, {"action": 2, "image": "0000-after.png"},
                         {"action": 5, "image": "0004-after.png"}, {"action": True, "image": "0000-after.png"},
                         {"action": 2, "image": "../0001-after.png"}):
            self.annotations["milestones"]["key"] = {"status": "achieved", "evidence": evidence}
            with self.assertRaises(ValueError):
                self.score()
        self.annotations["milestones"]["key"]["evidence"] = {"action": 2, "image": "0001-after.png"}
        (self.folder / "0001-after.png").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "hash"):
            self.score()

    def test_reject_invalid_weights_duplicate_ids_and_versions(self):
        for weight in (0, -1, float("nan"), float("inf"), True):
            self.rubric["milestones"][0]["weight"] = weight
            with self.assertRaises(ValueError):
                validate_rubric(self.rubric)
        self.rubric["milestones"][0]["weight"] = 1
        self.rubric["milestones"][1]["id"] = "key"
        with self.assertRaises(ValueError):
            validate_rubric(self.rubric)

    def test_completion_requires_evidence_and_explanation(self):
        self.annotations["completion"] = {"verified": True}
        with self.assertRaises(ValueError):
            self.score()
        self.annotations["completion"].update(evidence={"action": 4, "image": "0003-after.png"}, reason="Ending card visible.")
        self.assertEqual(self.score()["completion"]["actions_to_verified_completion"], 4)

    def test_partial_review_is_not_final_score(self):
        self.annotations["reviewed_through_action"] = 2
        result = self.score()
        self.assertFalse(result["review_complete"])
        self.assertEqual(result["progress_auc"]["upper_percent"], 100)

    def test_final_frame_can_verify_ending_without_an_extra_action(self):
        (self.folder / "final.png").write_bytes(b"ending frame")
        self.annotations["completion"] = {"verified": True, "reason": "Ending visible after final animation.",
                                          "evidence": {"action": 4, "image": "final.png"}}
        result = compute_metrics(self.rubric, self.annotations, self.folder, self.records, 4, self.folder)
        self.assertEqual(result["completion"]["actions_to_verified_completion"], 4)
        self.assertFalse(result["completion"]["evidence"]["hash_verified_against_log"])
        self.annotations["completion"]["evidence"]["action"] = 3
        with self.assertRaises(ValueError):
            compute_metrics(self.rubric, self.annotations, self.folder, self.records, 4, self.folder)

    def test_resume_combines_successful_actions_only(self):
        child = self.folder / "child"
        child.mkdir()
        (self.folder / "config.json").write_text('{}')
        (child / "config.json").write_text(json.dumps({"resume_run": str(self.folder)}))
        (self.folder / "steps.jsonl").write_text(json.dumps(self.records[0][1]) + '\n' + json.dumps({"error": "timeout"}) + '\n')
        (child / "steps.jsonl").write_text(json.dumps(self.records[1][1]) + '\n')
        initial, records = load_trajectory(child)
        self.assertEqual(initial, self.folder)
        self.assertEqual(len(records), 2)

    def test_trajectory_scan_does_not_require_browser_transport(self):
        (self.folder / 'config.json').write_text('{}')
        (self.folder / 'steps.jsonl').write_text('')
        code = (
            'import sys; sys.modules["httpx2"] = None; '
            'from lakebench.metrics import load_trajectory; '
            'from pathlib import Path; '
            f'assert load_trajectory(Path({str(self.folder)!r}))[1] == []; '
            'assert "lakebench.__main__" not in sys.modules'
        )
        result = subprocess.run([sys.executable, '-c', code],
                                cwd=Path(__file__).resolve().parent.parent,
                                text=True, capture_output=True, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_exported_ancestry_requires_explicit_root_and_preserves_config(self):
        root = self.folder / 'export'
        parent = root / 'original' / '20261011-parent'
        child = root / 'recovery' / '20261011-child'
        parent.mkdir(parents=True)
        child.mkdir(parents=True)
        remote_source = '/unavailable/cluster/runs/original/20261011-parent'
        raw = json.dumps({'resume_run':remote_source})
        (parent/'config.json').write_text('{}')
        (child/'config.json').write_text(raw)
        (parent/'steps.jsonl').write_text(json.dumps(self.records[0][1])+'\n')
        (child/'steps.jsonl').write_text(json.dumps(self.records[1][1])+'\n')
        with self.assertRaises(FileNotFoundError):
            load_trajectory(child)
        initial, records = load_trajectory(child, root)
        self.assertEqual(initial, parent)
        self.assertEqual([source for source, _ in records], [parent, child])
        self.assertEqual((child/'config.json').read_text(), raw)
        (parent/'config.json').write_text(json.dumps({'resume_run':'/remote/recovery/20261011-child'}))
        with self.assertRaisesRegex(ValueError, 'Cycle'):
            load_trajectory(child, root)

    def test_exported_ancestor_symlink_cannot_escape_root(self):
        root = self.folder / 'export'
        child = root / 'recovery' / '20261011-child'
        child.mkdir(parents=True)
        (root/'outside').symlink_to(self.folder, target_is_directory=True)
        (child/'config.json').write_text(json.dumps({'resume_run':'/remote/outside/run'}))
        with self.assertRaisesRegex(ValueError, 'escapes'):
            load_trajectory(child, root)


if __name__ == "__main__":
    unittest.main()
