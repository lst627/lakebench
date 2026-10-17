import argparse
import hashlib
import html
import json
import os
from pathlib import Path
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4

from .core import Action, decide, execute, request_messages
from .config import load_api_key, create_client
from .provenance import game_resource_record
from .feedback import finish_feedback_turn, history_entry, returned_failure_feedback
from .termination import check_termination, termination_guard
from .journaling import record_returned_response

URL = "https://www.newgrounds.com/portal/view/657107"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def append(path, value):
    with path.open("a") as f:
        f.write(json.dumps(value) + "\n")


def checkpoint_counts(summary):
    result = {"actions_executed": summary["actions_executed"]}
    if "decisions_received" in summary:
        result["decisions_received"] = summary["decisions_received"]
    return result


def resume_sources(source, artifact_root=None):
    """Return the original run followed by its continuations, rejecting cycles."""
    chain, seen = [], set()
    while source:
        source = Path(source).resolve()
        if source in seen:
            raise ValueError("Cycle in resume ancestry")
        seen.add(source)
        config = json.loads((source / "config.json").read_text())
        chain.append((source, config))
        source = config.get("resume_run")
        if source and artifact_root is not None:
            original = Path(source)
            root = Path(artifact_root).resolve()
            if original.name in {'', '.', '..'} or original.parent.name in {'', '.', '..'}:
                raise ValueError('Invalid relocated ancestor identity')
            source = (root / original.parent.name / original.name).resolve()
            if not source.is_relative_to(root) or source.name != original.name or source.parent.name != original.parent.name:
                raise ValueError('Relocated ancestor escapes its declared identity/root')
    return list(reversed(chain))


def manual_action(raw):
    defaults = {"x": None, "y": None, "end_x": None, "end_y": None,
                "key": None, "milliseconds": 100, "note": "manual", "memory": ""}
    return Action.model_validate(defaults | json.loads(raw))


def setup_console(page, folder, width, height, saved_game=False, target='title', input_fn=None):
    """Launch-only controls. Images/logs are kept separate from the player context."""
    crop = {"x": 0, "y": 0, "width": width, "height": height}
    page.screenshot(path=str(folder / "setup-0000.png"))
    if target not in {'title', 'first-scene'}:
        raise ValueError('Unknown setup target')
    description = 'title/new-game screen' if target == 'title' else 'fresh first playable scene with empty inventory'
    description = 'restored game scene' if saved_game else description
    print(f"Launch-only setup: enter Action JSON, 'ready' at the {description}, or 'q'.\n"
          "Full-viewport screenshots are saved as setup-NNNN.png. Do not solve game puzzles\n"
          "or browser verification challenges here. No model calls occur until 'ready'.", flush=True)
    index = 0
    while True:
        raw = (input_fn or input)("setup> ").strip()
        if raw == "ready":
            return
        if raw == "q":
            raise KeyboardInterrupt
        action = manual_action(raw)
        if action.kind in {"done", "blocked"}:
            raise ValueError("Use ready or q to end setup")
        execute(page, action, crop)
        page.wait_for_timeout(1000)
        index += 1
        name = f"setup-{index:04d}.png"
        page.screenshot(path=str(folder / name))
        append(folder / "setup.jsonl", {"action": action.model_dump(), "after": name})
        print(f"Saved {name}", flush=True)


def replay(folder):
    rows = []
    log = folder / "steps.jsonl"
    for line in log.read_text().splitlines() if log.exists() else []:
        entry = json.loads(line)
        images = "".join(f'<figure><figcaption>{label}</figcaption><img src="{html.escape(entry[key])}"></figure>'
                         for key, label in [("before", "Before"), ("after", "After")] if entry.get(key))
        rows.append(f'<article><h2>Step {entry["step"]}</h2>{images}<pre>{html.escape(json.dumps(entry, indent=2))}</pre></article>')
    (folder / "replay.html").write_text('<!doctype html><meta charset="utf-8"><title>LakeBench replay</title>'
        '<style>body{max-width:1100px;margin:40px auto;background:#171b21;color:#eee;font:16px system-ui}'
        'article{border-top:1px solid #555;padding:20px 0}figure{display:inline-block;margin:8px;width:46%}'
        'img{width:100%}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style>'
        '<h1>LakeBench replay</h1><p>Completion claims are unverified until independently scored.</p>' + "".join(rows))


