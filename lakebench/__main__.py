import argparse
from io import BytesIO
import hashlib
import html
import json
import math
import os
from pathlib import Path
import sys
import time
from datetime import datetime, timezone
from uuid import uuid4

from PIL import Image, ImageChops, ImageStat

from .core import Action, decide, decide_retained, execute, request_messages
from .harness import HarnessContext, build as build_harness
from .reasoning import (RetainedConversation, request_manifest,
                        verify_request_manifest_images)
from .config import load_api_key, create_client
from .provenance import game_resource_record
from .feedback import finish_feedback_turn, history_entry
from .retrying import ReturnedFailurePolicy, TransientRetryPolicy
from .ancestry import resume_sources
from .sinking_star_adapter import (
    MAX_NUDGES as SINKING_STAR_MAX_NUDGES,
    MAX_WEIGHTED_TOKENS as SINKING_STAR_MAX_WEIGHTED_TOKENS,
    answer_browser_action, conversation_state as sinking_star_state,
    create_openrouter_client as create_sinking_star_client,
    decide_browser_action as decide_sinking_star_action,
    new_openrouter_conversation, restore_conversation as restore_sinking_star_conversation,
    request_image_manifest as sinking_request_manifest,
    verify_request_image_manifest as verify_sinking_request_manifest,
    weighted_usage as sinking_star_weighted_usage,
)

URL = "https://www.newgrounds.com/portal/view/657107"


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def write_json_exclusive(path, value):
    with path.open('x') as handle:
        json.dump(value, handle, indent=2)
        handle.write('\n')
        handle.flush()
        os.fsync(handle.fileno())


def append(path, value):
    with path.open("a") as f:
        f.write(json.dumps(value) + "\n")


def checkpoint_counts(summary):
    result = {"actions_executed": summary["actions_executed"]}
    if "decisions_received" in summary:
        result["decisions_received"] = summary["decisions_received"]
    return result


def replay_frame_check(actual_path, expected_path):
    """Check the full game crop, including inventory, during model-free replay."""
    actual = Image.open(actual_path).convert('RGB')
    expected = Image.open(expected_path).convert('RGB')
    if actual.size != expected.size:
        raise ValueError('Replay checkpoint has the wrong image size')
    difference = ImageChops.difference(actual, expected)
    mean = sum(ImageStat.Stat(difference).mean) / 3
    tiles = []
    for y in range(0, actual.height, 80):
        for x in range(0, actual.width, 80):
            tile = difference.crop((x, y, min(x + 80, actual.width), min(y + 80, actual.height)))
            tiles.append(sum(ImageStat.Stat(tile).mean) / 3)
    return {'mean_rgb_difference': mean, 'maximum_80px_tile_difference': max(tiles),
            'matched': mean <= 20 and max(tiles) <= 80}


def storage_replay_boundary(saved_actions, logged_actions, replay_last_actions=0):
    """First recorded action to replay after loading a browser save.

    Some games persist inventory but lose transient puzzle selections. An
    operator may replay a small, source-backed tail after navigating to the
    recorded view; the normal visual restore gate still has to pass.
    """
    if not isinstance(replay_last_actions, int) or not 0 <= replay_last_actions <= 10:
        raise ValueError("Storage replay tail must contain 0–10 recorded actions")
    if saved_actions > logged_actions:
        raise ValueError("Saved storage is ahead of the action log; refusing to resume")
    if replay_last_actions > saved_actions:
        raise ValueError("Storage replay tail exceeds actions represented by the save")
    return saved_actions - replay_last_actions


def retained_checkpoint(source):
    """The nearest retained-conversation checkpoint in a resume ancestry.

    Returns ``(folder, path)`` or ``(None, None)``. The checkpoint records the
    exact running conversation so a retained episode can continue after an
    interrupted request instead of being resumable only as a fresh arm.
    """
    if not source:
        return None, None
    for folder, _ in reversed(resume_sources(source)):
        path = folder / "retained-conversation.json"
        if path.is_file():
            return folder, path
    return None, None


def conversation_image_loader(roots):
    """Resolve a checkpoint image reference to bytes, across the resume ancestry.

    A reference is ``{"run": <folder name>, "file": <before.png>}``. Only folders
    in this run's own ancestry may be read, and only plain ``.png`` names, so a
    checkpoint can never pull an arbitrary file into the model's context.
    """
    by_name = {}
    for folder in roots:
        by_name.setdefault(folder.name, folder)

    def load(ref):
        if not isinstance(ref, dict) or not isinstance(ref.get("run"), str) or not isinstance(ref.get("file"), str):
            raise ValueError(f"invalid checkpoint image reference: {ref!r}")
        folder = by_name.get(ref["run"])
        if folder is None:
            raise ValueError(f"checkpoint references run {ref['run']!r}, outside the resume ancestry")
        name = ref["file"]
        if Path(name).name != name or Path(name).suffix.lower() != ".png":
            raise ValueError(f"invalid checkpoint image filename: {name!r}")
        path = folder / name
        if not path.is_file():
            raise ValueError(f"checkpoint image is missing: {path}")
        return path.read_bytes()

    return load


def manual_action(raw):
    defaults = {"x": None, "y": None, "end_x": None, "end_y": None,
                "key": None, "milliseconds": 100, "note": "manual", "memory": ""}
    return Action.model_validate(defaults | json.loads(raw))


def arles_reset_confirmation_visible(image_bytes):
    """Detect the bordered Arles progress-loss dialog before its Yes click.

    The fixed game crop is 800x480. The modal's black rectangular border is
    independent of its animated wood texture and absent from the title screen.
    """
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    if image.size != (800, 480):
        return False
    border = ([(x, 132) for x in range(230, 545, 20)] +
              [(x, 315) for x in range(230, 545, 20)] +
              [(230, y) for y in range(135, 315, 20)] +
              [(544, y) for y in range(135, 315, 20)])
    return sum(max(image.getpixel(point)) < 20 for point in border) >= 40


def destructive_arles_reset(png, action, game_url):
    """Protect recorded progress from the game's explicit Reset Game dialog."""
    from .games import GAMES
    if game_url != GAMES['arles'].url:
        return False
    point_in_yes = lambda x, y: x is not None and y is not None and 275 <= x <= 360 and 250 <= y <= 305
    confirms = ((action.kind in {'click', 'drag'} and
                 (point_in_yes(action.x, action.y) or
                  (action.kind == 'drag' and point_in_yes(action.end_x, action.end_y)))) or
                (action.kind == 'key' and action.key in {'Enter', 'Space'}))
    return confirms and arles_reset_confirmation_visible(png)


