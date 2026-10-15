# Evidence-backed progress, version 1.1

The primary metric is **verified milestone progress at a fixed action budget**.
Freeze a game-specific rubric before running a model. Assign each milestone a
positive weight, publish the weights and rubric version, and keep the rubric out
of the player context. Prefer meaningful puzzle transitions to mouse clicks or
inventory size. Count an achievement once even when its item is later consumed
or the model repeats it. Give alternative solution paths equivalent credit in
the milestone criterion, rather than requiring mutually exclusive paths.

For milestone weights `w`, verified achievements `A`, and unresolved milestones
`U`, report the interval:

`progress = [100 × sum(w[A]) / sum(w), 100 × sum(w[A ∪ U]) / sum(w)]`.

The lower endpoint is the conservative primary score. Unknown is not failure.
This is cumulative verified milestone coverage, not a claim that the same
percentage of the optimal solution or final game state is complete. Completion
remains a separate outcome, and resets/regressions must be disclosed.
Report weighted review coverage alongside it. Do not compare a partial review
with a fully reviewed final trajectory as though both were final scores.
There is no universal meaning to a 5-point difference between different games;
compare within a frozen rubric first, then macro-average per-game percentages
over a fixed game set and separately report success rate and coverage.

## Proposed v4 granularity

The Arles v2 draft adds selected acquisition landmarks before multi-part puzzles
are finished. This avoids making all early verified work invisible behind the
v1 requirement to restore both paintings and collect their rewards. It does not
turn arbitrary inventory size into a score: only the predeclared landmarks count.
Its twenty equal weights are a transparent scoring convention, not measured
difficulty. The Lake v1 remains unchanged; Seasons v1 remains a draft.

Rubric identity is the pair `(id, version)`. Preserve v1 annotations and results;
do not silently rescore them with v2 or compare percentages across those versions.
The proposed Arles v2 and Seasons draft still require browser-route validation
and approval before freezing. A rubric file passing structural tests does not
establish that its milestones or ending are correct in the target build.

## Efficiency and completion

Report the area under the progress curve, normalized by the predeclared action
budget. Verified progress achieved at action `t` contributes
`weight × (budget − max(1,t) + 1) / budget` to the unscaled lower AUC.
Carry the last observed progress through unused budget; never pretend unexecuted
actions occurred. Report early success, model stop, infrastructure failure, and
budget exhaustion separately. A failed run is not secretly a successful short run.

If the first achievement time is not known exactly, credit it only from the first
verified evidence frame for the lower AUC. The upper AUC permits earlier
achievement and unresolved milestones; this is an uncertainty interval, not a
confidence interval. Use `first_action_exact: true` only after checking earlier
frames. AUC is secondary to progress and verified completion, not a replacement.

Completion is an independently reviewed ending, not the player's `done` action.
Report verified completion and actions to its evidence separately. Do not award
100% merely because a model says it finished. Distinguish accepted endings from
deaths, transient animations, and inaccessible browser/player states.

## Annotation and evaluation

Use a reviewer identity and version-matched annotations. Each achieved milestone
needs a cumulative action number and the corresponding recorded after-image.
Missing decisions default to unknown. `not_achieved` requires a rationale based
on trajectory review, not just an item missing from a final inventory screenshot.
The scorer checks image existence and recorded hashes, but cannot certify the
semantic correctness of a reviewer. Preserve reviewer decisions for auditing.
The run's `final.png` is also allowed at the final executed-action count, so a
delayed ending animation does not require inventing an extra action. Its digest
is recorded, but is marked as not verified against an action-log hash.

```json
{
  "rubric_id": "game-rubric",
  "rubric_version": "1.0.0",
  "reviewer": "reviewer identity and method",
  "reviewed_through_action": 1000,
  "milestones": {
    "example": {
      "status": "achieved",
      "evidence": {"action": 38, "image": "0037-after.png"},
      "first_action_exact": false
    }
  },
  "completion": {"verified": null}
}
```

```bash
python -m lakebench.metrics runs/RUN --rubric rubrics/GAME.json \
  --annotations annotations.json --budget 1000
```

The scorer follows resume ancestry, excludes recovery/setup and legacy failed
rows without after-images, and
validates cumulative evidence indices. Combined replay directories also work.
It never overwrites previous metrics and includes rubric/annotation hashes.
Publish action budget, prompt condition, model ID, provider route, browser/game
build information where available, costs, errors, and recovery events. For repeat
studies, keep conditions fixed and report individual runs; two trajectories are
not enough for a stable success-rate or variance estimate.
These are public games with public walkthroughs, so prior training exposure is
possible even without runtime browsing. Success alone is not proof of novel
puzzle reasoning. Keep infrastructure-invalid runs visible but distinguish them
from valid-game model failures rather than silently pooling or discarding them.

## Exported recovery ancestry

Keep exported segments in a common `TRIAL/RUN` directory layout. When source
configs contain remote paths, pass `--artifact-root LOCAL_EXPORT_ROOT` to
`lakebench.metrics` and `scripts/result_table.py`. This explicitly resolves each
ancestor by its recorded trial/run identity, refuses root escapes and cycles,
and never rewrites the original configuration. Without this option, original
paths must remain accessible; there is no guessed directory search.

Score the complete ancestry with the original cumulative budget and annotations
whose evidence indices span all segments. The result-table builder verifies
matching player/environment settings and audited ancestors, sums returned
decisions, executed inputs, rejections, costs, and play time, and labels outcomes
with `recovered_` rather than treating them as uninterrupted or independent runs.
Missing cost/time values remain unknown rather than silently becoming zero.
The original interrupted-prefix row remains a separate preserved observation.

## Main report versus development audit

Operationally interrupted or incorrectly configured attempts are not model
outcomes. Recover/retry them within approved limits and publish one cumulative
valid result when ready; keep prefixes and costs in the separate audit trail.
The main table exporter requires each included manifest entry to carry
`evaluation_validity: "valid_model_trial"`. Use `operator_error`,
`infrastructure_failure`, `pending_recovery`, or `review_required` otherwise.
Infrastructure-prefix scopes cannot become model results merely by labeling them
valid. Genuine, reviewed early model stops remain reportable; do not hide poor
model performance that occurred under valid conditions.

`scripts/result_table.py --include-development-records` is an explicit diagnostic
export, not a leaderboard. Normal exports omit those records. This changes the
presentation, not the obligation to complete approved recoveries or preserve
their artifacts. No additional spending or protocol changes are authorized by
the reporting policy.

## Decision-budgeted feedback runs

In feedback protocol v2, the time axis includes all returned decisions: valid
inputs, rejected no-ops, and terminal decisions. Evidence action indices and
`reviewed_through_action` refer to cumulative **decision turns** for these runs.
`budget_unit` identifies the axis; `executed_actions` remains a separate physical
input count. Rejected decisions have real after-images and remain in the AUC
denominator, so invalid outputs cannot improve apparent efficiency by disappearing
from the log. The scorer refuses traces with uncertain execution or missing
decision evidence. Legacy strict traces retain their original executed-action
axis; do not pool protocol versions without disclosing the difference.
