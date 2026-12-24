# Matched-checkpoint diagnostic pilot

This is the owner's approved **32-episode pilot on Cluster**, not another set of
full-game trajectories and not a continuation of any sealed episode. The purpose
is to test whether particular assistance changes performance at reproducible
local tasks after the earlier full-game comparison produced a floor effect.

## Design

| Factor | Setting |
| --- | --- |
| Checkpoints | The Lake: catch and collect a shrimp; Computer Office Escape: open the four-pattern box |
| Models | `deepseek/deepseek-v4.1-flash`, pinned `deepinfra/fp8`; `qwen/qwen3.8-27b`, pinned `deepinfra/bf16` |
| Reasoning | Low for both; no provider fallback |
| Conditions | Baseline, already-observed-information reminder, bounded coordinate snapping, next-subgoal assistance |
| Repetitions | Two per checkpoint/model/condition: 2 × 2 × 4 × 2 = 32 |
| Local limit | 100 returned decisions, including invalid and terminal responses; executed inputs also recorded |
| Observation | 800 × 480 crop, 1280 × 900 viewport; screenshots only, no audio or hidden state |
| Player | Existing C2 action schema, efficiency instruction, 12 recent actions, persistent notes, 16,384 output tokens, 750 ms settling |
| Context | Identical chronological reference-prefix screenshots on the first request within each checkpoint; subsequent requests use the player's own notes and recent actions |
| Execution | Fresh, verified checkpoint replay for each assignment; no generic save-restoration claim |
| Accounting | Separate ledger; $40 total implementation guard divided into 32 $1.25 pools, including held liabilities; not target spending or recycled old allowances |
| Paid judging | Not included in this dispatch |

The 100-decision choice is a common **local-task diagnostic limit**, not a new
full-game budget. The completed candidate suffixes require eight recorded inputs
for Office and 17 for Lake. Those routes are assisted demonstrations, not minimum
solution lengths. Reference setup inputs are recorded separately from model
decisions and executed model inputs.

## What each intervention changes

| Condition | Supplied assistance | Explicit limits |
| --- | --- | --- |
| Baseline | Local objective and common prefix observations only | No extra reminder, snapping or subgoal |
| Reminder | A textual recap of information present in the common setup observations | No unseen clue, derived answer or reference suffix |
| Execution | A click within 12 pixels of a predeclared UI landmark moves to its center | Does not choose a correct target, correct puzzle answers, repair arbitrary misses or act as an execution oracle; original and executed coordinates are retained |
| Subgoal | One fixed next-subgoal cue | No answer, item-use recipe, click sequence or reference suffix |

Landmark sets are fixed before observing model outcomes. They include inventory
and navigation centers for Lake, and all four panel cells plus close/back controls
for Office. This narrow intervention may have little effect; a null result does
not establish that interface execution is unimportant.

## Validation and readout

Before dispatch, both local tasks require two fresh server reference captures,
visual acceptance of the actual outcomes, matching builds and screenshot-based
checkpoint checks, and outcome-region separation from every preceding reference frame.
The reference images, browser state and model request/response journals remain
private. Public artifacts contain reviewed code, protocol and aggregate evidence.

The automatic success check is a **narrow screenshot-region detector** for the
opened Office box or collected shrimp. Raw image hashes retain integrity, but
strict pixel equality is inappropriate for Lake's rendering variation. The
detector uses 10 × 7 BOX-resized RGB regions and white-contrast-normalized mean
absolute differences, with frozen success thresholds of 0.15 for Office and 0.25
for Lake; checkpoint thresholds are 0.15 and 0.20 respectively. Templates remain
private. Both positive reproductions and all preceding reference negatives must
pass the declared separation checks before dispatch. Reference positives and negatives are not
a comprehensive semantic validation set. Preserve every triggered frame for
subsequent visual adjudication; model `done` is not accepted as success by itself.
These local-task checks do not implement or replace the full core-five outcome
rubrics or the six shared process dimensions in `RUBRICS.md`.

Report each model × checkpoint × condition cell separately:

- Local success count out of two assigned repetitions, with review status.
- Decisions and executed inputs to first detected/adjudicated local success.
- Genuine early terminals, actual intervention activations, and cost/latency.
- Operationally interrupted episodes separately, pending evidence-preserving recovery.

Do not equate these local successes with game completion, mix this pilot with
the 1,000-decision full-game cohort, compare native milestone percentages across
games, or claim a statistically established ability or difficulty ordering from
two repetitions. Intervention effects remain exploratory and may be confounded
by differences in assistance strength and prefix length between checkpoints.

## Automation and safety

The runner is `scripts/launch_diagnostic32.py`; its protocol/transport guards are
in `scripts/diagnostic32.py`, checkpoint setup in
`scripts/diagnostic32_environment.py`, binding in `scripts/bind_diagnostic32.py`,
and remote execution in `scripts/cluster_diagnostic32.sbatch`.

At the time, the pilot installed `requirements.txt` and the supplemental
`requirements-diagnostic32.txt`. The current main requirements file already pins
the same Pillow version, so the redundant supplemental file was removed from
the current tree. The binder still records its hash when run against an original
pilot snapshot that contains it. New installations need only `requirements.txt`.
The isolated runner checks are in
`tests/diagnostic32_checks.py`; the server preflight executes all 18 directly.
The ordinary test-discovery wrapper skips this optional group if Pillow is absent.
Six separate tests cover the zero-request setup retry wrapper.

The first four assignments cover both models, both checkpoints and all four
conditions. Their actual first requests/responses are audited before releasing
the remaining dispatch. This is an implementation check, not another owner
approval gate or an extra paid smoke cohort.

Once dispatched, browser control, model calls, bounded request retries, evidence
logging and accounting run entirely on Cluster. Local shutdown does not stop those
jobs. Genuine no-action/done/blocked terminals and exhausted decision budgets
remain terminal. A Slurm restart cannot silently create a new episode. Advanced
game-state restoration is not assumed; any infrastructure recovery must preserve
the original assignment, evidence, counters and liabilities.

The separately recorded setup wrapper permits at most three zero-request attempts
per reviewed setup strategy and preserves each failed prefix. **Any API attempt
disables fresh-start retry**, including a timed-out or unpriced request. Existing
request retries remain governed by the unchanged ledger policy. A Lake-only
readiness overlay waits for page loading before the unchanged setup controls;
this repairs incomplete author-page loading without changing player observations,
prompts, action semantics, local limits, detector thresholds or existing costs.
Its code hash and scope are recorded in the private campaign amendment. Successful
setup still must pass all original asset and checkpoint checks.