def arles_first_scene_visible(image_bytes):
    """Recognize Arles's empty-inventory bedroom, rather than its splash/title."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    if image.size != (800, 480):
        return False
    # Six empty white inventory slots and the blue bedroom door are present in
    # independently verified Arles starts; neither appears on splash/title.
    slots = [image.getpixel((750, y)) for y in (70, 140, 205, 275, 345, 410)]
    door = image.getpixel((540, 330))
    return all(min(rgb) >= 230 for rgb in slots) and door[2] > door[0] + 55 and door[1] > door[0] + 35


def _arles_text_fraction(image, box):
    pixels = image.crop(box).getdata()
    return sum(min(rgb) >= 185 and max(rgb) - min(rgb) < 50 for rgb in pixels) / (
        (box[2] - box[0]) * (box[3] - box[1]))


def arles_continue_visible(image_bytes):
    """Recognize the red launch splash, never a playable scene or Play menu."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    if image.size != (800, 480):
        return False
    pixels = image.crop((280, 100, 520, 210)).getdata()
    red_fraction = sum(red > green * 1.35 and red > blue * 1.2
                       for red, green, blue in pixels) / (240 * 110)
    return red_fraction > 0.6 and _arles_text_fraction(image, (300, 350, 500, 420)) > 0.025


def arles_play_menu_visible(image_bytes):
    """Require both the title and Play lettering before sending the Play click."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    if image.size != (800, 480) or arles_first_scene_visible(image_bytes):
        return False
    # The Newgrounds outer overlay has a large pale triangle/circle in the
    # center that previously satisfied both loose text-density checks.
    return (_arles_text_fraction(image, (300, 160, 500, 300)) < 0.20 and
            _arles_text_fraction(image, (280, 100, 520, 210)) > 0.04 and
            _arles_text_fraction(image, (340, 290, 460, 345)) > 0.06 and
            not arles_continue_visible(image_bytes))


def arles_outer_overlay_visible(image_bytes):
    """Recognize Newgrounds' large central play icon before Ruffle starts."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    return (image.size == (800, 480) and
            _arles_text_fraction(image, (300, 160, 500, 300)) > 0.20 and
            not arles_first_scene_visible(image_bytes))


def arles_hardware_notice_visible(image_bytes):
    """Recognize Ruffle's white hardware-acceleration notice over the game."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    return (image.size == (800, 480) and
            _arles_text_fraction(image, (50, 10, 750, 90)) > 0.70)


def finish_arles_fresh_setup(page, folder, crop, index):
    """Wait for each observed launch state; fail closed without model requests."""
    game_crop = {'x': 240, 'y': 229, 'width': 800, 'height': 480}
    notice_dismissed = False

    def wait_for(*predicates):
        nonlocal notice_dismissed
        for _ in range(90):
            shot = page.screenshot(clip=game_crop)
            if arles_hardware_notice_visible(shot):
                page.screenshot(path=str(folder / 'setup-hardware-notice.png'))
                if notice_dismissed:
                    raise ValueError('Arles hardware notice returned after dismissal')
                click(996, 250)
                notice_dismissed = True
                continue
            for name, predicate in predicates:
                if predicate(shot):
                    page.screenshot(path=str(folder / f'setup-{name}.png'))
                    return name
            page.wait_for_timeout(1000)
        page.screenshot(path=str(folder / 'setup-unverified.png'))
        raise ValueError('Arles setup did not reach the verified launch state')

    def click(x, y):
        nonlocal index
        action = manual_action(json.dumps({'kind': 'click', 'x': x, 'y': y}))
        execute(page, action, crop)
        page.wait_for_timeout(1000)
        index += 1
        name = f'setup-{index:04d}.png'
        page.screenshot(path=str(folder / name))
        append(folder / 'setup.jsonl', {'action': action.model_dump(), 'after': name})

    state = wait_for(('outer-play', arles_outer_overlay_visible),
                     ('continue', arles_continue_visible), ('play', arles_play_menu_visible))
    if state == 'outer-play':
        click(646, 474)
        state = wait_for(('continue', arles_continue_visible), ('play', arles_play_menu_visible))
    if state == 'continue':
        # This is the observed Rusty Lake launch splash. Record its presence
        # and advance once; a saved-game screen still cannot satisfy Play +
        # the empty-inventory first-scene gate below.
        click(640, 600)
        wait_for(('play', arles_play_menu_visible))
    click(635, 560)
    wait_for(('ready', arles_first_scene_visible))
    return index


def seasons_first_scene_visible(image_bytes):
    """Recognize the empty-inventory Spring 1964 clock room."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    if image.size != (800, 480):
        return False
    if not all(min(image.getpixel((750, y))) >= 240 for y in (70, 140, 205, 275, 345, 410)):
        return False
    anchors = (((350, 150), (190, 178, 158)),  # grandfather clock
               ((180, 300), (182, 204, 110)),  # green dresser
               ((400, 100), (172, 171, 159)))  # patterned wall
    return sum(max(abs(actual - target) for actual, target in
                   zip(image.getpixel(point), expected)) <= 35
               for point, expected in anchors) >= 2


def seasons_outer_overlay_visible(image_bytes):
    """Recognize the Newgrounds play overlay without matching the Spring room."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    return (image.size == (800, 480) and
            all(all(150 <= channel <= 205 for channel in image.getpixel(point))
                for point in ((400, 180), (400, 220), (400, 240))))


def seasons_title_visible(image_bytes):
    """Recognize the Cube Escape: Seasons menu before its Play click."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    return (image.size == (800, 480) and
            arles_play_menu_visible(image_bytes) and
            not seasons_first_scene_visible(image_bytes))


def seasons_memory_select_visible(image_bytes):
    """Recognize the unlocked Spring card on the memory selector."""
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    if image.size != (800, 480):
        return False
    card = image.getpixel((215, 230))
    background = image.getpixel((330, 230))
    return (min(card) >= 185 and max(background) <= 80 and
            max(image.getpixel((750, 70))) < 30)


def finish_seasons_fresh_setup(page, folder, crop, index):
    """Advance only observed launch screens; stop before any model request on failure."""
    game_crop = {'x': 240, 'y': 229, 'width': 800, 'height': 480}
    controls = (
        ('outer-play', seasons_outer_overlay_visible, (647, 475)),
        ('continue', arles_continue_visible, (638, 600)),
        ('play', seasons_title_visible, (640, 565)),
        ('spring', seasons_memory_select_visible, (455, 518)),
    )
    clicked = set()

    def click(name, x, y):
        nonlocal index
        page.screenshot(path=str(folder / f'setup-{name}.png'))
        action = manual_action(json.dumps({'kind': 'click', 'x': x, 'y': y}))
        execute(page, action, crop)
        page.wait_for_timeout(1000)
        index += 1
        after = f'setup-{index:04d}.png'
        page.screenshot(path=str(folder / after))
        append(folder / 'setup.jsonl', {'action': action.model_dump(), 'after': after})
        clicked.add(name)

    for _ in range(180):
        shot = page.screenshot(clip=game_crop)
        if seasons_first_scene_visible(shot):
            page.screenshot(path=str(folder / 'setup-ready.png'))
            return index
        if arles_hardware_notice_visible(shot):
            if 'hardware-notice' not in clicked:
                click('hardware-notice', 996, 251)
                continue
        else:
            for name, visible, (x, y) in controls:
                if name not in clicked and visible(shot):
                    click(name, x, y)
                    break
            else:
                page.wait_for_timeout(1000)
            continue
        page.wait_for_timeout(1000)
    page.screenshot(path=str(folder / 'setup-unverified.png'))
    raise ValueError('Seasons setup did not reach the empty-inventory Spring 1964 room')