def run(args, *, accounting=None, recovery_permit=None, contract=None, client_factory=None, environment_adapter=None):
    with termination_guard() as termination_state:
        return _run(args, accounting=accounting, recovery_permit=recovery_permit,
                    contract=contract, termination_state=termination_state, client_factory=client_factory,
                    environment_adapter=environment_adapter)


def _run(args, *, accounting=None, recovery_permit=None, contract=None, termination_state, client_factory=None, environment_adapter=None):
    fast_reference_replay = getattr(args, 'manual_reference_fast_replay', False)
    if fast_reference_replay and (args.mode != 'manual' or not getattr(args, 'resume_run', None)
            or getattr(args, 'resume_storage_from', None) or accounting is not None or contract is not None):
        raise ValueError('Fast reference replay is restricted to unaccounted manual-reference action replay')

    def read_input(prompt):
        check_termination(termination_state)
        termination_state['input_wait'] = True
        try:
            check_termination(termination_state)
            value = input(prompt)
        except EOFError:
            check_termination(termination_state)
            raise
        finally:
            termination_state['input_wait'] = False
        check_termination(termination_state)
        return value

    if client_factory is not None and (contract is None or accounting is None):
        raise ValueError('A scoped client factory requires a bound contract and accounting')
    if contract is not None:
        contract.validate_runtime(args, accounting)
    elif accounting is not None and getattr(args, 'resume_run', None) and (Path(args.resume_run) / 'protocol-contract.json').exists():
        raise ValueError('Protocol-bound resume requires its original trial contract')
    if args.mode == "model":
        load_api_key(getattr(args, "env_file", ".env"))
    local_browsers = Path(__file__).resolve().parent.parent / ".browsers"
    if local_browsers.exists():
        os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(local_browsers))
    from playwright.sync_api import sync_playwright
    if args.mode == "model" and not os.getenv("OPENROUTER_API_KEY"):
        raise ValueError("OPENROUTER_API_KEY is not configured. Use --mode probe or --mode manual first.")
    if args.mode == "model" and not args.model:
        raise ValueError("Specify --model with an API model ID available to your account.")
    if args.mode == "model" and not args.crop:
        raise ValueError("Use --crop X Y WIDTH HEIGHT to restrict model observations and clicks to the game.")
    console = getattr(args, "setup_console", False)
    if args.headless and not args.skip_setup and not console:
        raise ValueError("Headless mode needs --skip-setup; first verify launch in a headed run.")
    if args.steps < 1 or args.minutes <= 0 or (args.token_budget is not None and args.token_budget < 1) or args.max_output_tokens < 1:
        raise ValueError("Run budgets must be positive.")
    if args.history < 0 or args.settle_ms < 0 or args.settle_ms > 10000:
        raise ValueError("Invalid history length or settle time.")
    cost_budget = getattr(args, "estimated_cost_budget", None)
    if cost_budget is not None and cost_budget <= 0:
        raise ValueError("The estimated-cost budget must be positive")
    invalid_policy = getattr(args, "invalid_action_policy", "stop")
    if invalid_policy not in {"stop", "feedback"}:
        raise ValueError("Unknown invalid-action policy")
    feedback_mode = invalid_policy == "feedback"
    if feedback_mode and args.mode != "model":
        raise ValueError("Invalid-action feedback is a model-mode condition")
    if accounting is not None and (not feedback_mode or not getattr(args, 'efficient', False) or args.steps > 1000):
        raise ValueError('Accounted episodes require efficiency feedback mode and at most 1000 returned decisions')
    if accounting is not None and getattr(args, 'resume_run', None):
        from .episode_recovery import validate_recovery_arguments
        validate_recovery_arguments(recovery_permit, args, accounting)
    elif recovery_permit is not None:
        raise ValueError('A recovery permit requires an accounted resume')
    if getattr(args, "token_limit_feedback", False) and not feedback_mode:
        raise ValueError("Token-limit feedback requires invalid-action feedback mode")
    folder = Path(args.output) / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8])
    folder.mkdir(parents=True)
    write_json(folder / "config.json", vars(args) | {"provider": "openrouter", "base_url": "https://openrouter.ai/api/v1"})
    if accounting is not None:
        write_json(folder / 'request-accounting.json', accounting.metadata())
    if contract is not None:
        write_json(folder / 'protocol-contract.json', contract.metadata())
    recovery_plan = recovery_authorization = None
    if recovery_permit is not None:
        from .episode_recovery import claim_recovery
        recovery_plan, recovery_authorization = claim_recovery(recovery_permit, args, accounting, folder)
        write_json(folder / 'recovery-authorization.json', recovery_authorization)
    summary = {"status": "initializing", "completion_verified": None, "actions_executed": 0,
               "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "estimated_cost_usd": 0}
    if feedback_mode:
        summary.update(decisions_received=0, invalid_actions=0, budget_unit="decision_turns")
    print(f"Run: {folder.resolve()}", flush=True)
    start = None
    client = None
    source = Path(args.resume_run).resolve() if getattr(args, "resume_run", None) else None
    storage_source = Path(args.resume_storage_from).resolve() if getattr(args, "resume_storage_from", None) else None
    if storage_source and (not source or storage_source not in [p for p, _ in resume_sources(source)]):
        raise ValueError("Storage source must belong to the resumed run's ancestry")
    if storage_source:
        saved_counts = json.loads((storage_source / ("checkpoint.json" if (storage_source / "checkpoint.json").exists() else "summary.json")).read_text())
        logged = [json.loads(line) for line in (storage_source / "steps.jsonl").read_text().splitlines()]
        logged_count = sum(bool(entry.get("after")) and not entry.get("error") and entry.get("executed", True) is True for entry in logged)
        logged_decisions = sum(entry.get("decision_recorded", False) for entry in logged)
        if saved_counts["actions_executed"] != logged_count or (feedback_mode and saved_counts.get("decisions_received") != logged_decisions):
            raise ValueError("Saved storage is older than the action log; replay is required")
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=args.headless)
            context = browser.new_context(viewport={"width": args.width, "height": args.height},
                                          device_scale_factor=1, locale="en-US",
                                          storage_state=str(storage_source / "browser-storage.json") if storage_source else None)
            page = context.new_page()
            if environment_adapter is not None:
                environment_adapter.attach(page, folder, args)
            game_resources = []
            def record_resource(response):
                record = game_resource_record(response)
                if record is not None:
                    game_resources.append(record)
            page.on("response", record_resource)
            try:
                navigation_response = page.goto(args.url, wait_until="domcontentloaded", timeout=60000)
                if environment_adapter is not None:
                    environment_adapter.arrange(page, folder, args)
                restored = []
                if source:
                    chain = resume_sources(source)
                    if fast_reference_replay and any(config.get('mode') != 'manual' or config.get('model')
                                                     for _, config in chain):
                        raise ValueError('Fast reference replay cannot restore a model-evaluation trace')
                    for _, old_config in chain:
                        if old_config.get("provider_only") != getattr(args, "provider_only", None):
                            raise ValueError("Resume requires matching provider routing condition")
                        if bool(old_config.get("token_limit_feedback", False)) != bool(getattr(args, "token_limit_feedback", False)):
                            raise ValueError("Resume requires matching token-limit feedback condition")
                        if bool(old_config.get("explicit_action_schema", False)) != bool(getattr(args, "explicit_action_schema", False)):
                            raise ValueError("Resume requires matching explicit action schema condition")
                        if old_config.get("invalid_action_policy", "stop") != invalid_policy:
                            raise ValueError("Resume requires matching invalid-action policy")
                        if bool(getattr(args, "efficient", False)) != bool(old_config.get("efficient", False)):
                            raise ValueError("Resume requires matching efficient prompt condition")
                        for key in ("url", "width", "height", "crop"):
                            if getattr(args, key) != old_config[key]:
                                raise ValueError(f"Resume requires matching {key}")
                    full = dict(x=0, y=0, width=args.width, height=args.height)
                    setup_log = chain[0][0] / "setup.jsonl"
                    for line in setup_log.read_text().splitlines() if setup_log.exists() and not storage_source else []:
                        execute(page, Action.model_validate(json.loads(line)["action"]), full)
                        page.wait_for_timeout(1000)
                    if fast_reference_replay:
                        setup_console(page, folder, args.width, args.height, target='first-scene', input_fn=read_input)
                    if storage_source:
                        setup_console(page, folder, args.width, args.height, saved_game=True, input_fn=read_input)
                    restore_crop = dict(zip(("x", "y", "width", "height"), args.crop))
                    skipped = {p for p, _ in chain[:[p for p, _ in chain].index(storage_source) + 1]} if storage_source else set()
                    recorded = [(line, config["settle_ms"], prior in skipped) for prior, config in chain
                                for line in (prior / "steps.jsonl").read_text().splitlines()]
                    omitted_deliberation_seconds = 0
                    for line, settle_ms, skip in recorded:
                        entry = json.loads(line)
                        if entry.get("decision_recorded") and (not entry.get("after") or entry.get("execution_uncertain")):
                            raise ValueError("Cannot replay a decision with uncertain execution or missing evidence")
                        if not entry.get("after") or entry.get("error"):
                            continue
                        if not skip:
                            if fast_reference_replay:
                                omitted_deliberation_seconds += entry.get("decision_seconds", 0)
                            else:
                                page.wait_for_timeout(entry.get("decision_seconds", 0) * 1000)
                            if entry.get("executed", True):
                                execute(page, Action.model_validate(entry["action"]), restore_crop)
                            page.wait_for_timeout(settle_ms)
                        entry["step"] = len(restored)
                        restored.append(entry)
                        if fast_reference_replay and len(restored) == min(5, len(recorded)):
                            page.screenshot(path=str(folder / f"restore-{len(restored):04d}.png"), clip=restore_crop)
                            if read_input("Verify the first replayed inputs against the original after-image; type 'continue-replay' to proceed: ").strip() != 'continue-replay':
                                raise ValueError('Initial replay checkpoint not confirmed')
                        if not skip and len(restored) % 10 == 0:
                            page.screenshot(path=str(folder / f"restore-{len(restored):04d}.png"), clip=restore_crop)
                            print(f"Restored {len(restored)} recorded actions (no API calls)", flush=True)
                    page.screenshot(path=str(folder / "restored.png"), clip=restore_crop)
                    # Persist recovery before pausing for visual verification.
                    context.storage_state(path=str(folder / "restored-browser-storage.json"), indexed_db=True)
                    write_json(folder / "restoration.json", {"source": str(source.resolve()),
                        "method": "storage_plus_action_replay" if storage_source else "recorded_action_replay",
                        "storage_source": str(storage_source) if storage_source else None,
                        "manual_reference_fast_replay": fast_reference_replay,
                        "omitted_operator_deliberation_seconds": omitted_deliberation_seconds,
                        "actions": sum(entry.get("executed", True) is True for entry in restored), "decisions": len(restored)})
                    if read_input("Inspect restored.png against source final.png; type 'continue' if state matches: ").strip() != "continue":
                        raise ValueError("Restored state not confirmed")
                    if recovery_permit is not None:
                        from .episode_recovery import verify_source_unchanged
                        verify_source_unchanged(recovery_permit)
                        write_json(folder / 'restoration-review.json', {
                            'operator_confirmed': True, 'method': 'explicit_visual_confirmation',
                            'source_final_sha256': hashlib.sha256((source / 'final.png').read_bytes()).hexdigest(),
                            'restored_sha256': hashlib.sha256((folder / 'restored.png').read_bytes()).hexdigest()})
                elif console:
                    setup_console(page, folder, args.width, args.height, target=getattr(args, 'setup_target', 'title'), input_fn=read_input)
                elif not args.skip_setup:
                    print("Launch the game manually. Handle any browser verification yourself.\n"
                          "Stop at the same NEW GAME/title screen for every run; do not solve puzzles.\n"
                          "Keep the browser at its fixed size and scroll the whole game into view.", flush=True)
                    read_input("Press Enter here when ready: ")
                crop = dict(zip(("x", "y", "width", "height"), args.crop or [0, 0, args.width, args.height]))
                if min(crop["x"], crop["y"]) < 0 or min(crop["width"], crop["height"]) <= 0 or \
                   crop["x"] + crop["width"] > args.width or crop["y"] + crop["height"] > args.height:
                    raise ValueError("Crop must fit inside the fixed viewport.")
                write_json(folder / "environment.json", {"browser_version": browser.version,
                    "url": page.url, "crop": crop, "fresh_context": True,
                    "setup": "launch-console" if console else ("skipped" if args.skip_setup else "human-launch-only"),
                    "audio_observations": False, "resumed_from": str(source) if source else None,
                    "game_resources": game_resources,
                    "page_http_status": navigation_response.status if navigation_response else None})
                def snapshot(name):
                    return page.screenshot(path=str(folder / name), clip=crop)
                png = snapshot("initial.png")
                game_url = page.url
                print("Saved initial.png. Screenshots use crop-relative coordinates.", flush=True)
                if args.mode == "probe":
                    summary["status"] = "probe_captured_not_gameplay_verified"
                    return
                if args.mode == "model":
                    if contract is not None and page.url != args.url:
                        raise ValueError('Actual game URL differs from the compiled protocol')
                    factory = client_factory or create_client
                    client = factory(timeout=getattr(args, "api_timeout", 120))
                history, memory, last_action_error = [], "", None
                if restored:
                    history = [history_entry(entry, entry["step"]) for entry in restored]
                    history = history[-args.history:] if args.history else []
                    memory = next((entry["action"].get("memory", "") for entry in reversed(restored)
                                   if not entry.get("action_error") and "memory" in entry["action"]), "") if args.condition == "notes" else ""
                    summary["prior_actions"] = sum(entry.get("executed", True) is True for entry in restored)
                    if feedback_mode:
                        summary["prior_decisions"] = len(restored)
                        last_action_error = restored[-1].get("action_error")
                start = time.monotonic()
                if accounting is not None and len(restored) + args.steps > 1000:
                    raise ValueError('Cumulative accounted episode exceeds 1000 returned decisions')
                if recovery_plan is not None:
                    delay = recovery_plan['conservative_delay_before_continuation_seconds']
                    if delay >= args.minutes * 60:
                        raise TimeoutError('Recovery continuation delay exceeds the remaining play-time budget')
                    if delay:
                        accounting.sleep(delay)
                    if recovery_plan['returned_failure_streak']:
                        last_action_error = returned_failure_feedback()
                summary["status"] = "action_budget"
                for step in range(args.steps):
                    check_termination(termination_state)
                    if page.url != game_url:
                        summary["status"] = "unexpected_navigation"
                        break
                    if environment_adapter is not None:
                        environment_adapter.assert_layout()
                    if time.monotonic() - start >= args.minutes * 60:
                        summary["status"] = "time_budget"
                        break
                    if args.token_budget is not None and summary["total_tokens"] >= args.token_budget:
                        summary["status"] = "token_budget"
                        break
                    if cost_budget is not None and summary["estimated_cost_usd"] is None:
                        summary["status"] = "cost_unavailable"
                        break
                    if cost_budget is not None and summary["estimated_cost_usd"] >= cost_budget:
                        summary["status"] = "estimated_cost_budget"
                        break
                    before = f"{step:04d}-before.png"
                    png = snapshot(before)
                    check_termination(termination_state)
                    entry = {"step": step, "before": before, "before_sha256": hashlib.sha256(png).hexdigest()}
                    step_start = time.monotonic()
                    if args.mode == "manual":
                        raw = read_input('Action JSON (e.g. {"kind":"click","x":200,"y":200}) or q: ')
                        if raw.strip() == "q":
                            summary["status"] = "manual_stop"
                            break
                        action = manual_action(raw)
                    else:
                        action_budget = None
                        if getattr(args, "efficient", False):
                            action_budget = {
                                "actions_used": len(restored) + step,
                                "actions_remaining": args.steps - step,
                            }
                        messages = request_messages(png, crop, history, memory, args.condition, action_budget, last_action_error,
                                                    explicit_action_schema=getattr(args, "explicit_action_schema", False))
                        # Save exactly the text context; the image is stored as before.png.
                        write_json(folder / f"{step:04d}-request.json", {
                            "system": messages[0]["content"], "state": json.loads(messages[1]["content"][0]["text"]),
                            "image": before})
                        if feedback_mode:
                            accounted_options = {}
                            if accounting is not None:
                                def request_operation(payload):
                                    if contract is not None:
                                        contract.validate_request(payload, step + len(restored), args.steps - step)
                                    request_id = f'{folder.name}:{step + len(restored)}'
                                    return accounting.request(client, payload, request_id, start + args.minutes * 60,
                                        on_response=lambda response: record_returned_response(folder, step, request_id, payload, response))
                                accounted_options['request_operation'] = request_operation
                            action, record = decide(client, args.model, messages, args.max_output_tokens, args.effort,
                                                    invalid_action_policy="feedback", token_limit_feedback=getattr(args, "token_limit_feedback", False),
                                                    provider_only=getattr(args, "provider_only", None), **accounted_options)
                            summary["decisions_received"] += 1
                        else:
                            if getattr(args, "provider_only", None):
                                action, record = decide(client, args.model, messages, args.max_output_tokens, args.effort,
                                                        provider_only=args.provider_only)
                            else:
                                action, record = decide(client, args.model, messages, args.max_output_tokens, args.effort)
                        returned_failure_plan = None
                        if accounting is not None:
                            returned_failure_plan = accounting.returned_failure_plan(record, args.steps - step - 1,
                                                                                      start + args.minutes * 60)
                            if returned_failure_plan is not None:
                                record['returned_failure_disposition'] = returned_failure_plan
                                record['no_action_reason'] = 'returned_infrastructure_failure'
                                summary['returned_failure_continuations'] = returned_failure_plan['continuations_used']
                        append(folder / "responses.jsonl", {"step": step, **record})
                        for key in ("input_tokens", "output_tokens", "total_tokens"):
                            summary[key] += record["usage"].get(key, 0)
                        reported_cost = record["usage"].get("cost")
                        if reported_cost is None:
                            summary["estimated_cost_usd"] = None
                        elif summary["estimated_cost_usd"] is not None:
                            summary["estimated_cost_usd"] += float(reported_cost)
                        entry["usage"] = record["usage"]
                        if feedback_mode:
                            entry["decision_seconds"] = time.monotonic() - step_start
                            try:
                                last_action_error, terminal = finish_feedback_turn(page, action, record, entry, crop, args.settle_ms, snapshot)
                            except Exception as error:
                                entry.update(error=str(error), execution_uncertain=True, executed=None)
                                append(folder / "steps.jsonl", entry)
                                raise
                            summary["actions_executed"] += int(entry["executed"])
                            summary["invalid_actions"] += int(last_action_error is not None)
                            append(folder / "steps.jsonl", entry)
                            history.append(history_entry(entry, step + len(restored)))
                            history = history[-args.history:] if args.history else []
                            if action is not None and last_action_error is None:
                                memory = action.memory if args.condition == "notes" else ""
                            print(f"{step + 1}/{args.steps} decisions: {entry['action']['kind']} — {entry['action']['note']}", flush=True)
                            write_json(folder / "progress.json", summary | {"status": "running", "play_seconds": time.monotonic() - start})
                            if summary["decisions_received"] % 10 == 0 or terminal:
                                context.storage_state(path=str(folder / "browser-storage.json"), indexed_db=True)
                                write_json(folder / "checkpoint.json", checkpoint_counts(summary))
                            if terminal:
                                if returned_failure_plan is not None:
                                    if returned_failure_plan['continue']:
                                        accounting.sleep(returned_failure_plan['delay_seconds'])
                                        last_action_error = returned_failure_feedback()
                                        continue
                                    summary['status'] = returned_failure_plan['stop_reason']
                                    break
                                summary["status"] = terminal
                                break
                            continue
                        if action is None:
                            entry["error"] = "No parsed action (refusal or incomplete response)"
                            append(folder / "steps.jsonl", entry)
                            summary["status"] = "model_no_action"
                            break
                    entry["action"] = action.model_dump()
                    entry["decision_seconds"] = time.monotonic() - step_start
                    if action.kind in {"done", "blocked"}:
                        summary["status"] = "completion_claim_unverified" if action.kind == "done" else "blocked"
                        append(folder / "steps.jsonl", entry)
                        break
                    try:
                        execute(page, action, crop)
                        page.wait_for_timeout(args.settle_ms)
                        summary["actions_executed"] += 1
                        entry["after"] = f"{step:04d}-after.png"
                        entry["after_sha256"] = hashlib.sha256(snapshot(entry["after"])).hexdigest()
                    except Exception as e:
                        entry["error"] = str(e)
                        append(folder / "steps.jsonl", entry)
                        raise
                    append(folder / "steps.jsonl", entry)
                    # Notes are intentionally excluded from history in both conditions.
                    history.append({"step": step + len(restored), "action": action.model_dump(exclude={"memory"}),
                                    "image_changed": entry["before_sha256"] != entry["after_sha256"]})
                    history = history[-args.history:] if args.history else []
                    memory = action.memory if args.condition == "notes" else ""
                    print(f"{step + 1}/{args.steps}: {action.kind} — {action.note}", flush=True)
                    write_json(folder / "progress.json", summary | {"play_seconds": time.monotonic() - start})
                    if summary["actions_executed"] % 10 == 0:
                        context.storage_state(path=str(folder / "browser-storage.json"), indexed_db=True)
                        write_json(folder / "checkpoint.json", checkpoint_counts(summary))
                snapshot("final.png")
                context.storage_state(path=str(folder / "browser-storage.json"), indexed_db=True)
            finally:
                termination_state['cleanup'] = True
                try:
                    if start is not None:
                        # Save live state even if a model request times out.
                        snapshot("final.png")
                        context.storage_state(path=str(folder / "browser-storage.json"), indexed_db=True)
                        write_json(folder / "checkpoint.json", checkpoint_counts(summary))
                except Exception as save_error:
                    summary["checkpoint_error"] = str(save_error)
                finally:
                    context.close()
                    browser.close()
                    if client is not None:
                        client.close()
    except KeyboardInterrupt:
        summary["status"] = "interrupted"
    except Exception as e:
        summary.update(status="error", error=str(e))
        raise
    finally:
        termination_state['cleanup'] = True
        if termination_state['signal'] is not None:
            summary['termination_signal'] = termination_state['signal']
        summary["play_seconds"] = time.monotonic() - start if start else 0
        if recovery_plan is not None:
            prior = recovery_plan['cumulative']
            summary['cumulative'] = {key: prior[key] + summary[key] for key in
                ('decisions_received', 'actions_executed', 'input_tokens', 'output_tokens', 'total_tokens', 'play_seconds')}
            summary['cumulative']['estimated_cost_usd'] = (None if summary['estimated_cost_usd'] is None else
                prior['returned_cost_nano_usd'] / 1_000_000_000 + summary['estimated_cost_usd'])
        write_json(folder / "summary.json", summary)
        if accounting is not None:
            try:
                write_json(folder / 'request-accounting-final.json', accounting.ledger.snapshot())
            except Exception as error:
                write_json(folder / 'request-accounting-final.json', {'snapshot_error_kind': type(error).__name__,
                           'accounting_unresolved': True})
        if feedback_mode and start is not None:
            write_json(folder / "progress.json", summary)
        replay(folder)
        print(f"Status: {summary['status']}. Artifacts: {folder.resolve()}", flush=True)
    if accounting is not None:
        from .episode_recovery import _issue_terminal_receipt
        if recovery_authorization is not None:
            from .recovery_accounting import episode_artifact_digest
            accounting.ledger.complete_recovery_claim(recovery_authorization['claim_id'], episode_artifact_digest(folder))
            write_json(folder / 'request-accounting-final.json', accounting.ledger.snapshot())
        return _issue_terminal_receipt(folder)


