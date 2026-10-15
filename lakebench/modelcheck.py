import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import urllib.request

from .config import create_client, load_api_key
from .core import decide, request_messages


def check_metadata(model, effort):
    if not model["id"].startswith(("deepseek/", "qwen/")):
        raise ValueError("This preflight is restricted to the non-GPT experimental batch")
    if "image" not in model.get("architecture", {}).get("input_modalities", []):
        raise ValueError("Model catalogue does not advertise image input")
    parameters = model.get("supported_parameters", [])
    if "structured_outputs" not in parameters:
        raise ValueError("Model catalogue does not advertise structured outputs")
    if effort is not None and "reasoning_effort" not in parameters:
        raise ValueError("Requested reasoning-effort control is not advertised")


def main():
    parser = argparse.ArgumentParser(description="One image/schema compatibility request per non-GPT model; no gameplay actions")
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--image", type=Path, required=True)
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Output exists; do not duplicate paid compatibility checks silently")
    load_api_key(args.env_file)
    if not os.environ.get("OPENROUTER_API_KEY"):
        parser.error("OPENROUTER_API_KEY is required")
    experiment = json.loads(args.experiment.read_text())
    choices = {}
    for trial in experiment["trials"]:
        if trial["model"] in choices and choices[trial["model"]] != trial.get("effort"):
            raise ValueError("Conflicting efforts for the same model in compatibility matrix")
        choices[trial["model"]] = trial.get("effort")
    with urllib.request.urlopen("https://openrouter.ai/api/v1/models", timeout=30) as response:
        catalog = json.load(response)
    metadata = {model["id"]: model for model in catalog["data"]}
    report = {"checked_at": datetime.now(timezone.utc).isoformat(), "measured_gameplay_actions": 0,
              "model_calls_attempted": 0, "models": [],
              "image": args.image.name, "limitation": "API/schema compatibility is not proof of gameplay competence."}
    image_bytes = args.image.read_bytes()
    if image_bytes[:8] != b"\x89PNG\r\n\x1a\n" or (int.from_bytes(image_bytes[16:20], "big"), int.from_bytes(image_bytes[20:24], "big")) != (800, 480):
        raise ValueError("Compatibility image must be an 800 by 480 PNG game crop")
    messages = request_messages(image_bytes, {"width": 800, "height": 480}, [], "", "notes",
                                explicit_action_schema=experiment.get("explicit_action_schema", False))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with create_client(timeout=120) as client:
        for identity, effort in choices.items():
            result = {"model": identity, "effort": effort, "request_accepted": False}
            try:
                model = metadata[identity]
                check_metadata(model, effort)
                result["catalogue"] = model
                report["model_calls_attempted"] += 1
                report["in_flight_model"] = identity
                args.output.write_text(json.dumps(report, indent=2) + "\n")
                action, record = decide(client, identity, messages, experiment["max_output_tokens"], effort,
                                        invalid_action_policy=experiment.get("invalid_action_policy", "stop"),
                                        provider_only=experiment.get("provider_only"))
                result["response"] = record
                result["request_accepted"] = action is not None and record["status"] == "completed"
            except Exception as error:
                result["error_type"] = type(error).__name__
                result["error"] = str(error).replace(os.environ["OPENROUTER_API_KEY"], "[REDACTED]")
            report["models"].append(result)
            report.pop("in_flight_model", None)
            args.output.write_text(json.dumps(report, indent=2) + "\n")
            print(json.dumps({key: result[key] for key in ("model", "effort", "request_accepted")}), flush=True)
    if not all(model["request_accepted"] for model in report["models"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