def mill_first_scene_visible(image_bytes):
    """Recognize the fresh Mill machine room with empty inventory.

    Anchors come from independent saved first-scene captures. Requiring both
    the machine and six blank inventory slots rejects a loader, title, map,
    or later room before a paid decision is sent.
    """
    from PIL import Image
    image = Image.open(BytesIO(image_bytes)).convert('RGB')
    if image.size != (800, 480):
        return False
    if not all(min(image.getpixel((750, y))) >= 240 for y in (70, 140, 205, 275, 345, 465)):
        return False
    anchors = (((360, 215), (90, 90, 86)), ((365, 300), (112, 110, 109)),
               ((320, 185), (117, 117, 99)), ((418, 200), (249, 247, 243)),
               ((120, 210), (48, 48, 42)), ((570, 215), (191, 174, 148)))
    matches = sum(max(abs(actual - target) for actual, target in
                      zip(image.getpixel(point), expected)) <= 25
                  for point, expected in anchors)
    return matches >= 5


def first_scene_visible(game_key, image_bytes):
    if game_key == 'arles':
        return arles_first_scene_visible(image_bytes)
    if game_key == 'the-mill':
        return mill_first_scene_visible(image_bytes)
    if game_key == 'seasons':
        return seasons_first_scene_visible(image_bytes)
    return None


def setup_console(page, folder, width, height, saved_game=False, target='title', game_key=None):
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
        raw = input("setup> ").strip()
        if raw == "ready":
            if target == 'first-scene' and not saved_game and game_key == 'arles':
                screenshot = page.screenshot(clip={'x': 240, 'y': 229, 'width': 800, 'height': 480})
                if not arles_first_scene_visible(screenshot):
                    raise ValueError('Arles setup is not at the empty-inventory first playable room')
            if target == 'first-scene' and not saved_game and game_key == 'the-mill':
                screenshot = page.screenshot(clip={'x': 240, 'y': 229, 'width': 800, 'height': 480})
                if not mill_first_scene_visible(screenshot):
                    raise ValueError('Mill setup is not at the empty-inventory first playable machine room')
            if target == 'first-scene' and not saved_game and game_key == 'seasons':
                screenshot = page.screenshot(clip={'x': 240, 'y': 229, 'width': 800, 'height': 480})
                if not seasons_first_scene_visible(screenshot):
                    page.screenshot(path=str(folder / 'setup-unverified.png'))
                    raise ValueError('Seasons setup is not at the empty-inventory Spring 1964 room')
            return
        if raw == "q":
            raise KeyboardInterrupt
        if raw == 'arles-fresh':
            if saved_game or game_key != 'arles' or target != 'first-scene':
                raise ValueError('Arles fresh setup command requires a fresh first-scene target')
            index = finish_arles_fresh_setup(page, folder, crop, index)
            return
        if raw == 'seasons-fresh':
            if saved_game or game_key != 'seasons' or target != 'first-scene':
                raise ValueError('Seasons fresh setup command requires a fresh first-scene target')
            finish_seasons_fresh_setup(page, folder, crop, index)
            return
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


def replay_delay_ms(decision_seconds, cap_ms=None):
    """Return replay wait and omitted delay without altering recorded source timing."""
    original = float(decision_seconds) * 1000
    if not math.isfinite(original) or original < 0:
        raise ValueError("Invalid recorded decision delay for replay")
    actual = min(original, cap_ms) if cap_ms is not None else original
    return actual, (original - actual) / 1000


