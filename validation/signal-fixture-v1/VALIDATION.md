# Validation

## Current code checks — 2026-10-11

`.venv/bin/python -m unittest discover -s tests -v`: **62 tests passed**
in 12.072 seconds after adding relocated-ancestry and cumulative-result coverage. Browser-fixture tests required execution outside the
restricted process sandbox; the first sandboxed attempt stalled at browser
startup and was stopped before the bounded rerun. These tests use mocked model
responses, not paid player calls. They validate harness/scoring behavior, not
full-game solveability.

Pinned DeepSeek Lake and Arles evidence audits also passed, checking 2,000 and
998 recorded image hashes plus 1,000 and 499 request records, respectively.
See `reports/pinned-deepseek-review.md` for separate semantic review and results.
The Qwen and auto-routed DeepSeek Lake interrupted prefixes also passed audits
with 1,876 and 958 image hashes, respectively; stale checkpoints remain warnings.
See `reports/preempted-review.md` for their recorded-prefix scope.

## Historical validation — 2026-10-07

These are historical initial smoke-test notes. Later work added OpenRouter model
runs, Cluster execution, quantitative scoring, and versioned feedback/JSON-contract
protocols. The original artifact links below refer to private local runs and are
not bundled in the source-only publication archive. Run the current test suite
for current code validation; consult the protocol/experiment files for later trials.

## Automated checks

`.venv/bin/python -m unittest discover -s tests -v`: **8 tests passed**.
Python compilation and CLI help also passed. Chromium required execution outside
the task's restricted process sandbox; project-local dependencies and browser
binaries are installed.

The local canvas fixture verifies coordinate translation, click/drag/key events,
pixel changes, fresh-context reset, invalid-action rejection, note isolation,
OpenAI adapter arguments and usage recording (mocked), trajectory logs, and
unverified completion handling. Scoring rejects a success judgment without evidence.

## Actual Newgrounds smoke test

Used the same harness in manual mode, headless Chromium, fresh context, 1280×900.
No model API calls were made.

Verified the following from saved screenshots:

1. Newgrounds' game thumbnail and play control loaded.
2. A mouse action launched Ruffle and the game's loader.
3. Dismissed the non-security hardware-acceleration notice.
4. Clicked CONTINUE, then PLAY, and reached the cabin.
5. Clicked the right navigation arrow; the view changed from the cabinet wall to
   the window wall.
6. Stopped without attempting to solve the game.

Artifacts: [actual-game replay](runs/20261007T072720Z-8e165b44/replay.html),
[summary](runs/20261007T072720Z-8e165b44/summary.json),
[final screenshot](runs/20261007T072720Z-8e165b44/final.png).

The observed player crop was x=240, y=229, width=800, height=480. This smoke test
used full-page screenshots for launch diagnosis; model runs require a game crop.
These are human-selected control checks, not an autonomous model evaluation.
Dragging/keys and reset isolation were verified on the local fixture, not through
game-specific puzzles or a completed real-game save/reset cycle.

## Remaining before a measured model run

- Configure an API key and an available model ID; the actual API integration has
  not been called.
- Confirm the crop and consistent starting screen in each fresh session.
- Define a game-specific rubric before measured trials.
- Run and independently score repeated trials. No claim of game-solving ability
  or model performance is made by these dry-run results.
