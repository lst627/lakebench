"""Make a read-only scoring view of a resumed episode's recorded frames.

The outcome judge expects one sequential ``steps.jsonl`` and numbered after
frames. A resumed episode has those in separate immutable run directories.
This module verifies each segment, then copies its frames into a derived view;
it never edits the source runs or supplies new game observations.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from pathlib import Path

from .ancestry import resume_sources
from .outcome_judge import verify_run_frames


MATCH_FIELDS = (
    "url", "model", "provider_only", "harness", "effort", "condition",
    "efficient", "invalid_action_policy", "explicit_action_schema",
    "token_limit_feedback", "max_output_tokens", "history", "crop",
    "width", "height", "settle_ms", "memory", "setup_target",
)
FINAL_STATUSES = {
    "action_budget", "completion_claim_unverified", "model_no_action", "no_action",
    "decision_budget", "estimated_cost_budget", "weighted_token_budget",
    "local_success", "blocked",
}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compose(run: Path, output: Path) -> dict:
    """Validate and copy a terminal run's segments into one scoring trajectory."""
    run, output = Path(run).resolve(), Path(output).resolve()
    if output.exists():
        raise FileExistsError(f"Scoring view already exists: {output}")
    chain = resume_sources(run)
    if len(chain) < 2:
        raise ValueError("Scoring view requires a resumed run")
    original_config = chain[0][1]
    rows_with_sources = []
    segments = []
    summaries = []
    for index, (segment, config) in enumerate(chain):
        if any(config.get(key) != original_config.get(key) for key in MATCH_FIELDS):
            raise ValueError(f"Scoring view mixes player or environment settings: {segment}")
        summary_path = segment / "summary.json"
        summary = json.loads(summary_path.read_text())
        summaries.append(summary)
        status = summary.get("status")
        if index < len(chain) - 1 and status not in {"error", "interrupted"}:
            raise ValueError(f"Cannot extend a model-terminal segment: {segment} ({status})")
        if index == len(chain) - 1 and status not in FINAL_STATUSES:
            raise ValueError(f"Final segment is not a model-terminal episode: {segment} ({status})")
        count = verify_run_frames(segment)
        rows = [json.loads(line) for line in (segment / "steps.jsonl").read_text().splitlines() if line.strip()]
        if count != len(rows) or count != summary.get("decisions_received"):
            raise ValueError(f"Decision count differs from saved frames or summary: {segment}")
        for local_step, row in enumerate(rows):
            if row.get("step") != local_step:
                raise ValueError(f"Nonsequential step {local_step} in {segment}")
            for role in ("before", "after"):
                name = row.get(role)
                expected = f"{local_step:04d}-{role}.png"
                if name != expected or digest(segment / expected) != row.get(f"{role}_sha256"):
                    raise ValueError(f"Missing or changed {role} frame at {segment}/{expected}")
            rows_with_sources.append((segment, row))
        segments.append({
            "run": str(segment), "status": status, "decisions": count,
            "steps_sha256": digest(segment / "steps.jsonl"),
            "summary_sha256": digest(summary_path),
            "first_decision": len(rows_with_sources) - count,
        })
    if len(rows_with_sources) > original_config.get("steps", 0):
        raise ValueError("Resumed episode exceeds the original decision allowance")
    output.mkdir(parents=True, exist_ok=False)
    combined = []
    for step, (segment, row) in enumerate(rows_with_sources):
        item = dict(row)
        item["step"] = step
        for role in ("before", "after"):
            name = f"{step:04d}-{role}.png"
            shutil.copyfile(segment / row[role], output / name)
            if digest(output / name) != row[f"{role}_sha256"]:
                raise ValueError(f"Copied {role} frame changed at decision {step}")
            item[role] = name
        combined.append(item)
    (output / "steps.jsonl").write_text("".join(json.dumps(row, sort_keys=True) + "\n" for row in combined))
    config = dict(chain[-1][1])
    config.pop("resume_run", None)
    config["steps"] = original_config["steps"]
    config["output"] = str(output)
    config["scoring_view"] = True
    (output / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    known_costs = [summary.get("estimated_cost_usd") for summary in summaries]
    summary = {
        "status": summaries[-1]["status"], "decisions_received": len(combined),
        "actions_executed": sum(s.get("actions_executed", 0) for s in summaries),
        "estimated_cost_usd": (sum(known_costs) if all(c is not None for c in known_costs) else None),
        "scoring_view": True,
    }
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    manifest = {
        "schema_version": 1, "kind": "resumed_episode_scoring_view",
        "terminal_run": str(run), "decisions": len(combined), "segments": segments,
        "combined_steps_sha256": digest(output / "steps.jsonl"),
    }
    (output / "view-manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if verify_run_frames(output) != len(combined):
        raise ValueError("Composed scoring view failed frame verification")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="Terminal continuation directory")
    parser.add_argument("--output", type=Path, required=True, help="New derived scoring-view directory")
    args = parser.parse_args()
    result = compose(args.run, args.output)
    print(json.dumps({"decisions": result["decisions"],
                      "segments": len(result["segments"]),
                      "combined_steps_sha256": result["combined_steps_sha256"]}))


if __name__ == "__main__":
    main()
