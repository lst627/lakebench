# Historical annotation-based progress metric, version 1.1

This document specifies the earlier reviewer-annotation workflow implemented by
`lakebench.metrics`. The current published comparison uses the deterministic
[outcome judge](lakebench/outcome_judge.py) and reports reached/scored milestones;
the separate [process judge](RUBRICS.md#process-calculation) reports behavioral
ratings. Do not read the weighted interval below as the current outcome score.

In this annotation workflow, the primary metric is **verified milestone progress
at a fixed action budget**.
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
