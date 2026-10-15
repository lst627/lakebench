# Validation — 2026-10-07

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
