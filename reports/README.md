# LakeBench reports

Use the [main README](../README.md) for the benchmark overview, setup, and
current comparison tables. The reports and artifacts
available in this checkout are:

- [Four-model outcome scores](outcome-judge/four-model-outcome-2026-11-09.md) for The Lake and Arles, and [new stateless baseline scores](baseline-stateless-three-game-results.json) for The Mill, Theatre, and Seasons.
- [Five-game four-model process scores](baseline-model-process.json), including judge coverage and scored-opportunity counts.
- [Counterfactual checkpoint diagnosis](diagnostic32-protocol-2026-10-18.md): 30 of 32 assigned local episodes were collected; the [outcome review](diagnostic32-outcome-review-2026-10-27.md) found one local success, corroborated in the [adjudication](diagnostic32-adjudication-2026-10-27.md). These are dated pilot results, not full-game scores or a demonstrated intervention effect.
- [Reference step counts](reference-step-counts.md) for the five core games.
- [Current stateless process report](stateless-astra-process-2026-12-12.md) and [retained process report](retain-all-history-astra-process-2026-12-21.md).
- Historical retired-arm reports: [retrained_chunked GPT-6 Astra process scores](retrained-chunked-astra-process-2026-12-16.md) and [GPT-6.3 Astra process scores](retrained-chunked-astra63-process-2026-12-19.md).
- [Astra harness result provenance](astra-harness-results-provenance.md), [new five-game `paradigm3` scores](paradigm3-astra-five-game-results.json), and the historical [three-harness Arles comparison](astra-arles-three-harnesses-2026-12-14.md) for run lengths, corrections, and comparison limits. The former `paradigm3` result is now labeled `retain_all_history`.

The outcome judge uses per-game specifications in
[`rubrics/core-five-v1-draft/`](../rubrics/core-five-v1-draft/) and the
[milestone inventory](../MILESTONES.md). The process judge's six dimensions and
coverage rules are in [RUBRICS.md](../RUBRICS.md). Raw trajectories and judge
receipts remain outside this public documentation index.

Dated experiment specifications and files under `validation/` are historical
snapshots. Their recorded hashes and settings should not be read as the current
source tree or installation instructions.
