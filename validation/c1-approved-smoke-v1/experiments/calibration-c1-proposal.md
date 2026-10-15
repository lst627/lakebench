# Cheap-model calibration C1 — approval requested, no spending authorized

This is a protocol-development batch, not the final benchmark comparison.
The eight-game roster remains approved; this first slice covers The Lake, Arles,
and Case 23. The remaining games follow after their basic controls are checked.

| Model | Pinned route | Effort | Games | Decisions per trial | Per-trial cap |
| --- | --- | --- | --- | ---: | ---: |
| `deepseek/deepseek-v4.1-flash` | `deepinfra/fp8` | low | all three | 1,000 | $2 |
| `qwen/qwen3.8-27b` | `deepinfra/bf16` | low | all three | 1,000 | $3 |

**Proposed development cap: $20 total:** $15 for six trials, $1 for a preceding
25-decision DeepSeek/The Lake smoke, and $4 for bounded recovery. These are limits,
not spending forecasts or promises that every trial reaches 1,000 decisions.
No Opus or gpt-astra calls are included. Detailed settings are in the companion JSON.

The player receives the actual efficiency instruction to finish using as few
actions as possible, cumulative used/remaining counters, screenshots, twelve-step
history, persistent notes, and the explicit action schema. Output is capped at
16,384 tokens. There is deliberately no independent total-token stop; decisions,
play time, and development spending remain bounded and all token usage is logged.

Use a fresh playable state, not the title screen. Images are 800×480 at high
detail from a 1280×900 viewport; no audio is supplied. Game time currently keeps
running during model calls. Timing/observability issues are calibration findings
to resolve before the final controlled protocol, not reasons to silently drop an
approved game or blame model reasoning for a defective setup.

Case 23 has an evaluator-only draft in `rubrics/case-23.v1.json`, with a source
crosswalk and timed-chapter acceptance checks in `reports/case-23-rubric-review.md`.
It is not frozen or full-route validated. Calibration must investigate its timed
finale before a controlled comparison attributes failures to reasoning ability.

The smoke is reviewed before longer calls. Operational failures are resumed or
retried under the declared limits, with cumulative accounting; unsafe restoration
permits at most one distinctly labeled fresh retry within the $4 allowance.
Do not expose interrupted prefixes as model scores or hide their underlying costs.

After this batch, summarize useful protocol findings and valid model outcomes,
revise/version the protocol where needed, and obtain approval for the next paid
batch. The final comparison reruns all selected models under the frozen settings.
These exploratory runs are never substituted for final comparison samples.

## Offline request evidence

`tests/test_wire_preflight.py` now reads this batch's JSON settings and captures
actual SDK-serialized requests through an offline mock transport for both cheap
models at decisions 0, 1, and 999. It separately checks the smoke model at
decisions 0, 1, and 24 with a 25-decision counter budget. Assertions cover the
efficiency instruction, used/remaining counters, exact model and provider route,
reasoning effort, output cap, high-detail image bytes, strict action schema, and
disabled SDK retries/provider fallbacks. All four wire-preflight tests pass.
The C1 checks use compiled adapter arguments for all six cells and the smoke,
covering 21 serialized requests rather than testing proposal values alone.

This proves request-builder serialization, not an executable approved C1 runner,
real account/model access, full episode enforcement, or crash-safe Slurm recovery.
The paid client remains locked; this test grants no spending authorization.

`lakebench.calibration.calibration_args` compiles the six declared C1 cells and
the smoke cell into explicit episode arguments without legacy CLI defaults.
Nine calibration tests pass, including null total-token cutoff, first-scene setup,
smoke-specific ceiling/cap, unknown-cell rejection, missing/unknown setting
rejection, and duplicate-key rejection. It does not launch an episode or grant
approval. `CalibrationContract` now normalizes this proposal into the existing
trial-contract interface without reading or inheriting the older $220 draft.
It reuses source-hash checks, runtime-argument checks, existing accounting pool
checks, and the request guard. The six cells and smoke match adapter arguments;
the proposed $20 allocation is checked using existing development accounting,
not a new financial subsystem. Contract metadata explicitly labels calibration.
All 21 C1 wire cases also pass the request guard; altered model IDs and incorrect
remaining counters are rejected.

This remains an offline integration. Approval binding, smoke-review gating, and
crash-safe Slurm recovery are not yet validated. No production unlock or launch
command was added. Do not call `run`
with unbound adapter arguments as a substitute for those gates.

`tests/test_calibration_episode.py` now contains a C1-specific browser-fixture
smoke test using the actual contract, episode loop and SDK mock transport. It
injects a transport failure, an invalid click, a wait, and a terminal claim;
assertions cover repeated payload identity, three consumed decisions, cumulative
tokens/costs, and preservation of unknown transport charges. The fixture URL is
changed only in a temporary offline proposal, never in the paid batch proposal.
Live API transport is explicitly forbidden. After approval review recovered,
the bounded browser test passed in 3.355 seconds. The full offline suite then
passed: **154 tests in 50.179 seconds**, including this C1 episode. Evidence:
`runs/protocol-v4-preflight/tests-c1-contract-suite.log`. This supersedes earlier
local-suite counts, not the remote 106-test source snapshot or missing real-game
and Slurm recovery validation.

Subsequent collector-readiness regression coverage also passes in the full
suite: **156 tests in 50.438 seconds**; evidence is
`runs/protocol-v4-preflight/tests-collector-suite.log`. The collector now waits
for the referenced screenshot as well as its log acknowledgement, including
the zero-action initial frame. An observation timeout still never means the
underlying job stopped. This collector fix is local and not yet deployed to Cluster.

Returned SDK responses in accounted episodes are now journaled and synced before
settlement and game input. A fault-injection test interrupts the actual path
after settlement but before normalized response logging: the raw response
survives, the charge remains recorded, and recovery is blocked rather than
silently resetting the decision count. Journal-write failure stops without a
duplicate request or game action. This improves evidence preservation; it does
not enable paid execution or complete cross-process reconstruction.
