import hashlib

from .core import execute, point


def history_entry(entry, step):
    result = {"step": step, "action": {key: value for key, value in entry["action"].items() if key != "memory"},
              "image_changed": entry["before_sha256"] != entry["after_sha256"]}
    if entry.get("action_error"):
        result["error"] = entry["action_error"]
        if isinstance(entry.get("rejected_action"), dict):
            allowed = {"kind", "x", "y", "end_x", "end_y", "key", "milliseconds", "note"}
            result["rejected_action"] = {key: value[:500] if isinstance(value, str) else value
                                         for key, value in entry["rejected_action"].items() if key in allowed}
    return result


def finish_feedback_turn(page, action, record, entry, crop, settle_ms, snapshot):
    entry.update(decision_recorded=True, executed=False)
    error = record.get("validation_error")
    terminal = None
    if action is None and not error:
        terminal = record.get("no_action_reason", "model_no_action")
        entry["action"] = {"kind": "no_action", "note": terminal}
    elif action is not None:
        entry["action"] = action.model_dump()
        if action.kind in {"done", "blocked"}:
            terminal = "completion_claim_unverified" if action.kind == "done" else "blocked"
        else:
            try:
                if action.kind in {"click", "drag"}:
                    point(action.x, action.y, crop)
                if action.kind == "drag":
                    point(action.end_x, action.end_y, crop)
            except ValueError as rejected:
                error = str(rejected)
            if not error:
                execute(page, action, crop)
                entry["executed"] = True
    feedback = None
    if error:
        entry["validation_error"] = error
        if action is not None:
            entry["rejected_action"] = action.model_dump()
        elif isinstance(record.get("raw_action"), dict):
            entry["rejected_action"] = record["raw_action"]
        feedback = {
            "executed": False, "coordinate_space": "pixels", "width": crop["width"], "height": crop["height"],
            "message": ("Action rejected. Return one valid Action JSON object. Click/drag require integer x and y; "
                        "drag also requires end_x/end_y. All coordinates must be inside the screenshot "
                        "(0 <= x < width, 0 <= y < height). Use an allowed key and 0–5000 milliseconds. "
                        "No input was executed; this attempt consumed one turn.")}
        if record.get("action_interface") == "tool":
            feedback["message"] = ("Action rejected. Call the act tool once with a valid kind and arguments. "
                                   "Click/drag coordinates must be inside the screenshot; drag requires end_x/end_y. "
                                   "No game input was executed; this attempt consumed one turn.")
        if record.get("validation_error_kind") == "output_token_limit":
            feedback["message"] = ("The previous response reached its output-token allowance before completing the action. "
                                   "No partial action was executed. Return a compact, complete Action JSON object. "
                                   "This rejected attempt consumed one turn.")
            feedback["code"] = "output_token_limit"
        if record.get("validation_error_kind") == "destructive_reset":
            feedback["message"] = ("Reset Game would erase recorded progress. No input was executed; "
                                   "choose an action that preserves the current game state.")
            feedback["code"] = "destructive_reset"
        entry["action_error"] = feedback
        reason = {"output_token_limit": "output token limit",
                  "destructive_reset": "destructive reset blocked"}.get(
                      feedback.get("code"), "schema or pixel bounds invalid")
        entry["action"] = {"kind": "invalid", "note": "Rejected action: " + reason}
    page.wait_for_timeout(settle_ms)
    entry["after"] = f"{entry['step']:04d}-after.png"
    entry["after_sha256"] = hashlib.sha256(snapshot(entry["after"])).hexdigest()
    return feedback, terminal
