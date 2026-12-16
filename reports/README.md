# LakeBench reports

Use the [main README](../README.md) for the benchmark overview, setup, and
current results, including the Paradigm 3 table. The reports and artifacts
available in this checkout are:

- [Basic four-model outcome table](outcome-judge/four-model-outcome-2026-11-09.md) and its per-run JSON files in `outcome-judge/`.
- [Checkpoint diagnosis protocol](diagnostic32-protocol-2026-10-18.md), [outcome review](diagnostic32-outcome-review-2026-10-27.md), and [local-success adjudication](diagnostic32-adjudication-2026-10-27.md) are dated historical records.
- [Reference step counts](reference-step-counts.md) for the five core games.
- [retrained_chunked Astra process scores](retrained-chunked-astra-process-2026-12-16.md) and the [stateless process comparison](stateless-astra-process-2026-12-12.md).

The outcome judge uses per-game specifications in
[`rubrics/core-five-v1-draft/`](../rubrics/core-five-v1-draft/) and the
[milestone inventory](../MILESTONES.md). The process judge's six dimensions and
coverage rules are in [RUBRICS.md](../RUBRICS.md). Raw trajectories and judge
receipts remain outside this public documentation index.
