# LakeBench

**Screenshot-only benchmark for visual agents on Rusty Lake games.**

LakeBench is in development. Its scope is the eight-game roster below, not
only The Lake or the initial three-game calibration subset.

**Continuing this task? Start with the [task handoff](HANDOFF.md)** for verified
counts, the counting method, exact unfinished state, and next actions.

**Evaluation definitions: [Rubrics](RUBRICS.md)** is the single current reference
for the two outcome measures, six process dimensions, rule-versus-LLM methods,
formulas, and code locations. Diagnostics are not extra rubric dimensions.

## Game scope

The approved planned roster has **eight games**: **The Lake, Arles, Seasons,
Case 23, The Mill, Birthday, Theatre, and The Cave**. Selection does not imply
that every build, full-game route, or scoring rubric is validated.

The Lake, Arles, and Case 23 were the initial **C1 development-calibration
subset**, not the final benchmark roster. Model-free reference collection and
compatibility work should also cover the other approved games; unfinished
Case 23 work is not a prerequisite for starting those references. Following the
[suggested-playtime check](reports/game-lengths-2026-10-13.md), based on
HowLongToBeat's Main Story estimates rather than video length, the initial queue
favored shorter games. Core development now uses the five completed references:
**The Lake, Arles, The Mill, Theatre and Seasons**. Birthday is deferred because
its real-time poster segment remains a development obstacle; its partial trace
is preserved, not scored as a model failure. Case 23 also remains deferred.
The eight-game roster is retained as the broader candidate scope. The Cave
remains held for rendering/provenance review. Harvey's Box is outside the
approved roster pending its audio/timing review.

Five walkthrough-assisted, unoptimized completion routes are now recorded:
**The Lake: 206**, **Arles: 428**, **The Mill: 495**, **Theatre: 617 through the
ending (618 total)**, and **Seasons: 781 inputs**. They retain misses and
corrections and do not establish minimum solution lengths, final model budgets,
or frozen rubrics. Birthday is deferred at 257 inputs, incomplete; Case 23 is deferred and The
Cave remains held for review. Theatre and Seasons were AI-operated references
with no benchmark-player API calls.
See the [step counts and measurement method](reports/reference-step-counts.md)
and the [scope update](reports/benchmark-scope-2026-10-13.md).

## Project status

See the [documentation index](reports/README.md) for current progress, the approved
C1 calibration settings, validation evidence, historical results, and unresolved work.

The [local reference/recovery update](reports/local-reference-recovery-2026-10-12.md)
includes an isolated, tested development-code snapshot and a
[reference-discipline skill](.agents/skills/lakebench-reference-discipline/SKILL.md).
That historical update predates the completions recorded above. No new paid
comparisons are released by this documentation update.

The harness captures cropped game images, asks an OpenRouter Responses model for one typed action,
executes it with Playwright, and saves a reviewable trajectory. The model gets no
DOM, walkthroughs, game source, or internal game state. The current model adapter
uses OpenRouter’s OpenAI-compatible Responses API with the same Action schema.

The examples below retain the original The Lake default. They are not a frozen
eight-game launch matrix. Development spending controls and calibration trials
are separate from the benchmark's eventual public protocol. This is an
independent evaluation project, not an official Rusty Lake product; game assets
are not distributed in this repository.

## Setup

