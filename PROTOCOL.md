# LakeBench protocol

This document describes the current registered benchmark procedure. Each
reported episode must retain its exact run configuration; the CLI examples in
the README are illustrative rather than byte-for-byte reproductions.

## Task and interface

The agent receives a cropped game screenshot and returns one click, drag,
allowed key, or wait action per decision. The runner executes the action and
records its before/after frames, action, feedback, model response, and usage.
The agent receives no DOM, hidden game state, outcome detectors, judge rubric,
or walkthrough. Game registration in [games.py](lakebench/games.py) fixes each
game's access route, viewport, crop, and launch sequence; model registration
fixes the provider route and request settings.

## Episode controls

Record the game and model identifiers, provider, prompt and action schema,
reasoning effort, harness and memory mode, decision ceiling, token allowance,
and stop reason. Invalid actions consume a decision, receive bounded feedback,
and are not silently repaired. A stopped or interrupted episode remains part
of the evidence. A resume must preserve the original configuration and pass
the saved-scene and inventory checks before further model calls.

The three selectable harnesses are `stateless`, `paradigm3`, and
`retain_all_history`. The new `paradigm3` uses the upstream Sinking Star
conversation loop with LakeBench browser actions and OpenRouter compaction;
`retain_all_history` is the earlier LakeBench retained loop. The README's
recorded comparison predates this rename and includes only `stateless` and
`retain_all_history`. Original run IDs remain in source evidence; the
[result report](reports/astra-harness-results-provenance.md) maps those IDs to
current names and documents run-specific ceilings. `retrained_chunked` is a
retired historical arm and cannot be selected for new episodes.

## Evaluation

The deterministic outcome judge scans saved after-frames under the registered
per-game milestone specification. It credits each supported milestone at most
once and reports reached/scored milestones. The process judge rates observable
behavior at reviewable opportunities on six 0–4 dimensions. The
[rubric](RUBRICS.md) defines scoring and aggregation. Outcome and process
scores are reported separately. For published comparisons, retain the detector
version, judge model and rubric version, packet coverage, opportunity counts,
source hashes, and any corrected or superseded result. The
[limitations](docs/LIMITATIONS.md) describe interpretation constraints.

## Evidence and access

Keep raw trajectories, browser state, requests, and credentials outside the
public source package. Publish only reviewed aggregate results and approved
example frames. Use an authorized game-access route. Paid rollout and process
judging incur API charges; record usage and reconcile costs. Scoring saved
frames with the deterministic outcome judge does not call a model API.
