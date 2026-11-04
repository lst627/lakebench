import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from lakebench.outcome_detectors import (FEATURE_METHOD, annotations_from_detector,
                                         evaluate_frame, feature_distance, scan_episode,
                                         validate_detector, validate_separation)


def png(color, size=(800, 480)):
    buffer = io.BytesIO()
    Image.new("RGB", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def write(path, data):
    path.write_bytes(data)
    return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest()}


class OutcomeDetectorTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.positive = png((220, 40, 40))
        self.negative = png((240, 240, 240))
        self.look_alike = png((10, 10, 10))
        self.frame = self.root / "frame.png"
        self.frame.write_bytes(self.positive)

    def spec(self, threshold=0.2, negatives=True):
        examples = {"completion": {"positive": [write(self.frame, self.positive)]}}
        if negatives:
            examples["completion"]["negative"] = [write(self.root / "neg.png", self.negative)]
            examples["completion"]["look_alike"] = [write(self.root / "look.png", self.look_alike)]
        return {
            "schema_version": 1,
            "id": "fixture-detector",
            "version": "0.1.0-draft",
            "game": "Fixture",
            "rubric_id": "fixture-rubric",
            "rubric_version": "0.1.0-draft",
            "feature": FEATURE_METHOD,
            "milestones": [],
            "completion": {"id": "ending", "regions": [[0, 0, 800, 480]],
                           "templates": [list(self.positive_region())],
                           "threshold": threshold, "negative_validated": negatives},
            "examples": examples,
        }

    def positive_region(self):
        from lakebench.outcome_detectors import _region_bytes
        return _region_bytes(self.positive, [[0, 0, 800, 480]])[0]

    def test_region_features_are_fixed_length(self):
        from lakebench.outcome_detectors import _region_bytes
        features = _region_bytes(self.positive, [[0, 0, 800, 480]])
        self.assertEqual(len(features), 1)
        self.assertEqual(len(features[0]), 210)

    def test_wrong_crop_is_rejected(self):
        from lakebench.outcome_detectors import _region_bytes
        with self.assertRaises(ValueError):
            _region_bytes(png((0, 0, 0), size=(640, 480)), [[0, 0, 640, 480]])

    def test_feature_distance_is_zero_for_identity(self):
        feature = list(self.positive_region())
        self.assertEqual(feature_distance(feature, feature), 0.0)

    def test_evaluate_frame_matches_positive_and_rejects_negative(self):
        entry = validate_detector(self.spec())[1]
        self.assertTrue(evaluate_frame(self.positive, entry)["matched"])
        self.assertFalse(evaluate_frame(self.negative, entry)["matched"])

    def test_validate_separation_reports_margin(self):
        report = validate_separation(self.spec(), repository=self.root)
        self.assertTrue(report["negative_validated"])
        example = report["examples"]["completion"]
        self.assertEqual(example["maximum_positive_distance"], 0.0)
        self.assertGreater(example["minimum_negative_distance"], 0.2)
        self.assertGreater(example["margin"], 0)

    def test_validate_separation_rejects_unseparated_examples(self):
        spec = self.spec(threshold=0.99)
        with self.assertRaises(ValueError):
            validate_separation(spec, repository=self.root)

    def test_example_hash_mismatch_is_rejected(self):
        spec = self.spec()
        spec["examples"]["completion"]["positive"][0]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            validate_separation(spec, repository=self.root)

    def test_threshold_must_be_a_fraction(self):
        for bad in (0, 1, 1.5, -0.1, "0.2", True):
            spec = self.spec()
            spec["completion"]["threshold"] = bad
            with self.assertRaises(ValueError):
                validate_detector(spec)

    def test_scan_credits_first_matching_frame_and_verifies_hashes(self):
        records = []
        for index, data in enumerate([self.negative, self.positive, self.positive]):
            name = f"{index:04d}-after.png"
            path = self.root / name
            path.write_bytes(data)
            records.append((self.root, {"after": name, "after_sha256": hashlib.sha256(data).hexdigest()}))
        scan = scan_episode(self.spec(), self.root, records, include_final=False)
        self.assertEqual(scan["completion"]["status"], "verified")
        self.assertEqual(scan["completion"]["action"], 2)
        self.assertTrue(scan["completion"]["first_action_exact"])

    def test_scan_rejects_a_tampered_recorded_frame(self):
        path = self.root / "0000-after.png"
        path.write_bytes(self.positive)
        records = [(self.root, {"after": path.name, "after_sha256": "0" * 64})]
        with self.assertRaises(ValueError):
            scan_episode(self.spec(), self.root, records, include_final=False)

    def test_missing_match_is_unknown_without_validated_negatives(self):
        records = []
        name = "0000-after.png"
        (self.root / name).write_bytes(self.negative)
        records.append((self.root, {"after": name, "after_sha256": hashlib.sha256(self.negative).hexdigest()}))
        scan = scan_episode(self.spec(negatives=False), self.root, records, include_final=False)
        self.assertEqual(scan["completion"]["status"], "unknown")

    def test_missing_match_is_not_achieved_with_validated_negatives(self):
        records = []
        name = "0000-after.png"
        (self.root / name).write_bytes(self.negative)
        records.append((self.root, {"after": name, "after_sha256": hashlib.sha256(self.negative).hexdigest()}))
        scan = scan_episode(self.spec(), self.root, records, include_final=False)
        self.assertEqual(scan["completion"]["status"], "not_achieved")
        self.assertIn("reason", scan["completion"])

    def test_external_template_file_binds_to_hash(self):
        template_path = self.root / "templates.json"
        template_path.write_text(json.dumps({"milestone": "ending", "templates": [list(self.positive_region())]}))
        spec = self.spec()
        spec["completion"].pop("templates")
        spec["completion"]["template_file"] = {"path": template_path.name,
                                               "sha256": hashlib.sha256(template_path.read_bytes()).hexdigest()}
        entry = validate_detector(spec, base_dir=self.root)[1]
        self.assertTrue(evaluate_frame(self.positive, entry)["matched"])
        spec["completion"]["template_file"]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            validate_detector(spec, base_dir=self.root)

    def test_template_base_separates_templates_from_example_frames(self):
        templates_dir = self.root / "templates"
        templates_dir.mkdir()
        template_path = templates_dir / "templates.json"
        template_path.write_text(json.dumps({"milestone": "ending", "templates": [list(self.positive_region())]}))
        examples_dir = self.root / "examples"
        examples_dir.mkdir()
        spec = self.spec()
        spec["completion"].pop("templates")
        spec["completion"]["template_file"] = {
            "path": "templates.json",
            "sha256": hashlib.sha256(template_path.read_bytes()).hexdigest()}
        spec["examples"]["completion"] = {
            "positive": [write(examples_dir / "pos.png", self.positive)],
            "negative": [write(examples_dir / "neg.png", self.negative)],
            "look_alike": [write(examples_dir / "look.png", self.look_alike)]}
        report = validate_separation(spec, repository=examples_dir, template_base=templates_dir)
        self.assertTrue(report["negative_validated"])

    def test_annotations_feed_the_existing_metrics_schema(self):
        records = []
        name = "0000-after.png"
        (self.root / name).write_bytes(self.positive)
        records.append((self.root, {"after": name, "after_sha256": hashlib.sha256(self.positive).hexdigest()}))
        scan = scan_episode(self.spec(), self.root, records, include_final=False)
        annotations = annotations_from_detector(self.spec(), scan, len(records))
        self.assertEqual(annotations["rubric_id"], "fixture-rubric")
        self.assertEqual(annotations["completion"]["verified"], True)
        self.assertEqual(annotations["completion"]["evidence"]["image"], name)
        self.assertEqual(annotations["review_provenance"]["kind"], "rule_based_outcome_detector")


