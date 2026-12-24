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

The private run `runs/20261007T072720Z-8e165b44/` contains the replay,
summary, and final screenshot. These files are not in this source checkout.

The observed player crop was x=240, y=229, width=800, height=480. This smoke test
used full-page screenshots for launch diagnosis; model runs require a game crop.
These are human-selected control checks, not an autonomous model evaluation.
Dragging/keys and reset isolation were verified on the local fixture, not through
game-specific puzzles or a completed real-game save/reset cycle.

## Current validation

The checklist above applied only to the October 7 smoke test. Model rollouts,
per-game outcome specifications, and process judging were added afterward. For
current implementation checks, use the [test instructions](docs/USAGE.md#tests),
the [milestone inventory](MILESTONES.md), and the [result provenance](reports/astra-harness-results-provenance.md).