def score(args):
    folder = Path(args.run)
    if not (folder / "summary.json").exists():
        raise ValueError("Run folder has no summary.json")
    destination = folder / "evaluation.json"
    if destination.exists():
        raise ValueError("evaluation.json already exists; preserve it before rescoring")
    rubric = json.loads(Path(args.rubric).read_text())
    milestones = rubric["milestones"]
    if not milestones:
        raise ValueError("Define milestones before scoring")
    result = {"evaluator": "human", "rubric_sha256": hashlib.sha256(Path(args.rubric).read_bytes()).hexdigest(),
              "milestones": []}
    for milestone in milestones:
        print(milestone)
        answer = input("Visible evidence of completion? [y/n/u]: ").strip().lower()
        if answer not in {"y", "n", "u"}:
            raise ValueError("Use y, n or u (unknown)")
        evidence = input("Evidence screenshot filename / note: ")
        if answer == "y" and not evidence.strip():
            raise ValueError("Completed milestones require evidence")
        result["milestones"].append({"criterion": milestone, "achieved": {"y": True, "n": False, "u": None}[answer],
                                     "evidence": evidence})
    completed = input("Game ending independently verified? [y/n/u]: ").strip().lower()
    if completed not in {"y", "n", "u"}:
        raise ValueError("Use y, n or u")
    result["completion_verified"] = {"y": True, "n": False, "u": None}[completed]
    result["ending_evidence"] = input("Ending evidence screenshot / note: ")
    if completed == "y" and not result["ending_evidence"].strip():
        raise ValueError("Verified completion requires evidence")
    write_json(destination, result)
    print(destination)


