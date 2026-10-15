import argparse
import hashlib
import json
import math
from pathlib import Path


def validate_rubric(rubric):
    if rubric.get("schema_version") != 1:
        raise ValueError("Expected rubric schema_version 1")
    for field in ("id", "version", "game"):
        if not isinstance(rubric.get(field), str) or not rubric[field].strip():
            raise ValueError(f"Rubric needs a nonempty {field}")
    milestones = rubric.get("milestones", [])
    if not milestones:
        raise ValueError("Rubric needs milestones")
    seen = set()
    for milestone in milestones:
        identity = milestone.get("id")
        weight = milestone.get("weight")
        if not isinstance(identity, str) or not identity or identity in seen:
            raise ValueError("Milestone IDs must be nonempty and unique")
        seen.add(identity)
        if isinstance(weight, bool) or not isinstance(weight, (int, float)) or not math.isfinite(weight) or weight <= 0:
            raise ValueError("Milestone weights must be positive finite numbers")
        if not milestone.get("criterion"):
            raise ValueError("Each milestone needs an observable criterion")
    return milestones


def load_trajectory(folder, artifact_root=None):
    from .__main__ import resume_sources

    sources = resume_sources(folder, artifact_root) if (folder / "config.json").exists() else [(folder.resolve(), {})]
    records = []
    for source, config in sources:
        for line in (source / "steps.jsonl").read_text().splitlines():
            entry = json.loads(line)
            if entry.get("decision_recorded") and (not entry.get("after") or entry.get("execution_uncertain")):
                raise ValueError("Trajectory contains a decision with uncertain execution or missing evidence")
            if entry.get("after") and not entry.get("error"):
                records.append((source, entry))
    return sources[0][0], records


def verify_evidence(evidence, initial_folder, records, reviewed_through, final_folder=None):
    action = evidence.get("action")
    if type(action) is not int or not 0 <= action <= reviewed_through:
        raise ValueError("Evidence action must be within the reviewed trajectory")
    if evidence.get("image") == "final.png" and action == len(records) and final_folder is not None:
        folder, expected, recorded_hash = final_folder, "final.png", None
    elif action == 0:
        folder, expected, recorded_hash = initial_folder, "initial.png", None
    else:
        folder, entry = records[action - 1]
        expected, recorded_hash = entry["after"], entry.get("after_sha256")
    image = evidence.get("image")
    if image != expected or Path(image).name != image or Path(image).suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        raise ValueError("Evidence must reference the recorded image for that action")
    path = (folder / image).resolve()
    if not path.is_relative_to(folder.resolve()) or not path.is_file():
        raise ValueError("Evidence image is missing or escapes the run directory")
    actual_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    if recorded_hash is not None and actual_hash != recorded_hash:
        raise ValueError("Evidence image does not match its recorded hash")
    return {"action": action, "source_run": folder.name, "image": image, "sha256": actual_hash,
            "hash_verified_against_log": recorded_hash is not None}