Python 3.11+ is required. From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" python -m playwright install chromium
```

The harness automatically uses the project `.browsers` directory if present.
On a Linux machine missing Chromium system libraries, install the dependencies
reported by Playwright through your normal system package manager.

## 1. Verify launch and choose the game rectangle (no API key)

```bash
python -m lakebench run --mode probe
```

A new headed Chromium window opens at https://www.newgrounds.com/portal/view/657107.
Handle any browser verification yourself, launch the game, scroll it fully into
view, and stop at the title/new-game screen. Press Enter in the terminal to capture
`initial.png`. Do not resize the fixed 1280×900 viewport or use browser zoom.
The browser closes after capture; the screenshot remains in the printed run folder.

Use that image to determine the **game-only** rectangle in pixels, measured from the
viewport's top-left. Pass it as `--crop X Y WIDTH HEIGHT`. These are not fixed values:
Newgrounds' layout and player size may differ on your computer. Probe captures are
not proof that the game is playable; inspect the resulting image.

Newgrounds loads this game through Ruffle. Wait for the cube thumbnail and play
button, then launch the embedded player (a second play click may be needed).
Do not press Enter while the player is still blank/loading. `--skip-setup` does
not perform those launch clicks; it is mainly useful for local fixtures or pages
that already start themselves.

In the verified 1280×900, unscrolled Chromium run, the player rectangle was
`--crop 240 229 800 480`. Confirm it against your own screenshot before reusing it.
The game loader has a `CONTINUE` button, followed by the main menu's `PLAY` button.
Ruffle may display a hardware-acceleration notice in headless Chromium; dismiss
that notice during launch setup. No browser security settings need to be changed.

## 2. Verify clicking and dragging without a model

```bash
# Replace X Y W H with the rectangle measured in step 1.
python -m lakebench run --mode manual --crop X Y W H --steps 10
```

Repeat launch-only setup, then enter one JSON action at each prompt. Coordinates
are **relative to the cropped screenshot**, not the surrounding page:

```json
{"kind":"click","x":250,"y":180}
{"kind":"drag","x":100,"y":100,"end_x":200,"end_y":150,"milliseconds":100}
{"kind":"key","key":"ArrowLeft"}
{"kind":"wait","milliseconds":1000}
```

Enter `q` to stop. Test only game controls. Each new run creates a completely fresh
browser context (cookies, local storage, IndexedDB, etc. are not carried over).
Reloading within a run is **not** a reset. Confirm the game offers a fresh start on
each real run; a site's server-side persistence is outside this guarantee.

## 3. Run a model

Set `OPENROUTER_API_KEY` locally in your terminal or in a project `.env` file; do not
commit it or paste it into chat. Only `OPENROUTER_API_KEY` is loaded from `.env`;
existing environment values take precedence. Use `--env-file PATH` for another
location. The file is parsed as data and is never executed as shell code. Then:

```bash
python -m lakebench run --mode model --model YOUR_API_MODEL_ID \
  --crop X Y W H --condition notes --steps 100 --minutes 30 \
  --token-budget 100000 --max-output-tokens 4096
```

Use the exact model ID available in your API account. No model availability is
assumed. Optional `--effort` passes a model-supported reasoning effort unchanged.
The endpoint is explicitly `https://openrouter.ai/api/v1`; `OPENAI_BASE_URL` and
`OPENAI_API_KEY` are ignored. Use an OpenRouter model ID, typically `provider/model`,
with support for images, structured outputs, and the Responses API. Model IDs are
passed unchanged; an old direct-OpenAI model ID may not be available on OpenRouter.
Costs use OpenRouter’s returned `usage.cost`; missing cost is recorded as unknown.
With `--estimated-cost-budget`, missing cost stops the run before another request.
Screenshots and text context are sent to that API endpoint only in model mode.

The agent has click, drag, a small allowlist of game keys, wait, done, and blocked
actions. It cannot search, execute scripts, access storage, or inspect the DOM.
Model mode requires an explicit crop to keep observations and clicks inside the game.
Use `blocked` for browser verification or loading failures; do not automate those.
No audio is provided to the model; report this limitation in results.

`history` retains only the last 12 action records and the current screenshot.
`notes` adds up to 4,000 characters of model-maintained clue/inventory notes. Both
conditions use the same action schema. `--history` changes the history window.
No human puzzle hints should be given during measured runs.

`--efficient` is a separate, opt-in experimental condition. It adds this instruction:

> Complete the game using as few actions as possible. Prioritize actions that make
> progress or resolve uncertainty. Avoid repeating unsuccessful interactions unless
> you have a new reason to expect a different result.

It also sends `actions_used` and `actions_remaining` with each screenshot. Used
actions include successful actions from resumed runs; remaining actions include
the current decision and reflect the additional `--steps` budget. Launch and
recovery actions are excluded. Resume with the same `--efficient` setting.
Without this flag, the original prompt and state fields remain unchanged. Compare
efficiency trials separately from unchanged-prompt repeatability trials.

`--invalid-action-policy feedback` is a separate opt-in tool-error protocol.
The default `stop` retains the original behavior. Feedback mode logs returned
usage before validating actions, rejects malformed/out-of-bounds actions without
executing or rescaling them, and supplies only generic interface feedback. Each
returned decision consumes one `--steps` turn, including rejected decisions.
Reports distinguish `decisions_received`, `invalid_actions`, and `actions_executed`.
No-error requests retain the original system prompt and state format. An error
adds `last_action_error` and the rejected action to the next context.

Refusals, incomplete responses, missing output, network failures, and uncertain
execution errors stop rather than being coerced into valid actions. Resume with
the same policy. Feedback checkpoints and efficiency counters use decision turns;
replay reproduces invalid turns as waits/no-ops, not guessed inputs. This protocol
is not silently interchangeable with strict historical runs. See `PROTOCOL_V2.md`.