def main():
    parser = argparse.ArgumentParser(description="Screenshot-only browser game harness")
    commands = parser.add_subparsers(dest="command", required=True)
    r = commands.add_parser("run")
    r.add_argument("--url", default=URL)
    r.add_argument("--mode", choices=["probe", "manual", "model"], default="probe")
    r.add_argument("--model")
    r.add_argument("--provider-only", help="Opt-in exact OpenRouter provider slug; disable fallbacks and require parameter support")
    r.add_argument("--env-file", default=".env", help="Read OPENROUTER_API_KEY only; existing environment takes precedence")
    r.add_argument("--condition", choices=["history", "notes"], default="notes")
    r.add_argument("--efficient", action="store_true", help="Opt-in efficiency prompt and visible used/remaining action budget")
    r.add_argument("--invalid-action-policy", choices=["stop", "feedback"], default="stop",
                   help="Stop on invalid actions (legacy), or consume a decision turn and return generic validation feedback")
    r.add_argument("--explicit-action-schema", action="store_true", help="Opt-in generic JSON action contract and format-only example")
    r.add_argument("--token-limit-feedback", action="store_true", help="Reject and count known output-token truncations; never retry refusals/content-filter stops")
    r.add_argument("--effort", help="Optional model-supported reasoning effort")
    r.add_argument("--steps", type=int, default=100)
    r.add_argument("--minutes", type=float, default=30)
    r.add_argument("--token-budget", type=int, default=100000)
    r.add_argument("--max-output-tokens", type=int, default=4096)
    r.add_argument("--api-timeout", type=float, default=120, help="Seconds allowed per API request")
    r.add_argument("--estimated-cost-budget", type=float, help="OpenRouter reported USD cost; stops if unavailable; checked between requests")
    r.add_argument("--history", type=int, default=12)
    r.add_argument("--settle-ms", type=int, default=750)
    r.add_argument("--width", type=int, default=1280)
    r.add_argument("--height", type=int, default=900)
    r.add_argument("--crop", nargs=4, type=int, metavar=("X", "Y", "WIDTH", "HEIGHT"))
    r.add_argument("--headless", action="store_true")
    r.add_argument("--skip-setup", action="store_true")
    r.add_argument("--setup-console", action="store_true", help="Launch with terminal actions before model decisions")
    r.add_argument("--setup-target", choices=['title','first-scene'], default='title', help='Declared operator-verified start gate; does not automate puzzle actions')
    r.add_argument("--resume-run", help="Reconstruct a previous run by replaying its actions; visually verify before continuing")
    r.add_argument("--resume-storage-from", help="Load an ancestor's saved browser storage, verify launch in the console, then replay only later runs")
    r.add_argument("--manual-reference-fast-replay", action="store_true",
                   help="Manual reference restoration only: omit operator deliberation delays, retain input holds, explicit waits and settle times; requires visual verification")
    r.add_argument("--output", default="runs")
    s = commands.add_parser("score")
    s.add_argument("run")
    s.add_argument("--rubric", required=True)
    args = parser.parse_args()
    try:
        run(args) if args.command == "run" else score(args)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
