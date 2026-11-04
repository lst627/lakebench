# LakeBench usage guide

The [README](../README.md) is the public overview. This guide documents the
current local harness, not a frozen evaluation protocol or permission to spend.
Use [RUBRICS.md](../RUBRICS.md) for scoring definitions and
[HANDOFF.md](../HANDOFF.md) for current readiness.

## Install and inspect

Python 3.11+ is required. Run these commands from the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" python -m playwright install chromium
python -m lakebench --help
python -m lakebench run --help
```

Playwright may require additional operating-system browser libraries on Linux.
Install the documented platform prerequisites if prompted; do not disable
browser security or bypass site verification. Game files are not bundled.

## Probe the game without a model

```bash
python -m lakebench run --mode probe
```

The default URL is The Lake on Newgrounds. Use `--url URL` for another approved
game/build. Launch the game manually, handle browser verification yourself, and
wait for the actual player to load before acknowledging the setup prompt.
Probe mode saves the initial screenshot; it does not prove a game is playable
or automatically perform launch clicks.

Measure the **game-only** rectangle in that screenshot. The default viewport
is 1280×900, but the crop must be verified for the current layout. Do not reuse
coordinates from a differently scrolled/resized page. `--skip-setup` does not
magically launch the game. A controlled episode needs a declared, visually
verified starting scene; that protocol is still being validated.

## Verify controls manually

Replace `X Y WIDTH HEIGHT` with the measured crop:

```bash
python -m lakebench run --mode manual --crop X Y WIDTH HEIGHT --steps 10
```

At each prompt, enter one action. Coordinates are relative to the cropped
screenshot, not the surrounding webpage:

```json
{"kind":"click","x":250,"y":180}
{"kind":"drag","x":100,"y":100,"end_x":200,"end_y":150,"milliseconds":100}
{"kind":"key","key":"ArrowLeft"}
{"kind":"wait","milliseconds":1000}
```

Enter `q` to stop. The ten-input example is a control smoke test, **not a
benchmark action budget**. The player action schema also has terminal `done`
and `blocked` declarations; claiming completion does not verify an ending.
No audio is delivered to the evaluated model.

New runs create fresh browser contexts. Reloading an existing run is not a
reset, and fresh browser storage does not guarantee that a remote service has
forgotten server-side state.

## Paid execution

Paid player and judge calls use the `OPENROUTER_API_KEY` in your environment or
`--env-file`. Supplying the key is your authorization to spend on your own runs;
there is no separate unlock step. Use `--estimated-cost-budget` to cap a rollout;
`grade --judge` uses its own per-run cap. Nothing here is a provider-side billing
guarantee, so check current prices before a large batch.

Only the key is parsed from an optional `.env` file, as data rather than
executable shell code. Never commit credentials or paste them into reports.

When comparing or restoring runs, retain the recorded model/provider, reasoning
setting, prompt condition, `--efficient`, history, output-token allowance,
invalid-action policy, explicit-schema/truncation-feedback settings, viewport,
crop and settling time. Their availability in the CLI is not evidence that
different settings are interchangeable. Consult `run --help` and the recorded
`config.json`, not old README model examples or remembered prices.

## Artifacts and recovery

Saved judge evidence can be inspected without any model calls:

```bash
python3 -m lakebench.judge_inspection --bundle BUNDLE --reviews REVIEWER_DIRECTORY --output NEW_AUDIT.json
```

This checks saved verdicts, image hashes, coverage and unassigned puzzle groups.
It does not assign semantic labels, change scores or launch gameplay. See the
[Lake inspection](../reports/lake-evidence-inspection-2026-10-20.md) for scope and
limitations. Use the existing approved Cluster rollout scripts for collection;
inspection is not authorization to dispatch another episode.

For approved, evidence-linked process corrections, use a separate annotation file
and derived output; never edit accepted source judgments in place:

```bash
python3 -m lakebench.judge_corrections --bundle BUNDLE --reviews REVIEWER_DIRECTORY --corrections CORRECTIONS.json --output NEW_REPORT.json
```

This is also API-free. Each annotation is bound to the original event and cited
frames. The command checks provenance, applies explicit group/rating changes or
withdrawals, and runs the existing equal-puzzle aggregation. Unknown groups and
empty scored dimensions remain null; a withdrawal is not a zero score. It does
not invent semantic annotations or validate their meaning automatically. See the
[first correction report](../reports/lake-c2-corrections-2026-10-20.md) for the
approved Lake application, provisional scope and reproducible inputs.

Schema-v2 annotations can separate a composite source event into explicit task
segments. Supply the immutable parent set as well:

```bash
python3 -m lakebench.judge_corrections --bundle BUNDLE --reviews REVIEWER_DIRECTORY --corrections V2.json --parent-corrections V1.json --output NEW_V2_REPORT.json
```

The implementation enforces an unchanged inherited prefix, source/evidence hashes,
disjoint complete parent-span coverage and explicit scored/unobservable/no-opportunity
segments. New semantic annotations are still reviewed input, not generated truth.
See the [latest Lake v2 result](../reports/lake-c2-corrections-v2-2026-10-20.md).
This is a correction-format extension, not a different rubric or new rollout.

Run directories may contain configuration/environment metadata, screenshots,
action logs, summaries, request/response records, and browser-storage checkpoints.
Treat these as **private evidence**. Publish only reviewed aggregate results and
approved provenance—not game media, browser storage, credentials, or raw model
requests/responses/reasoning.

Useful distinctions:

- Returned decisions and executed inputs are different counters. Rejected
  actions and terminal declarations can consume a decision without a game input.
- A wall-clock/token check between calls is not a provider-side hard billing
  limit. Missing usage is unknown liability, not a free request.
- Saved browser storage is not a complete snapshot of the active game runtime.
  Timed interactions and replay can diverge.
- Recovery must verify the actual restored scene and preserve cumulative
  counts, settings and accounting. Do not replay or start another paid run
  merely because an observer disconnected.
- A resumed invocation's `--steps` allowance is additional; it does not reset
  the original episode budget. Preserve the full ancestry and distinguish
  restoration inputs from new measured inputs.

Read the [reference/recovery discipline](../.agents/skills/lakebench-reference-discipline/SKILL.md)
before restoration. The current documentation does not establish that every
game is safely recoverable unattended.

## Score existing evidence offline

Use only the current game criteria and matching annotation identity. Replace
the paths and `DECLARED_BUDGET` with values from the recorded episode:

```bash
python -m lakebench.metrics /path/to/run \
  --rubric rubrics/core-five-v1-draft/arles.json \
  --annotations /path/to/current-annotations.json \
  --budget DECLARED_BUDGET \
  --output /path/to/new-metrics.json