`--explicit-action-schema` additionally puts the JSON schema and a format-only
wait example in the model prompt. This is an opt-in interface condition, not a
puzzle hint or coordinate converter. See `PROTOCOL_V3.md` for the predeclared
explicit-contract pilot and its separate output-token allowance.
`--token-limit-feedback` additionally permits a counted no-op plus generic format
feedback only for a provider-reported `max_output_tokens` truncation. Refusals,
content filters, and unknown incomplete reasons still stop. It requires feedback
mode; all these flags are saved and must match when resuming a trajectory.

For launch setup through terminal actions, use `--setup-console` (also works with
`--headless`). Enter the same JSON actions as manual mode using full-viewport
coordinates. Inspect the saved `setup-NNNN.png` screenshots, launch the game only,
then enter `ready` at its title/new-game screen. Setup actions are logged separately
and are not included in the model's context or its decision budget.

Budgets are checked **between calls**: one API request can overshoot the total-token
or wall-clock budget. Output tokens per response are capped. API retries are disabled
and each request has a 120-second timeout. This is not a hard dollar spending limit;
use account-side spend controls if needed. Token counts include API-reported usage;
prices are deliberately not hardcoded. A failure before usage is returned may still
incur unreported provider charges. Ctrl-C preserves logs and closes the browser.

## Review and score

For quantitative scoring, use the versioned evaluator-only rubrics in `rubrics/`
and `python -m lakebench.metrics`. See `METRICS.md` for progress intervals, review
coverage, action-efficiency curves, evidence requirements, and limitations. The
pilot rubrics are predeclared, but do not establish that every browser ending is
compatible. Do not give rubric files to the player model. The interactive `score`
command below is the earlier qualitative reviewer and does not compute these metrics.

Each unique `runs/<timestamp>-<id>/` contains:

- `config.json`, `environment.json`: configuration, browser version, crop, setup mode.
- `initial.png`, per-action before/after images, `final.png`.
- `*-request.json`: exact text context submitted, with a reference to its image.
- `responses.jsonl`: parsed model actions, response status/ID, and usage.
- `steps.jsonl`, `summary.json`: executed actions, timings, token totals, stop reason.
- `replay.html`: local visual trajectory. Open it in a browser.

Copy `rubric.example.json` and fill in observable game milestones **before** measured
runs. No puzzle solutions are bundled. Then independently inspect the replay:

```bash
python -m lakebench score runs/RUN_ID --rubric my-rubric.json
```

This writes a separate `evaluation.json` with human milestone judgments and evidence.
Model completion claims never automatically count as success. Unknown judgments are
retained as unknown. For comparison, run three fresh sessions per model/condition
using the same crop, budgets, starting screen, and rubric. Record exact model IDs
and all launch failures, including Newgrounds browser checks.

## Tests

To continue a recorded run, use the same URL, viewport, crop, model and condition,
and add `--resume-run runs/RUN_ID --skip-setup`. `--steps` counts **additional**
actions. This reconstructs the game by replaying the recorded launch and gameplay
actions without API calls, then asks the operator to compare `restored.png` with
the source's `final.png` before starting paid calls. The last notes and recent
action history are carried over. Timing-sensitive games may not replay identically;
do not confirm a mismatched state. Run endings also save browser storage (including
IndexedDB), but that is not a complete snapshot of an active game runtime.

For an Astra max-reasoning comparison, use `--effort max --max-output-tokens 32768
--api-timeout 600`. Keep the same starting state, prompt, history, and notes for a
meaningful comparison. `--estimated-cost-budget 20` stops when reported usage reaches
an estimated US$20 at the documented standard Astra rates; it is checked between
requests, so the last request can exceed the threshold. This is not an account
billing limit. `progress.json` records usage as the trial proceeds.

Export an annotated screenshot replay to MP4 (requires Pillow and ffmpeg):

```bash
python3 -m lakebench.export_video runs/RUN_ID --seconds-per-action 2
```

```bash
python -m unittest discover -s tests -v
```

Tests exercise screenshot changes, crop-to-page coordinate conversion, click/drag/key
delivery, fresh-context reset, invalid actions, note isolation, API request assembly,
trajectory recording, and independent scoring on a local synthetic canvas room.
They do not establish that a model can solve The Lake or that Newgrounds always
loads in automated Chromium.

## References

- [FlashAdventure](https://github.com/ahnjaewoo/FlashAdventure): clue-memory and milestone-evaluation reference.
- [GameWorld](https://github.com/gameworld-project/GameWorld): browser-game benchmarking reference.
- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
- [OpenAI image inputs](https://developers.openai.com/api/docs/guides/images-vision)
- [Playwright browser contexts](https://playwright.dev/python/docs/api/class-browsercontext)

This is an independent minimal implementation; it does not include game files or
claim to reproduce either research benchmark.
