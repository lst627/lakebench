# LakeBench usage guide

The [README](../README.md) is the public overview and quickstart. This guide
documents the current registered CLI. It does not define a frozen evaluation
protocol or authorize paid calls. See [RUBRICS.md](../RUBRICS.md) for scoring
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

Playwright may require additional operating-system browser libraries on Linux.
Game files are not bundled. The registered rollout command launches the
configured game and applies its registered launch sequence. The first-scene
visual gate currently covers Arles and The Mill; inspect the setup screenshot
for other games before proceeding.

## Roll out and evaluate

Put `OPENROUTER_API_KEY` in the process environment or a local `.env` file. The
key is used for paid model calls. Do not commit credentials or raw requests.

```bash
python -m lakebench.cli rollout --model astra --game arles --steps 1000
python -m lakebench.outcome_judge --game arles --run runs/<run-id> --output outcome.json
python -m lakebench.cli grade runs/<run-id> --judge
python -m lakebench.cli diagnose runs/<run-id>
```

Use model and game keys listed by `lakebench.cli list`. Registries specify the
provider route, viewport, crop and launch sequence. Preserve the run's recorded
model/provider, prompt condition, reasoning setting, history, output-token
allowance, action policy and other configuration when comparing episodes.
Outcome judging is deterministic and scans recorded frames; `grade --judge`
invokes the paid process judge; diagnosis summarizes saved process ratings.
The registered whole-game ending detector currently applies to The Lake only.
These produce separate outcome and process results, not a combined score.

Cost controls used during development are local configuration and are not part
of the benchmark protocol. Check current provider prices before paid runs.

## Private evidence and recovery

Run directories may contain screenshots, action logs, configuration, browser
storage and request/response records. Treat them as private evidence. Publish
only reviewed aggregate results and approved provenance—not game media, browser
storage, credentials or raw model requests/responses/reasoning.

Saved browser storage is not a complete snapshot of the active game runtime.
Recovery must verify the restored scene and preserve cumulative counts and
settings. Read the [reference and recovery discipline](../.agents/skills/lakebench-reference-discipline/SKILL.md)
before restoring a run. Current docs do not establish unattended recovery for
every game.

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
