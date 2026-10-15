import argparse
import json
from pathlib import Path

from .config import create_client, load_api_key
from .core import decide, point, request_messages


def valid_action_bounds(action, crop):
    if action is None:
        return False
    if action.kind in {"click", "drag"}:
        try:
            point(action.x, action.y, {"x": 0, "y": 0, **crop})
            if action.kind == "drag":
                point(action.end_x, action.end_y, {"x": 0, "y": 0, **crop})
        except ValueError:
            return False
    return True


def main():
    parser = argparse.ArgumentParser(description="One format-contract diagnostic per saved incomplete run; no game inputs")
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--provider-only")
    parser.add_argument("--env-file", default=".secrets/openrouter.env")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; inspect it instead of duplicating paid diagnostics")
    load_api_key(args.env_file)
    report = {"purpose": "generic JSON-contract diagnostic", "gameplay_actions": 0, "checks": []}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with create_client(timeout=300) as client:
        for folder in args.runs:
            config = json.loads((folder / "config.json").read_text())
            if not config["model"].startswith("deepseek/"):
                raise ValueError("This diagnostic is restricted to the selected DeepSeek failures")
            responses = [json.loads(line) for line in (folder / "responses.jsonl").read_text().splitlines()]
            previous = responses[-1]
            if previous["status"] not in {"incomplete", "failed"}:
                raise ValueError("Expected an incomplete or failed response to diagnose")
            request = json.loads((folder / f"{previous['step']:04d}-request.json").read_text())
            state = request["state"]
            crop = {"width": state["screenshot_width"], "height": state["screenshot_height"]}
            messages = request_messages((folder / request["image"]).read_bytes(), crop, state["recent_actions"],
                                        state.get("persistent_notes", ""), config["condition"],
                                        last_action_error=state.get("last_action_error"), explicit_action_schema=True)
            report["in_flight_run"] = folder.name
            args.output.write_text(json.dumps(report, indent=2) + "\n")
            action, record = decide(client, config["model"], messages, 16384, config.get("effort"), "feedback",
                                    provider_only=args.provider_only)
            check = {"source_run": str(folder), "status": record["status"],
                     "valid_action_and_bounds": None, "response": record}
            report["checks"].append(check)
            report.pop("in_flight_run", None)
            args.output.write_text(json.dumps(report, indent=2) + "\n")
            valid_bounds = valid_action_bounds(action, crop)
            check["valid_action_and_bounds"] = valid_bounds
            args.output.write_text(json.dumps(report, indent=2) + "\n")
            print(folder.name, record["status"], valid_bounds, flush=True)


if __name__ == "__main__":
    main()