```

For relocated recovery ancestry, supply the explicit `--artifact-root` rather
than rewriting source configs. The scorer validates evidence bindings and
computes numbers; it does not recognize milestones from pixels on its own.
For a resumed trajectory, `--budget` is the original declared cumulative
episode budget, not the final segment's remaining `--steps` allowance.

### Rule-based outcome detection

`lakebench.outcome_detectors` produces the labels the scorer consumes, from
frames, by rule. It reads a trajectory, re-verifies each frame against its
recorded SHA-256, and emits `compute_metrics`-ready annotations:

```bash
python -m lakebench.outcome_detectors /path/to/run \
  --detector rubrics/core-five-v1-draft/outcome-detector-the-lake.json \
  --output /path/to/new-detector-annotations.json
```

A detector spec names pixel regions, pins its templates, and sets a threshold.
Templates derived from game frames are excluded from the published release, so a
spec references its template file by relative path and SHA-256 rather than
embedding pixels; resolve that path from the repository root or pass
`--base-dir`. Validate a detector against its declared positive, negative and
look-alike frames with `--validate .`, which fails if any negative crosses the
threshold. A match is `achieved`/`verified`; a miss is `unknown` unless the
detector declares validated negative coverage, in which case it is
`not_achieved`. Only *The Lake*'s ending detector is implemented today; milestone
detectors for the remaining games are not, so most outcome labels still depend on
reviewer annotation. See
[the ending-detector report](../reports/outcome-detector-the-lake-ending-2026-10-27.md).

To prepare every decision for process review, use `--full`:

```bash
python -m lakebench.judge prepare \
  --manifest experiments/current-rubric-comparison-v1.json \
  --workspace /path/to/private-evidence-workspace \
  --output /path/to/new-private-judge-bundle \
  --full
```

That manifest names private trajectories, which are not distributed in this
repository. Preparation checks/packs evidence; it **does not perform semantic
judging or make API calls**. Additional earlier clue/state evidence may be needed
for long-range judgments. Existing output bundles are not overwritten.

Import evidence-bound reviews and aggregate them using `lakebench.judge
import-review` and `lakebench.judge report`; their `--help` documents required
arguments. Keep unobservable opportunities, incomplete coverage and missing
model/game cells explicit. Only independently validated full-coverage results
can support final comparisons.

## Tests

```bash
python -m unittest discover -s tests -v
```

Browser-integration tests require the browser/runtime prerequisites. A focused
offline scoring check can be run without starting games or calling a model:

```bash
python -m unittest discover -s tests -t tests -p 'test_metrics.py' -v
python -m unittest discover -s tests -t tests -p 'test_outcome_detectors.py' -v
python -m unittest discover -s tests -t tests -p 'test_core_rubric_drafts.py' -v
```

Running discovery without `-t tests` also picks up the frozen validation copies
under `validation/`, which need the browser runtime and will error offline.

Passing fixture/schema tests is not proof of live provider compatibility,
game-ending detection, or benchmark validity.