def compute_metrics(rubric, annotations, initial_folder, records, budget, final_folder=None):
    milestones = validate_rubric(rubric)
    if type(budget) is not int or budget < 1 or len(records) > budget:
        raise ValueError("Budget must be positive and cover the executed trajectory")
    if annotations.get("rubric_id") != rubric["id"] or annotations.get("rubric_version") != rubric["version"]:
        raise ValueError("Annotation rubric identity/version mismatch")
    if not isinstance(annotations.get("reviewer"), str) or not annotations["reviewer"].strip():
        raise ValueError("Annotations must identify the reviewer")
    reviewed = annotations.get("reviewed_through_action")
    if type(reviewed) is not int or not 0 <= reviewed <= len(records):
        raise ValueError("Invalid reviewed_through_action")
    decisions = annotations.get("milestones", {})
    if not isinstance(decisions, dict) or set(decisions) - {milestone["id"] for milestone in milestones}:
        raise ValueError("Annotations contain invalid milestone IDs")
    total_weight = sum(milestone["weight"] for milestone in milestones)
    achieved_weight = unknown_weight = auc_lower = auc_upper = 0.0
    results = []
    for milestone in milestones:
        decision = decisions.get(milestone["id"], {"status": "unknown"})
        status = decision.get("status")
        if status not in {"achieved", "not_achieved", "unknown"}:
            raise ValueError("Milestone status must be achieved, not_achieved, or unknown")
        weight = milestone["weight"]
        result = {"id": milestone["id"], "weight": weight, "status": status}
        if status == "achieved":
            evidence = verify_evidence(decision.get("evidence", {}), initial_folder, records, reviewed, final_folder)
            exact = decision.get("first_action_exact", False)
            if type(exact) is not bool:
                raise ValueError("first_action_exact must be boolean")
            achieved_weight += weight
            contribution = weight * (budget - max(1, evidence["action"]) + 1) / budget
            auc_lower += contribution
            auc_upper += contribution if exact else weight
            result.update(evidence=evidence, first_action_exact=exact)
        elif status == "unknown":
            unknown_weight += weight
            auc_upper += weight
        elif not decision.get("reason"):
            raise ValueError("not_achieved needs a review rationale, not an inventory absence guess")
        if decision.get("reason"):
            result["reason"] = decision["reason"]
        results.append(result)
    completion = annotations.get("completion", {"verified": None})
    if completion.get("verified") is not None and type(completion["verified"]) is not bool:
        raise ValueError("Completion verified must be true, false, or null")
    completion_result = {"verified": completion.get("verified")}
    if completion_result["verified"] is True:
        completion_result["evidence"] = verify_evidence(completion.get("evidence", {}), initial_folder, records, reviewed, final_folder)
        if not completion.get("reason"):
            raise ValueError("Verified completion needs an explanation of ending evidence")
        completion_result["reason"] = completion["reason"]
        completion_result["actions_to_verified_completion"] = completion_result["evidence"]["action"]
    if reviewed < len(records):
        auc_upper = total_weight
    scale = 100 / total_weight
    return {
        "schema_version": 1, "metric_version": "1.1.0", "rubric_id": rubric["id"],
        "rubric_version": rubric["version"], "rubric_status": rubric.get("status", "draft"),
        "reviewer": annotations["reviewer"], "action_budget": budget,
        "executed_actions": sum(entry.get("executed", True) is True for _, entry in records),
        "decision_turns": len(records), "invalid_actions": sum(bool(entry.get("action_error")) for _, entry in records),
        "budget_unit": "decision_turns" if any(entry.get("decision_recorded") for _, entry in records) else "executed_actions",
        "reviewed_through_action": reviewed, "review_complete": reviewed == len(records),
        "progress_at_review": {"lower_percent": scale * achieved_weight,
                               "upper_percent": scale * (achieved_weight + unknown_weight)},
        "review_coverage_percent": scale * (total_weight - unknown_weight),
        "progress_auc": {"lower_percent": scale * auc_lower, "upper_percent": scale * auc_upper},
        "completion": completion_result, "milestones": results,
        "limitations": ["Evidence files and hashes are validated; semantic correctness depends on the reviewer.",
                        "Unknown is not failure. Partial review is not a final run score.",
                        "AUC carries verified progress through unused budget; it does not simulate unexecuted actions.",
                        "AUC timing is an interval unless first-achievement actions are verified exactly."]}


def terminal_run_status(folder):
    summary_path = folder / 'summary.json'
    if summary_path.exists():
        return json.loads(summary_path.read_text()).get('status')
    from .audit import audit_run
    audit = audit_run(folder)
    if not audit['integrity_verified']:
        raise ValueError('Interrupted prefix must pass an evidence audit before scoring')
    return audit['stop_reason']


def main():
    parser = argparse.ArgumentParser(description="Score externally reviewed milestone evidence without model-claim credit")
    parser.add_argument("run", type=Path)
    parser.add_argument("--rubric", type=Path, required=True)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--budget", type=int, required=True)
    parser.add_argument("--artifact-root", type=Path, help="Explicit exported TRIAL/RUN root for relocated resume ancestry; never edit original configs")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    destination = args.output or args.run / "metrics-v1.json"
    if destination.exists():
        parser.error("Output already exists; preserve previous evaluations and choose a new path")
    rubric_bytes = args.rubric.read_bytes()
    annotation_bytes = args.annotations.read_bytes()
    initial_folder, records = load_trajectory(args.run, args.artifact_root)
    result = compute_metrics(json.loads(rubric_bytes), json.loads(annotation_bytes), initial_folder, records, args.budget, args.run)
    result["rubric_sha256"] = hashlib.sha256(rubric_bytes).hexdigest()
    result["annotations_sha256"] = hashlib.sha256(annotation_bytes).hexdigest()
    result["run_status"] = terminal_run_status(args.run)
    with destination.open("x") as output:
        output.write(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(destination.resolve())


if __name__ == "__main__":
    main()
