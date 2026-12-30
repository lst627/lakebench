# LakeBench usage guide

The [README](../README.md) is the public overview and quickstart. This guide
documents the current registered CLI. See the [protocol](../PROTOCOL.md) for
the benchmark procedure and [RUBRICS.md](../RUBRICS.md) for scoring
definitions and the [reports index](../reports/README.md) for results.

## Install

Python 3.11+ is required. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install rapidocr_onnxruntime
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" python -m playwright install chromium
python -m lakebench.cli --help
python -m lakebench.cli list
```

Pillow 10.4.0, used by the 2026 checkpoint pilot, is included in
`requirements.txt`; no separate pilot requirements file is needed.

Playwright may require additional operating-system browser libraries on Linux.
Game files are not bundled. The registered rollout command launches the
configured game and applies its registered launch sequence. The first-scene
visual gate currently covers Arles, The Mill, and Seasons; inspect the setup
screenshot for other games before proceeding.

## Roll out and evaluate

Put `OPENROUTER_API_KEY` in the process environment or a local `.env` file. The
key is used for paid model calls. Do not commit credentials or raw requests.

```bash
python -m lakebench.cli rollout --model astra --game arles --steps 1000
python -m lakebench.outcome_judge --game arles --run runs/<run-id> --output outcome.json
python -m lakebench.cli grade runs/<run-id> --judge
```

Use model and game keys listed by `lakebench.cli list`. Registries specify the
provider route, viewport, crop and launch sequence. Preserve the run's recorded
model/provider, prompt condition, reasoning setting, history, output-token
allowance, action policy and other configuration when comparing episodes.
Outcome judging is deterministic and scans recorded frames; `grade --judge`
invokes the paid process judge and saves its process ratings.
The separate legacy whole-game ending detector currently has a The Lake spec,
but requires its template file in the run environment. Use
`lakebench.outcome_judge` for current per-milestone outcome scores on all five
games.
These produce separate outcome and process results, not a combined score.

For a terminal continuation, create a verified scoring view before outcome
judging: `python -m lakebench.episode_view --run <last-segment> --output
<new-view>`. Run both `lakebench.outcome_judge` and `grade --judge` on that
view so both judges see all decisions with cumulative step numbers. The view
copies hash-verified frames and records each unchanged source segment's hashes.

Cost controls used during development are local configuration and are not part
of the benchmark protocol. Check current provider prices before paid runs.

## Harness selection and recorded comparisons

`stateless` is the default. Select `--harness paradigm3` for the upstream
Sinking Star retained-conversation loop adapted to browser actions. Select
`--harness retain_all_history` for the earlier LakeBench retained loop. Both
retained harnesses set `--memory retained` in the high-level CLI. The latter
requires the explicit action schema; the new `paradigm3` uses a single `act`
function tool. The OpenRouter adapter pins the provider route and requests
automatic compaction through `context_management`. It also sends Sinking Star's
explicit `compaction_trigger` when the upstream token threshold is reached;
that request uses OpenAI's required 20,000-token output limit, while ordinary
gameplay requests keep their configured limit. Neither the upstream native
keyboard-game prompt nor its tools are used for browser coordinates.

The high-level CLI's retained token budget is a ceiling, not a prediction of
usage after compaction. `paradigm3` writes `sinking-star-conversation.json`;
`retain_all_history` writes `retained-conversation.json`. The accounted request
ledger currently rejects `paradigm3` tool calls, so an accounted continuation
or ledger-enforced spend cap is not available for that harness.

The published harness comparison contains only historical runs from
`stateless` (formerly `baseline`) and `retain_all_history` (formerly
`paradigm3`). The five-game `paradigm3` comparison is in progress; its complete
verified results will be added to the published table. The retired
`retrained_chunked` arm is not selectable; its historical results remain in
[dated reports](../reports/astra-arles-three-harnesses-2026-12-14.md).

For a reported comparison, preserve each episode's model ID, provider route,
reasoning effort, prompt condition, decision ceiling, and judge specification.
The first-scene visual gate currently covers Arles, The Mill, and Seasons. For
other games, inspect the saved setup frame before accepting a paid start. A
local cost cap can be passed with `--estimated-cost-budget`; reconcile provider
charges from receipts.

## Private evidence and recovery

Run directories may contain screenshots, action logs, configuration, browser
storage and request/response records. Treat them as private evidence. Publish
only reviewed aggregate results and approved provenance—not game media, browser
storage, credentials or raw model requests/responses/reasoning.

Saved browser storage is not a complete snapshot of the active game runtime.
For supported harnesses, the accounted resume path in
`lakebench.accounted_resume.plan_resume` audits an
interrupted source, its ledger settlements, fixed model and harness settings,
and remaining decision, token, and time allowances before the runner opens a
browser. The runner then checks the replayed opening, every tenth decision,
and final scene against saved frames. It makes no further model request until
the final frame and inventory pass and an operator confirms a hash-bound
comparison. The new segment records its ancestry and cumulative counters;
the source run and unresolved transport holds remain intact. The orchestrator
must provide the original request ledger and prevent duplicate continuations.

For non-accounted resumes, `--replay-delay-cap-ms N` can shorten the saved
model-response waits during action replay. The source timings stay unchanged;
`restoration.json` records the omitted seconds. Compare the replay checkpoints
and final scene before authorizing any new model call because timing can change
game state.
An unexecuted paid retry can be listed as an orphan receipt only when its
saved frame, request hash, response, price and ledger settlement all agree;
it remains project spend outside the player episode's decisions and cost.
One exact retry is allowed for the observed OpenRouter flagged-prompt responses;
each transport attempt retains its own ledger row. A returned, zero-cost
`invalid_prompt` stop can be recovered only when its last recorded decision
executed no input.

The local Astra 6.3 recovery launcher and its use on Theatre and Seasons are
documented in the private experiment's `RESUME.md`. Browser storage alone
reopened Theatre at the title screen, so that launcher uses verified action
replay with the original timing. Read the [reference and recovery discipline](../.agents/skills/lakebench-reference-discipline/SKILL.md)
before restoring another run. Recovery is gated on visual equivalence; it is
not an unattended guarantee for every game. Animated frames can fail a strict
checkpoint; keep the rejected replay and inspect the saved comparison before
changing the restoration procedure.

## Tests

```bash
python -m unittest discover -s tests -v
```

The `validation/` tree contains historical snapshots sanitized for publication;
host names, account names, and local paths have been generalized, and the source
manifest hashes identify the sanitized files. Do not use it as
the current implementation or combine its tests with the active test suite.
Passing fixture/schema tests is not proof of live provider compatibility,
game-ending detection, or benchmark validity.