def run(args, *, accounting=None):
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
    if args.steps < 1 or args.minutes <= 0 or args.token_budget < 1 or args.max_output_tokens < 1:
        raise ValueError("Run budgets must be positive.")
    if args.history < 0 or args.settle_ms < 0 or args.settle_ms > 10000:
        raise ValueError("Invalid history length or settle time.")
    cost_budget = getattr(args, "estimated_cost_budget", None)
    if cost_budget is not None and cost_budget <= 0:
        raise ValueError("The estimated-cost budget must be positive")
    replay_cap = getattr(args, "replay_delay_cap_ms", None)
    if replay_cap is not None:
        if not isinstance(replay_cap, int) or not 0 <= replay_cap <= 60000:
            raise ValueError("Replay delay cap must be 0 to 60000 milliseconds")
        if not getattr(args, "resume_run", None) or accounting is not None:
            raise ValueError("Replay delay cap requires a non-accounted --resume-run")
    invalid_policy = getattr(args, "invalid_action_policy", "stop")
    if invalid_policy not in {"stop", "feedback"}:
        raise ValueError("Unknown invalid-action policy")
    feedback_mode = invalid_policy == "feedback"
    if feedback_mode and args.mode != "model":
        raise ValueError("Invalid-action feedback is a model-mode condition")
    if accounting is not None and (not feedback_mode or not getattr(args, 'efficient', False) or args.steps > 1000):
        raise ValueError('Accounted episodes require efficiency feedback mode and at most 1000 returned decisions')
    recovery_plan = None
    if accounting is not None and getattr(args, 'resume_run', None):
        from .accounted_resume import plan_resume
        recovery_plan = plan_resume(args.resume_run, args, accounting)
    if getattr(args, "token_limit_feedback", False) and not feedback_mode:
        raise ValueError("Token-limit feedback requires invalid-action feedback mode")
    memory_mode = getattr(args, "memory", "stateless")
    if memory_mode not in {"stateless", "retained"}:
        raise ValueError("Unknown memory mode")
    # Paradigm3 uses the upstream conversation with browser and provider adapters.
    harness_name = getattr(args, "harness", "stateless") or "stateless"
    from .harness import REGISTRY as _REGISTRY
    if harness_name not in _REGISTRY:
        raise ValueError(f"Unknown harness {harness_name!r}; choose from {sorted(_REGISTRY)}")
    selected_harness = build_harness(
        harness_name, explicit_action_schema=bool(getattr(args, "explicit_action_schema", False)))
    resume_source = Path(args.resume_run).resolve() if getattr(args, "resume_run", None) else None
    resume_is_retained = bool(resume_source and (resume_source / "retained-conversation.json").is_file())
    resume_is_sinking_star = bool(resume_source and (resume_source / "sinking-star-conversation.json").is_file())
    if harness_name == "paradigm3":
        if memory_mode != "retained":
            raise ValueError("The paradigm3 harness requires --memory retained")
        if accounting is not None:
            raise ValueError("The accounted request ledger does not yet support Sinking Star tool calls")
        if resume_source and not resume_is_sinking_star:
            raise ValueError("Sinking Star resume requires its conversation checkpoint")
    if harness_name == "stateless" and memory_mode != "stateless":
        raise ValueError("The stateless harness requires --memory stateless")
    if harness_name == "retain_all_history":
        if memory_mode != "retained":
            raise ValueError(f"The {harness_name} harness requires --memory retained")
        if not getattr(args, "explicit_action_schema", False):
            raise ValueError(f"The {harness_name} harness requires the explicit action schema")
        if resume_source and not resume_is_retained:
            raise ValueError(f"The {harness_name} harness can only resume a run that wrote a "
                             "retained-conversation.json checkpoint")
    if memory_mode == "retained" and args.mode != "model":
        raise ValueError("Retained-reasoning memory is a model-mode condition")
    if memory_mode == "retained" and harness_name != "paradigm3" and not getattr(args, "explicit_action_schema", False):
        raise ValueError("Retained-reasoning memory requires the explicit action schema")
    if memory_mode == "retained" and resume_source and not (resume_is_retained or resume_is_sinking_star):
        raise ValueError("Retained-reasoning memory cannot resume a stateless run")
    if memory_mode == "retained" and not feedback_mode:
        raise ValueError("Retained-reasoning memory requires invalid-action feedback mode")
    folder = Path(args.output) / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:8])
    folder.mkdir(parents=True)
    write_json(folder / "config.json", vars(args) | {"provider": "openrouter", "base_url": "https://openrouter.ai/api/v1"})
    if accounting is not None:
        write_json(folder / 'request-accounting.json', accounting.metadata())
    if recovery_plan is not None:
        write_json(folder / 'recovery-plan.json', recovery_plan)
    summary = {"status": "initializing", "completion_verified": None, "actions_executed": 0,
               "input_tokens": 0, "output_tokens": 0, "total_tokens": 0, "estimated_cost_usd": 0}
    if feedback_mode:
        summary.update(decisions_received=0, invalid_actions=0, budget_unit="decision_turns")
    returned_failure_policy = ReturnedFailurePolicy()
    transient_retry_policy = TransientRetryPolicy()
    print(f"Run: {folder.resolve()}", flush=True)
    start = None
    source = Path(args.resume_run).resolve() if getattr(args, "resume_run", None) else None
    storage_source = Path(args.resume_storage_from).resolve() if getattr(args, "resume_storage_from", None) else None
    replay_last_actions = getattr(args, "resume_storage_replay_last_actions", 0)
    if replay_last_actions and not storage_source:
        raise ValueError("Storage replay tail requires --resume-storage-from")
    if storage_source and (not source or storage_source not in [p for p, _ in resume_sources(source)]):
        raise ValueError("Storage source must belong to the resumed run's ancestry")
    sinking_image_refs = {}
    if source:
        ancestry = [folder for folder, _ in resume_sources(source)]
        load_image = conversation_image_loader(ancestry)
        for prior in ancestry:
            for manifest_path in sorted(prior.glob('*-request-manifest.json')):
                manifest = json.loads(manifest_path.read_text())
                if manifest.get("schema_version") == 2:
                    verify_sinking_request_manifest(manifest, load_image)
                else:
                    verify_request_manifest_images(manifest, load_image)
            for frame in prior.glob('*-before.png'):
                sinking_image_refs[hashlib.sha256(frame.read_bytes()).hexdigest()] = {
                    "run": prior.name, "file": frame.name}
    storage_actions = None   # executed actions the loaded save already reflects
    if storage_source:
        saved_counts = json.loads((storage_source / ("checkpoint.json" if (storage_source / "checkpoint.json").exists() else "summary.json")).read_text())
        logged = [json.loads(line) for line in (storage_source / "steps.jsonl").read_text().splitlines()]
        logged_count = sum(bool(entry.get("after")) and not entry.get("error") and entry.get("executed", True) is True for entry in logged)
        saved_actions = saved_counts.get("actions_executed")
        if not isinstance(saved_actions, int):
            saved_actions = logged_count
        storage_actions = storage_replay_boundary(saved_actions, logged_count, replay_last_actions)
        if storage_actions != logged_count:
            # The save (and its checkpoint) is written every 10 decisions, so it
            # may trail the action log. An explicit small overlap also restores
            # transient state not represented by browser storage.
            print(f"Replaying {logged_count - storage_actions} recorded action(s) after the browser save", flush=True)
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=args.headless)
            context = browser.new_context(viewport={"width": args.width, "height": args.height},
                                          device_scale_factor=1, locale="en-US",
                                          storage_state=str(storage_source / "browser-storage.json") if storage_source else None)
            page = context.new_page()
            game_resources = []
            def record_resource(response):
                record = game_resource_record(response)
                if record is not None:
                    game_resources.append(record)
            page.on("response", record_resource)
            try:
                navigation_response = page.goto(args.url, wait_until="domcontentloaded", timeout=60000)
                restored = []
                if source:
                    chain = resume_sources(source)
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
                    from . import games
                    if (not storage_source and chain[0][1].get('setup_target') == 'first-scene'
                            and args.url == games.GAMES['arles'].url):
                        # Arles's Continue and Play screens load asynchronously. Blindly
                        # replaying the saved setup clicks can leave the restored run on
                        # the title screen even though the original reached the bedroom.
                        finish_arles_fresh_setup(page, folder, full, 0)
                    else:
                        for line in setup_log.read_text().splitlines() if setup_log.exists() and not storage_source else []:
                            execute(page, Action.model_validate(json.loads(line)["action"]), full)
                            page.wait_for_timeout(1000)
                    if storage_source:
                        setup_console(page, folder, args.width, args.height, saved_game=True)
                    restore_crop = dict(zip(("x", "y", "width", "height"), args.crop))
                    if not storage_source and chain[0][1].get('setup_target') == 'first-scene':
                        from . import games
                        game_key = next((key for key, game in games.GAMES.items() if game.url == args.url), None)
                        first = chain[0][0] / '0000-before.png'
                        source_rows = [json.loads(line) for line in (chain[0][0] / 'steps.jsonl').read_text().splitlines() if line]
                        if not source_rows or source_rows[0].get('before') != first.name:
                            raise ValueError('Resume source lacks its first recorded frame')
                        source_png = first.read_bytes()
                        if hashlib.sha256(source_png).hexdigest() != source_rows[0].get('before_sha256'):
                            raise ValueError('Resume source first frame failed its recorded SHA-256 check')
                        restored_start = page.screenshot(path=str(folder / 'restore-start.png'), clip=restore_crop)
                        source_ok = first_scene_visible(game_key, source_png)
                        restored_ok = first_scene_visible(game_key, restored_start)
                        write_json(folder / 'restore-start-check.json', {
                            'game': game_key, 'source': str(first),
                            'source_sha256': hashlib.sha256(source_png).hexdigest(),
                            'restored_sha256': hashlib.sha256(restored_start).hexdigest(),
                            'source_first_scene': source_ok, 'restored_first_scene': restored_ok})
                        if source_ok is not True or restored_ok is not True:
                            raise ValueError('Resume setup did not restore the verified first playable scene')
                        if recovery_plan is not None or replay_cap is not None:
                            check = replay_frame_check(folder / 'restore-start.png', first)
                            write_json(folder / 'restore-start-frame-check.json', check)
                            if not check['matched']:
                                raise ValueError('Replay start differs from the original playable scene')
                    # Directories before the storage source are already baked into
                    # that source's loaded save. Inside the storage source itself the
                    # save reflects only its first `storage_actions` executed actions
                    # (written every 10 decisions), so replay just the tail after
                    # them. Never replay the whole episode.
                    chain_dirs = [p for p, _ in chain]
                    before = set(chain_dirs[:chain_dirs.index(storage_source)]) if storage_source else set()
                    seen_in_source = 0
                    omitted_failed_transport_seconds = 0.0
                    omitted_replay_decision_seconds = 0.0
                    recorded = [(prior, config["settle_ms"], line) for prior, config in chain
                                for line in (prior / "steps.jsonl").read_text().splitlines()]
                    failed_tail_step = None
                    if recovery_plan is not None:
                        from .accounted_resume import recoverable_provider_stop
                        source_summary = json.loads((source / 'summary.json').read_text())
                        if recoverable_provider_stop(source, source_summary):
                            failed_tail_step = source_summary['decisions_received'] - 1
                    for prior, settle_ms, line in recorded:
                        entry = json.loads(line)
                        if entry.get("decision_recorded") and (not entry.get("after") or entry.get("execution_uncertain")):
                            raise ValueError("Cannot replay a decision with uncertain execution or missing evidence")
                        if not entry.get("after") or entry.get("error"):
                            continue
                        executed = entry.get("executed", True) is True
                        is_storage_source = storage_source is not None and prior == storage_source
                        skip = prior in before or (is_storage_source and seen_in_source < (storage_actions or 0))
                        if executed and is_storage_source:
                            seen_in_source += 1
                        if not skip:
                            failed_transport_tail = (prior == source and entry.get('step') == failed_tail_step
                                                     and executed is False)
                            if failed_transport_tail:
                                omitted_failed_transport_seconds += entry.get('decision_seconds', 0) + settle_ms / 1000
                            else:
                                delay_ms, omitted = replay_delay_ms(entry.get("decision_seconds", 0), replay_cap)
                                omitted_replay_decision_seconds += omitted
                                page.wait_for_timeout(delay_ms)
                            if executed:
                                execute(page, Action.model_validate(entry["action"]), restore_crop)
                            if not failed_transport_tail:
                                page.wait_for_timeout(settle_ms)
                        entry["step"] = len(restored)
                        restored.append(entry)
                        if not skip and len(restored) % 10 == 0:
                            frame = folder / f"restore-{len(restored):04d}.png"
                            page.screenshot(path=str(frame), clip=restore_crop)
                            if recovery_plan is not None or replay_cap is not None:
                                source_frame = prior / entry['after']
                                if hashlib.sha256(source_frame.read_bytes()).hexdigest() != entry['after_sha256']:
                                    raise ValueError('Replay checkpoint source frame failed its recorded SHA-256 check')
                                check = replay_frame_check(frame, source_frame)
                                write_json(folder / f"restore-{len(restored):04d}-check.json", check)
                                if not check['matched']:
                                    raise ValueError(f'Replay diverged at recorded decision {len(restored)}')
                            print(f"Restored {len(restored)} recorded actions (no API calls)", flush=True)
                    restored_png = page.screenshot(path=str(folder / "restored.png"), clip=restore_crop)
                    restored_sha = hashlib.sha256(restored_png).hexdigest()
                    source_final = source / 'final.png'
                    if not source_final.is_file():
                        # An interrupted run may have no final.png; its last
                        # recorded after-frame is still a source-backed view.
                        source_rows = [json.loads(line) for line in (source / 'steps.jsonl').read_text().splitlines() if line]
                        last_after = next((row for row in reversed(source_rows) if row.get('after')), None)
                        if last_after is None:
                            raise ValueError('No source final or recorded after-frame for restore comparison')
                        source_final = source / last_after['after']
                        if hashlib.sha256(source_final.read_bytes()).hexdigest() != last_after['after_sha256']:
                            raise ValueError('Source comparison frame failed its recorded SHA-256 check')
                    source_sha = hashlib.sha256(source_final.read_bytes()).hexdigest()
                    if recovery_plan is not None or replay_cap is not None:
                        check = replay_frame_check(folder / 'restored.png', source_final)
                        write_json(folder / 'restore-final-check.json', check)
                        if not check['matched']:
                            raise ValueError('Replay final scene or inventory differs from the source')
                    # Persist the exact pair before an operator compares scene,
                    # inventory, and progress. A prewritten bare "continue" can
                    # no longer authorize an unseen restoration.
                    context.storage_state(path=str(folder / "restored-browser-storage.json"), indexed_db=True)
                    write_json(folder / "restoration.json", {"source": str(source.resolve()),
                        "source_final_sha256": source_sha, "restored_sha256": restored_sha,
                        "method": "storage_plus_action_replay" if storage_source else "recorded_action_replay",
                        "storage_source": str(storage_source) if storage_source else None,
                        "storage_replay_last_actions": replay_last_actions,
                        "omitted_failed_transport_seconds": omitted_failed_transport_seconds,
                        "replay_delay_cap_ms": replay_cap,
                        "omitted_replay_decision_seconds": omitted_replay_decision_seconds,
                        "actions": sum(entry.get("executed", True) is True for entry in restored), "decisions": len(restored)})
                    challenge = 'continue ' + restored_sha[:12]
                    answer = input(f"Compare restored.png with {source_final}; type '{challenge}' only if state matches: ").strip()
                    if answer != challenge:
                        raise ValueError("Restored state not confirmed")
                    if recovery_plan is not None or replay_cap is not None:
                        confirmed_frame = folder / 'confirmed-restored.png'
                        page.screenshot(path=str(confirmed_frame), clip=restore_crop)
                        confirmed_check = replay_frame_check(confirmed_frame, source_final)
                        write_json(folder / 'confirmed-restored-check.json', confirmed_check)
                        if not confirmed_check['matched']:
                            raise ValueError('Game state changed while awaiting restore confirmation')
                        if recovery_plan is not None:
                            from .accounted_resume import verify_sources
                            verify_sources(recovery_plan)
                        write_json(folder / 'restoration-review.json', {
                            'operator_confirmed': True, 'restored_sha256': restored_sha,
                            'source_final_sha256': source_sha})
                elif console:
                    from . import games
                    game_key = next((key for key, game in games.GAMES.items() if game.url == args.url), None)
                    setup_console(page, folder, args.width, args.height,
                                  target=getattr(args, 'setup_target', 'title'), game_key=game_key)
                elif not args.skip_setup:
                    print("Launch the game manually. Handle any browser verification yourself.\n"
                          "Stop at the same NEW GAME/title screen for every run; do not solve puzzles.\n"
                          "Keep the browser at its fixed size and scroll the whole game into view.", flush=True)
                    input("Press Enter here when ready: ")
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
                if args.mode == "model" and harness_name != "paradigm3":
                    client = create_client(timeout=getattr(args, "api_timeout", 120))
                history, memory, last_action_error = [], "", None
                last_override = None
                conversation = None
                sinking_conversation = None
                sinking_prior_weighted = 0.0
                sinking_prior_cost = 0.0
                sinking_nudges = 0
                observation_refs = []
                if harness_name == "paradigm3":
                    sinking_client = create_sinking_star_client(
                        args.model, args.effort, args.max_output_tokens,
                        getattr(args, "provider_only", None),
                        timeout=getattr(args, "api_timeout", 120))
                    if resume_source:
                        state = json.loads((resume_source / "sinking-star-conversation.json").read_text())
                        sinking_conversation = restore_sinking_star_conversation(
                            sinking_client, state["conversation"], openrouter=True)
                        sinking_prior_weighted = float(state["weighted_tokens"])
                        sinking_prior_cost = (float(state["estimated_cost_usd"])
                                              if state["estimated_cost_usd"] is not None else None)
                        sinking_nudges = int(state["nudges"])
                        if state["decisions"] != len(restored):
                            raise ValueError("Sinking Star checkpoint and restored action log disagree")
                    else:
                        sinking_conversation = new_openrouter_conversation(
                            sinking_client, images_in_context=getattr(args, "memory_images", None))
                    write_json(folder / "harness.json", {"harness": selected_harness.meta(),
                        "upstream_commit": "01f66eb02b8a4c11646debbf4c1e717116a03cc1",
                        "provider_compaction": "openrouter-context_management+upstream-trigger",
                        "browser_action_adapter": "act"})
                elif memory_mode == "retained":
                    # Seed the historical retain-all-history conversation.
                    initial_ctx = HarnessContext(
                        png=png, crop=crop, history=(), memory="", condition=args.condition,
                        action_budget={} if getattr(args, "efficient", False) else None,
                        last_action_error=None)
                    retained_instructions = selected_harness.build_messages(initial_ctx)[0]["content"]
                    ckpt_folder, ckpt_path = retained_checkpoint(source)
                    if ckpt_path is not None:
                        # Resume rebuilds the exact conversation; the condition must be
                        # unchanged or the arm is no longer the one that was recorded.
                        state = json.loads(ckpt_path.read_text())
                        if state.get("instructions") != retained_instructions:
                            raise ValueError("Retained checkpoint system prompt does not match this "
                                             "run's condition; refusing to mix conditions")
                        if state.get("image_keep") != getattr(args, "memory_images", None):
                            raise ValueError("Retained checkpoint image_keep differs from --memory-images")
                        conversation = RetainedConversation.from_state(
                            state, conversation_image_loader([p for p, _ in resume_sources(source)]))
                        observation_refs = [entry.get("image") for entry in state["items"]
                                            if entry["kind"] == "observation"]
                        print(f"Resumed retained conversation: {conversation.turns} turns from "
                              f"{ckpt_folder.name}", flush=True)
                    else:
                        conversation = RetainedConversation(
                            instructions=retained_instructions,
                            image_keep=getattr(args, "memory_images", None))
                    write_json(folder / "harness.json", {
                        "harness": selected_harness.meta(),
                        "explicit_action_schema": bool(getattr(args, "explicit_action_schema", False))})
                    write_json(folder / "memory.json", {
                        "mode": "retained", "harness": harness_name,
                        "image_keep": getattr(args, "memory_images", None),
                        "include": ["reasoning.encrypted_content"],
                        "note": "One running conversation per episode; every reply including encrypted "
                                "reasoning is resent each turn. Provider support must be verified, not assumed."})
                if restored:
                    history = [history_entry(entry, entry["step"]) for entry in restored]
                    history = history[-args.history:] if args.history else []
                    memory = next((entry["action"].get("memory", "") for entry in reversed(restored)
                                   if not entry.get("action_error") and "memory" in entry["action"]), "") if args.condition == "notes" else ""
                    summary["prior_actions"] = sum(entry.get("executed", True) is True for entry in restored)
                    if feedback_mode:
                        summary["prior_decisions"] = len(restored)
                        last_action_error = restored[-1].get("action_error")
                    last_override = (restored[-1].get("harness_override")
                                     if restored[-1].get("executed", True) is True else None)
                start = time.monotonic()
                if accounting is not None and len(restored) + args.steps > 1000:
                    raise ValueError('Cumulative accounted episode exceeds 1000 returned decisions')
                summary["status"] = "action_budget"
                for step in range(args.steps):
                    if page.url != game_url:
                        summary["status"] = "unexpected_navigation"
                        break
                    if time.monotonic() - start >= args.minutes * 60:
                        summary["status"] = "time_budget"
                        break
                    if summary["total_tokens"] >= args.token_budget:
                        summary["status"] = "token_budget"
                        break
                    if cost_budget is not None and summary["estimated_cost_usd"] is None:
                        summary["status"] = "cost_unavailable"
                        break
                    if cost_budget is not None and sinking_conversation is not None and sinking_prior_cost is None:
                        summary["status"] = "cost_unavailable"
                        break
                    episode_cost = summary["estimated_cost_usd"]
                    if sinking_conversation is not None and episode_cost is not None:
                        episode_cost = (sinking_prior_cost + episode_cost
                                        if sinking_prior_cost is not None else None)
                    if cost_budget is not None and episode_cost is not None and episode_cost >= cost_budget:
                        summary["status"] = "estimated_cost_budget"
                        break
                    if (sinking_conversation is not None and
                            sinking_prior_weighted + summary.get("weighted_tokens", 0) >= SINKING_STAR_MAX_WEIGHTED_TOKENS):
                        summary["status"] = "weighted_token_budget"
                        break
                    before = f"{step:04d}-before.png"
                    png = snapshot(before)
                    entry = {"step": step, "before": before, "before_sha256": hashlib.sha256(png).hexdigest()}
                    if sinking_conversation is not None:
                        sinking_image_refs[entry["before_sha256"]] = {"run": folder.name, "file": before}
                    step_start = time.monotonic()
                    if sinking_conversation is not None:
                        def save_sinking_request(state):
                            # This is the exact request body that the adapted upstream
                            # client will submit after any explicit compaction and
                            # pending observations are appended.
                            body = sinking_client._body(
                                state.instructions, state.items + state.pending,
                                state.tools, state.cache_key)
                            manifest = sinking_request_manifest(body, sinking_image_refs)
                            manifest.update(model=args.model,
                                            provider_only=getattr(args, "provider_only", None),
                                            before=before, before_sha256=entry["before_sha256"])
                            write_json_exclusive(folder / f"{step:04d}-request-manifest.json", manifest)
                            prepared = getattr(state, "_prepared_compaction", None)
                            if prepared is not None:
                                compact_usage = prepared.get("usage") or {}
                                compact_cost = compact_usage.get("cost")
                                known_cost = (episode_cost + compact_cost
                                              if episode_cost is not None and compact_cost is not None else None)
                                write_json_exclusive(folder / f"{step:04d}-pre-request-compaction.json", {
                                    "conversation": sinking_star_state(state),
                                    "decisions": len(restored) + step,
                                    "weighted_tokens": sinking_prior_weighted +
                                        summary.get("weighted_tokens", 0) +
                                        sinking_star_weighted_usage(compact_usage),
                                    "estimated_cost_usd": known_cost,
                                    "compaction": prepared})
                        action, record, call_id = decide_sinking_star_action(
                            sinking_conversation, png, first=(len(restored) + step == 0),
                            observe=(sinking_nudges == 0), before_request=save_sinking_request)
                        record["action_interface"] = "tool"
                        summary["decisions_received"] += 1
                        for key in ("input_tokens", "output_tokens", "total_tokens"):
                            summary[key] += record["usage"].get(key, 0)
                        summary["weighted_tokens"] = (summary.get("weighted_tokens", 0) +
                                                      record["upstream_weighted_tokens"])
                        reported_cost = record["usage"].get("cost")
                        if reported_cost is not None and summary["estimated_cost_usd"] is not None:
                            summary["estimated_cost_usd"] += float(reported_cost)
                        elif reported_cost is None:
                            summary["estimated_cost_usd"] = None
                        episode_cost = (sinking_prior_cost + summary["estimated_cost_usd"]
                                        if sinking_prior_cost is not None and
                                        summary["estimated_cost_usd"] is not None else None)
                        if action is not None and destructive_arles_reset(png, action, args.url):
                            record["validation_error"] = "Destructive Arles Reset Game confirmation blocked"
                            record["validation_error_kind"] = "destructive_reset"
                        append(folder / "responses.jsonl", {"step": step, **record})
                        entry["usage"] = record["usage"]
                        entry["decision_seconds"] = time.monotonic() - step_start
                        try:
                            feedback, terminal = finish_feedback_turn(
                                page, action, record, entry, crop, args.settle_ms, snapshot)
                        except Exception as error:
                            entry.update(error=str(error), execution_uncertain=True, executed=None)
                            append(folder / "steps.jsonl", entry)
                            raise
                        answer_browser_action(sinking_conversation, call_id, action, feedback, bool(entry["executed"]))
                        summary["actions_executed"] += int(entry["executed"])
                        summary["invalid_actions"] += int(feedback is not None)
                        append(folder / "steps.jsonl", entry)
                        history.append(history_entry(entry, step + len(restored)))
                        history = history[-args.history:] if args.history else []
                        if record.get("no_action_reason") == "model_no_action":
                            sinking_nudges += 1
                            if sinking_nudges < SINKING_STAR_MAX_NUDGES:
                                terminal = None
                        else:
                            sinking_nudges = 0
                        write_json(folder / "sinking-star-conversation.json", {
                            "conversation": sinking_star_state(sinking_conversation),
                            "decisions": len(restored) + step + 1,
                            "weighted_tokens": sinking_prior_weighted + summary["weighted_tokens"],
                            "estimated_cost_usd": episode_cost,
                            "nudges": sinking_nudges})
                        write_json(folder / "progress.json", summary | {"status": "running",
                                   "play_seconds": time.monotonic() - start})
                        if summary["decisions_received"] % 10 == 0 or terminal:
                            context.storage_state(path=str(folder / "browser-storage.json"), indexed_db=True)
                            write_json(folder / "checkpoint.json", checkpoint_counts(summary))
                        if terminal:
                            summary["status"] = "no_action" if sinking_nudges >= SINKING_STAR_MAX_NUDGES else terminal
                            break
                        continue
                    if args.mode == "manual":
                        raw = input('Action JSON (e.g. {"kind":"click","x":200,"y":200}) or q: ')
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
                        turn_ctx = HarnessContext(
                            png=png, crop=crop, history=tuple(history), memory=memory,
                            condition=args.condition, action_budget=action_budget,
                            last_action_error=last_action_error, step=len(restored) + step)
                        messages = selected_harness.build_messages(turn_ctx)
                        if last_override is not None:
                            state = json.loads(messages[1]["content"][0]["text"])
                            state["last_override"] = last_override
                            messages[1]["content"][0]["text"] = json.dumps(state)
                        # Save exactly the text context; the image is stored as before.png.
                        if conversation is not None:
                            observation = messages[1]
                            conversation.enforce_image_limit()
                            sent = conversation.turn_input(observation)
                            current_ref = {'run': folder.name, 'file': before}
                            roots = [folder] + ([p for p, _ in resume_sources(source)] if source else [])
                            manifest = request_manifest(
                                conversation, sent, current_ref, conversation_image_loader(roots))
                            write_json_exclusive(folder / f'{step:04d}-request-manifest.json', manifest)
                            write_json(folder / f"{step:04d}-request.json", {
                                "system": conversation.instructions, "state": json.loads(observation["content"][0]["text"]),
                                "image": before, "memory": "retained",
                                "retained_turns": conversation.turns,
                                "retained_history_turns": conversation.observation_count(),
                                "input_items": len(sent),
                                "trimmed_screenshots": conversation.trimmed_images})
                        else:
                            write_json(folder / f"{step:04d}-request.json", {
                                "system": messages[0]["content"], "state": json.loads(messages[1]["content"][0]["text"]),
                                "image": before})
                        if feedback_mode:
                            accounted_options = {}
                            if accounting is not None:
                                def request_operation(payload):
                                    return accounting.request(client, payload, f'{folder.name}:{step + len(restored)}',
                                                              start + args.minutes * 60,
                                                              on_response=lambda response: write_json(
                                                                  folder / f'{step:04d}-returned-{hashlib.sha256(response.id.encode()).hexdigest()[:12]}.json',
                                                                  response.model_dump(exclude_none=True)))
                                accounted_options['request_operation'] = request_operation
                            if conversation is not None:
                                action, record = decide_retained(
                                    client, args.model, conversation, observation, args.max_output_tokens, args.effort,
                                    token_limit_feedback=getattr(args, "token_limit_feedback", False),
                                    provider_only=getattr(args, "provider_only", None),
                                    retry_policy=transient_retry_policy,
                                    observation_ref={"run": folder.name, "file": before},
                                    expected_input_sha256=manifest['sent_input_sha256'],
                                    **accounted_options)
                            else:
                                action, record = decide(client, args.model, messages, args.max_output_tokens, args.effort,
                                                        invalid_action_policy="feedback", token_limit_feedback=getattr(args, "token_limit_feedback", False),
                                                        provider_only=getattr(args, "provider_only", None),
                                                        retry_policy=transient_retry_policy, **accounted_options)
                            summary["decisions_received"] += 1
                        else:
                            if getattr(args, "provider_only", None):
                                action, record = decide(client, args.model, messages, args.max_output_tokens, args.effort,
                                                        provider_only=args.provider_only)
                            else:
                                action, record = decide(client, args.model, messages, args.max_output_tokens, args.effort)
                        # A harness callback may fail after the provider has settled
                        # the response. Record its usage before calling the harness.
                        for key in ("input_tokens", "output_tokens", "total_tokens"):
                            summary[key] += record["usage"].get(key, 0)
                        reported_cost = record["usage"].get("cost")
                        if reported_cost is not None and summary["estimated_cost_usd"] is not None:
                            summary["estimated_cost_usd"] += float(reported_cost)
                        if action is not None and not record.get("validation_error"):
                            model_action = action.model_dump()
                            action = selected_harness.postprocess(action, turn_ctx)
                            if action.model_dump() != model_action:
                                record["model_action_before_harness"] = model_action
                                record["harness_action"] = action.model_dump()
                                entry["harness_override"] = {
                                    "proposed_action": {k: v for k, v in model_action.items() if k != "memory"},
                                    "executed_action": action.model_dump(exclude={"memory"}),
                                    "message": "The harness changed the proposed game input; the executed action is shown here."}
                        if action is not None and not record.get("validation_error") and destructive_arles_reset(png, action, args.url):
                            record["validation_error"] = "Destructive Arles Reset Game confirmation blocked"
                            record["validation_error_kind"] = "destructive_reset"
                            if not feedback_mode:
                                raise ValueError(record["validation_error"])
                        returned_failure_plan = None
                        if accounting is not None:
                            returned_failure_plan = accounting.returned_failure_plan(record, args.steps - step - 1,
                                                                                      start + args.minutes * 60)
                        elif feedback_mode:
                            # Unaccounted CLI rollout: apply the same bounded
                            # continuation so a returned provider overload does
                            # not terminate a paid run as a false model stop.
                            returned_failure_plan = returned_failure_policy.returned_failure_plan(
                                record, args.steps - step - 1, start + args.minutes * 60)
                        if returned_failure_plan is not None:
                            record['returned_failure_disposition'] = returned_failure_plan
                            record['no_action_reason'] = 'returned_infrastructure_failure'
                            summary['returned_failure_continuations'] = returned_failure_plan['continuations_used']
                        append(folder / "responses.jsonl", {"step": step, **record})
                        if reported_cost is None:
                            # A returned infrastructure failure carries no usage;
                            # it must not void the accumulated cost and trip the
                            # cost-budget guard before the bounded continuation.
                            if returned_failure_plan is None:
                                summary["estimated_cost_usd"] = None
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
                            last_override = entry.get("harness_override") if entry.get("executed") else None
                            history.append(history_entry(entry, step + len(restored)))
                            history = history[-args.history:] if args.history else []
                            if action is not None and last_action_error is None:
                                memory = action.memory if args.condition == "notes" else ""
                            print(f"{step + 1}/{args.steps} decisions: {entry['action']['kind']} — {entry['action']['note']}", flush=True)
                            write_json(folder / "progress.json", summary | {"status": "running", "play_seconds": time.monotonic() - start})
                            if conversation is not None:
                                write_json(folder / "retained-conversation.json", conversation.to_state())
                            if summary["decisions_received"] % 10 == 0 or terminal:
                                context.storage_state(path=str(folder / "browser-storage.json"), indexed_db=True)
                                write_json(folder / "checkpoint.json", checkpoint_counts(summary))
                                if conversation is not None:
                                    write_json(folder / "retained-conversation.json", conversation.to_state())
                            if terminal:
                                if returned_failure_plan is not None:
                                    if returned_failure_plan['continue']:
                                        (accounting.sleep if accounting is not None else time.sleep)(
                                            returned_failure_plan['delay_seconds'])
                                        last_action_error = {'executed': False, 'code': 'returned_infrastructure_failure',
                                            'message': 'The provider returned a transient infrastructure failure. No game input was executed. This response consumed one decision; continue from the current screenshot.'}
                                        continue
                                    summary['status'] = returned_failure_plan['stop_reason']
                                    break
                                summary["status"] = terminal
                                if terminal == "provider_refusal":
                                    raise RuntimeError("Provider refused the prompt; the episode did not finish")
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
                    last_override = entry.get("harness_override")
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
    except KeyboardInterrupt:
        summary["status"] = "interrupted"
    except Exception as e:
        summary["error"] = str(e)
        if summary["status"] != "provider_refusal":
            summary["status"] = "error"
        raise
    finally:
        summary["play_seconds"] = time.monotonic() - start if start else 0
        if recovery_plan is not None:
            prior = recovery_plan['cumulative']
            summary['cumulative'] = {key: prior[key] + summary[key] for key in
                ('decisions_received', 'actions_executed', 'input_tokens', 'output_tokens',
                 'total_tokens', 'invalid_actions', 'play_seconds')}
            summary['cumulative']['estimated_cost_usd'] = (
                None if summary['estimated_cost_usd'] is None else
                prior['estimated_cost_usd'] + summary['estimated_cost_usd'])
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
    r.add_argument("--harness", default="stateless",
                   help="Harness name: stateless, paradigm3, or retain_all_history. "
                        "The latter two require retained memory.")
    r.add_argument("--memory", choices=["stateless", "retained"], default="stateless",
                   help="stateless: rebuild each request from window+note (default). retained: one running "
                        "conversation per episode, every reply resent including encrypted reasoning")
    r.add_argument("--memory-images", type=int, default=None, metavar="N",
                   help="retained memory: keep screenshots on only the newest N observations (default: all)")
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
    r.add_argument("--resume-storage-replay-last-actions", type=int, default=0, metavar="N",
                   help="After loading storage, replay up to 10 recorded source actions to restore transient state; requires visual confirmation")
    r.add_argument("--replay-delay-cap-ms", type=int, default=None, metavar="N",
                   help="On a non-accounted resume, cap each replayed model-response delay in milliseconds; record omitted time")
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
