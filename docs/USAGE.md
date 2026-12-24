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

The separate [`requirements-diagnostic32.txt`](../requirements-diagnostic32.txt)
is retained for the frozen 2026 checkpoint pilot. Its only pin, Pillow 10.4.0,
is already in `requirements.txt`; it is not needed for a current installation.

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
The registered whole-game ending detector currently applies to The Lake only.
These produce separate outcome and process results, not a combined score.

Cost controls used during development are local configuration and are not part
of the benchmark protocol. Check current provider prices before paid runs.

## Harness selection and recorded comparisons

The default `baseline` harness rebuilds each request from the current screenshot,
recent actions, and persistent text note. To use the built-in retained-conversation
arm, add `--harness paradigm3 --memory retained` to `rollout`. To use the
experimental chunked arm, register it in the **same Python process** as the CLI:

```bash
python -c 'from experiments.retrained_chunked import install; from lakebench.cli import main; install(); main(["rollout", "--model", "astra", "--game", "arles", "--steps", "500", "--harness", "retrained_chunked", "--memory", "retained"])'
```

The [harness specification](../experiments/README_RETRAINED_CHUNKED.md) describes
the 36-to-18 turn cut and 7-to-2 historical-image trim. The comparison episodes
used frozen runner versions and recorded launch checks; the commands above are
examples, not byte-for-byte reproduction of their configurations. For a reported
comparison, preserve each episode's model ID, provider route, reasoning effort,
prompt condition, decision ceiling, harness registration, and judge specification.

The registered first-scene visual gate currently covers Arles, The Mill, and Seasons. For
other games, inspect the saved setup frame before accepting a paid start; setup
clicks are not player decisions. A local cost cap can be passed with
`--estimated-cost-budget`, but provider charges must be reconciled from receipts.

## Private evidence and recovery

Run directories may contain screenshots, action logs, configuration, browser
storage and request/response records. Treat them as private evidence. Publish
only reviewed aggregate results and approved provenance—not game media, browser
storage, credentials or raw model requests/responses/reasoning.

Saved browser storage is not a complete snapshot of the active game runtime.
The accounted resume path in `lakebench.accounted_resume.plan_resume` audits an
interrupted source, its ledger settlements, fixed model and harness settings,
and remaining decision, token, and time allowances before the runner opens a
browser. The runner then checks the replayed opening, every tenth decision,
and final scene against saved frames. It makes no further model request until
the final frame and inventory pass and an operator confirms a hash-bound
comparison. The new segment records its ancestry and cumulative counters;
the source run and unresolved transport holds remain intact. The orchestrator
must provide the original request ledger and prevent duplicate continuations.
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