class DetectorMetricsIntegrationTests(unittest.TestCase):
    """The detector output must feed the existing outcome scorer unchanged."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.positive = png((220, 40, 40))
        self.negative = png((240, 240, 240))
        (self.root / "frame.png").write_bytes(self.positive)

    def _spec(self):
        from lakebench.outcome_detectors import _region_bytes
        return {
            "schema_version": 1,
            "id": "fixture-detector",
            "version": "0.1.0-draft",
            "game": "Fixture",
            "rubric_id": "fixture-rubric",
            "rubric_version": "1",
            "milestones": [],
            "completion": {"id": "ending", "regions": [[0, 0, 800, 480]],
                           "templates": [list(_region_bytes(self.positive, [[0, 0, 800, 480]])[0])],
                           "threshold": 0.2, "negative_validated": True},
        }

    def test_scorer_accepts_detector_annotations_and_verifies_completion(self):
        from lakebench.metrics import compute_metrics
        from lakebench.outcome_detectors import annotations_from_detector, scan_episode
        rubric = {"schema_version": 1, "id": "fixture-rubric", "version": "1", "game": "Fixture",
                  "milestones": [{"id": "ending", "criterion": "ending reached", "weight": 1}]}
        records = []
        for index, data in enumerate([self.negative, self.positive]):
            name = f"{index:04d}-after.png"
            (self.root / name).write_bytes(data)
            records.append((self.root, {"after": name, "after_sha256": hashlib.sha256(data).hexdigest()}))
        scan = scan_episode(self._spec(), self.root, records, include_final=False)
        annotations = annotations_from_detector(self._spec(), scan, len(records))
        annotations["milestones"] = {}
        result = compute_metrics(rubric, annotations, self.root, records, len(records), self.root)
        self.assertTrue(result["completion"]["verified"])
        self.assertEqual(result["completion"]["actions_to_verified_completion"], 2)
        self.assertEqual(result["reviewer"], annotations["reviewer"])


class PublishedDetectorSpecTests(unittest.TestCase):
    """Guard the publication boundary for the shipped detector spec."""

    def spec_path(self):
        return Path(__file__).resolve().parents[1] / "rubrics" / "core-five-v1-draft" / "outcome-detector-the-lake.json"

    def test_shipped_spec_embeds_no_game_pixels(self):
        spec = json.loads(self.spec_path().read_text())
        self.assertNotIn("templates", spec["completion"])
        self.assertIn("template_file", spec["completion"])
        self.assertEqual(spec["completion"]["template_file"]["sha256"], "8f4afd391018c9678483a0d08247b97e44c48b8c8e7431bd2c950a69fc95ce2b")
        self.assertNotIn("examples", spec)  # example frames are private

    def test_shipped_spec_declares_a_runtime_template_that_is_not_bundled(self):
        # The template file holds game-derived pixels and must not ship with the
        # source release, so a relative reference cannot be resolved without an
        # explicit runtime base directory.
        spec = json.loads(self.spec_path().read_text())
        with self.assertRaises(ValueError):
            validate_detector(spec)
        root = Path(__file__).resolve().parents[1]
        if (root / spec["completion"]["template_file"]["path"]).is_file():
            milestones, completion = validate_detector(spec, base_dir=root)
            self.assertEqual(milestones, [])
            self.assertEqual(completion["id"], "ending")
            self.assertGreater(completion["threshold"], 0)


if __name__ == "__main__":
    unittest.main()
