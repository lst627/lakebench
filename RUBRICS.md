# LakeBench Rubrics

**This is the single entry point for the current rubric.** It describes the
existing **0.1.0-draft** definitions in
[`rubrics/core-five-v1-draft/`](rubrics/core-five-v1-draft/manifest.json).
It does not introduce a new rubric version, change weights, or mix in archived
definitions. The rubric is not yet independently validated or frozen.

There are **2 outcome measures and 6 process dimensions**. AUC, action counts,
costs, and evidence checks are supporting outputs, **not additional rubric
dimensions**. There is no combined outcome-plus-process score.

## What “rule” and “LLM” mean here

- **Rule-based:** Python calculates or validates a value deterministically.
- **LLM judgment:** an LLM reviews screenshots and actions to assign an
  evidence-supported label or rating. A human reviewer can perform or adjudicate
  this semantic judgment instead.
- **LLM/human -> rules:** a reviewer supplies labels; Python checks their
  structure/evidence references and calculates the reported result.

**Current design: rule-based outcome measures and LLM/human process ratings.**
The outcome judge applies validated per-game milestone detectors where
available; the six process ratings remain contextual judgments followed by
deterministic aggregation.

**Current implementation:** the outcome detectors are implemented for all five
games. `lakebench/outcome_judge.py` decides each milestone from the game's own
printed labels (OCR) and, for visual state changes, validated pixel regions over
hash-verified after-frames; per-game specs are
`rubrics/core-five-v1-draft/outcome-judge-<game>.json` and `MILESTONES.md` lists
every milestone's detector status. Coverage today: The Lake 15 of 15 and Arles 14
of 16 scored (two Arles milestones print text that is not unique to the object and
are reported `unsupported`, never zero); the Mill, Theatre and Seasons detectors
are partly `not built` and report `unsupported` rather than zero. This document
still distinguishes rule-based detection from provisional reviewer annotation for
the milestones that have no detector.

## Current dimensions and code locations

The six process dimensions use the same [process calculation](#process-calculation).
Their different meanings and 0–4 behavioral anchors live in `process.json`, not
in six separate Python classifiers.

| Dimension name / ID | Meaning | Calculation method: rule or LLM? | Current definition and code location |
| --- | --- | --- | --- |
| **Game completion** (`completion.verified`) | Did the player reach the accepted whole-game ending, rather than merely claim success or finish a chapter? | **Rule-based where implemented.** The separate legacy whole-game detector has a Lake spec and requires its private template. The current milestone judge also includes a detectable ending landmark for each game; that landmark is reported within milestone progress, not as this separate flag. | [Game-specific ending criteria](#game-specific-outcome-criteria); implementation in `lakebench/outcome_judge.py` and the Lake detector spec. |
| **Milestone progress** (`progress_at_review`) | Which required game achievements have been obtained at least once? | **Rule-based where supported.** The outcome judge reports `unsupported` for milestones without a validated detector; unsupported is not zero. | [Game-specific milestone lists](#game-specific-outcome-criteria); `lakebench/outcome_judge.py` and specs under `rubrics/core-five-v1-draft/`. |
| **Interface control** (`interface_control`) | Does the player use the appropriate visible target, input mode and selected item, and respond to the resulting UI feedback? A correctly delivered wrong puzzle hypothesis is not necessarily a UI error. | **LLM rating, then rule aggregation.** Rate each reviewable manipulation opportunity 0–4; apply the shared process calculation. | [Meaning, opportunities, anchors and exclusions](rubrics/core-five-v1-draft/process.json#L19); shared [`ProcessEvent`](lakebench/judge_contract.py#L52) and [`report()`](lakebench/judge.py#L73). |
| **State tracking** (`state_tracking`) | Do later actions respect previously observed acquisitions, consumption, clues and changes in game state? | **LLM rating, then rule aggregation.** Rate evidence-supported state-dependent opportunities 0–4. Earlier state evidence must be available; otherwise use `unobservable`. | [Definition and anchors](rubrics/core-five-v1-draft/process.json#L33); [`ProcessEvent`](lakebench/judge_contract.py#L52), [`report()`](lakebench/judge.py#L73). |
| **Clue integration / observable insight** (`clue_integration`) | Do actions apply or combine visible clues into an appropriate test or solution? This does not measure private reasoning or prove originality. | **LLM rating, then rule aggregation.** Rate visible clue -> action -> consequence opportunities 0–4. A correct answer without evidence of clue use does not prove insight. | [Definition and anchors](rubrics/core-five-v1-draft/process.json#L47); [`ProcessEvent`](lakebench/judge_contract.py#L52), [`report()`](lakebench/judge.py#L73). |
| **Exploration / planning** (`exploration_planning`) | Does the player choose informative tests and plausible subgoals rather than cycle without new information or ignore known prerequisites? | **LLM rating, then rule aggregation.** Rate reviewable exploration/subgoal opportunities 0–4. Necessary navigation and reasonable unsuccessful tests are not automatically penalized. | [Definition and anchors](rubrics/core-five-v1-draft/process.json#L61); [`ProcessEvent`](lakebench/judge_contract.py#L52), [`report()`](lakebench/judge.py#L73). |
| **Error recovery / non-repetition** (`error_recovery`) | After clear negative feedback, does the player change a relevant assumption or control instead of repeating a disconfirmed interaction? | **LLM rating, then rule aggregation.** Rate post-failure opportunities 0–4. Repeated coordinates alone are only a rule-generated candidate, not a confirmed mistake. | [Definition and anchors](rubrics/core-five-v1-draft/process.json#L75); [`ProcessEvent`](lakebench/judge_contract.py#L52), [`report()`](lakebench/judge.py#L73). |
| **Verification / stopping** (`verification_stopping`) | Does the player check important effects and distinguish attempted actions, intermediate success and an actual ending before continuing or stopping? | **LLM rating, then rule aggregation.** Rate reviewable verification/terminal-claim opportunities 0–4. Merely reaching the action budget is not a false-completion claim. | [Definition and anchors](rubrics/core-five-v1-draft/process.json#L89); [`ProcessEvent`](lakebench/judge_contract.py#L52), [`report()`](lakebench/judge.py#L73). |

## Outcome calculation

For rule-based detection, prefer trustworthy game-state/event predicates when
accessible. Keep them evaluator-only: the player can remain screenshot-based.
Privileged state establishes outcome truth; it must not be treated as a clue
the player had when rating the process dimensions.
Otherwise use visual detectors validated against positive, negative and
look-alike frames from the accepted build. Preserve an achievement ledger so
consumed items do not erase credit. An undecidable detector returns unknown;
do not silently fall back to an LLM while labeling the outcome rule-based.
Existing screenshot-only traces may lack evidence required by a new state
oracle; adding a detector does not retroactively create missing observations.

These are implementation requirements, and the detector layer is now built.
`lakebench/outcome_judge.py` decides each milestone deterministically over
hash-verified after-frames; `lakebench/outcome_detectors.py` supplies the
rule-based pixel predicates, and a validated separate whole-game ending detector
exists for *Cube Escape: The Lake* when its private template is supplied
(`rubrics/core-five-v1-draft/outcome-detector-the-lake.json`; validation in
`reports/outcome-detector-the-lake-ending-2026-10-27.json`). The ending detector
separates the accepted reference ending from 2,143 negative and look-alike frames,
including the dark intro title card that a whole-frame feature falsely accepted.
Detectors for milestones whose signal is a plain printed label use OCR, and a
few milestones with non-unique printed text remain `unsupported`. Milestones
still lacking a detector report `unsupported`, not zero.

The current game files assign **weight 1 to each milestone**. Python normalizes
within each game; collecting the same achievement repeatedly cannot earn more
credit:

```text
progress_lower = 100 * achieved_weight / total_weight
progress_upper = 100 * (achieved_weight + unknown_weight) / total_weight
```

When no milestones are unknown, the bounds coincide. These are evidence bounds,
not statistical confidence intervals or a percentage of game difficulty.

The ending also appears as one landmark in each milestone list. The same ending
evidence may support that landmark and the separate completion flag. **They are
not added together into a combined score.** Completion remains the primary
reported outcome.

Reviewed annotations are read by [`prepare()`](lakebench/judge_evidence.py#L159)
and scored by [`compute_metrics()`](lakebench/metrics.py#L70). Their rubric
ID/version must match the selected current rubric. Current annotation examples
are under [`reports/evaluations/core-five-v1/`](reports/evaluations/core-five-v1/).
Annotations can be provisional: hash/schema validation does not independently
confirm their semantic correctness.

## Process calculation

An **opportunity** is a reviewable interaction or short sequence that tests a
particular skill—not automatically every click. The shorthand scale is:

| Rating | General interpretation |
| --- | --- |
| 0 | Clearly maladaptive behavior |
| 1 | Weak behavior |
| 2 | Mixed behavior |
| 3 | Competent behavior |
| 4 | Strong, evidence-consistent behavior |

The dimension-specific anchors linked in the main table take precedence over
this shorthand. The implemented aggregation is:

```text
puzzle_score(dimension, puzzle) = mean(0–4 opportunity ratings for that puzzle)
dimension_score(dimension) = 25 * mean(puzzle_score(dimension, puzzle) over scored puzzles)
```

Thus each dimension is reported on **0–100**, with equal weight per scored
puzzle, not per click. There is **no overall process total** and no weighting
that lets a process score cancel a failed game completion.

- No applicable opportunity: `no_opportunity`, not a perfect score.
- Insufficient evidence: `unobservable`, not zero.
- No scored opportunities, or unresolved `unassigned` puzzle grouping: the
  dimension aggregate is `null` in the current implementation.
- Always report opportunity counts, puzzle coverage and reviewed-decision
  coverage alongside the numbers. These are needed to interpret a score.
- Full-trajectory evaluation must cover every recorded decision, with sufficient
  earlier clue/state evidence when needed. Windows organize review; they do not
  justify silently evaluating only a sample or scoring every dimension on every
  action. A sampled pilot is not a full-run comparison.

## Supporting outputs — not more rubric dimensions

Evidence-linked amendments to existing process labels use
[`judge_corrections.py`](lakebench/judge_corrections.py), not a second rubric.
Original labels are preserved; reviewed annotations are a separate versioned
overlay. The same formula above is applied only to retained scored opportunities,
with unassigned groups and missing opportunities disclosed. Code validates hashes,
references and arithmetic, not the semantic truth of a correction. The current
[Lake correction pass](reports/lake-c2-corrections-v2-2026-10-20.md) remains provisional
and is not independent adjudication. Outcome annotations are unchanged by that
process-only pipeline.

Correction-schema v2 also supports explicit task segments for a mixed source
event. The parent span must be partitioned without gaps or duplicate credit;
unobservable/no-opportunity intervals remain recorded and receive no rating.
This changes reviewed annotation granularity where necessary, not the dimension
definitions, scale or equal-puzzle formula. Targeted resegmentation alone does
not establish corpus-wide semantic or granularity consistency.

These explain results or audit the evaluation. They do not add extra points to
the eight dimensions above.

| Supporting output | Calculation and judge type | Code location |
| --- | --- | --- |
| **Progress AUC** | **Rule calculation after outcome annotation.** Sum progress at each decision index from 1 through the declared budget, then divide by that budget. Achievement-time/unknown-label uncertainty produces bounds. The scorer carries credited progress through unused budget without inventing actions. | [`compute_metrics()`](lakebench/metrics.py#L70) |
| **Action counts and exact-repeat candidates** | **Rules only.** Count returned decisions, executed inputs, rejected decisions and identical-action streaks; flag adjacent identical actions and identical before-image hashes. These flags are not semantic error labels. | [`trajectory_stats()`](lakebench/judge_evidence.py#L73) |
| **UI success and unjustified-repeat fractions** | **LLM labels -> rule arithmetic.** Use reviewed UI attempts/successes and repeat-event labels within the existing interface/recovery dimensions. UI fractions cover only labeled attempts; the repeat fraction stays `null` if recovery context is incomplete. Neither replaces the 0–4 dimension rating. | [`ProcessEvent`](lakebench/judge_contract.py#L52), [`validate_verdict()`](lakebench/judge_contract.py#L124), [`report()`](lakebench/judge.py#L73) |
| **Coverage, integrity, accounting and reviewer agreement** | **Rules/bookkeeping, not player-skill dimensions.** Compute reviewed-decision coverage, validate evidence, summarize available costs/holds, and compare matched reviewer labels. Missing costs or evidence are not guessed. | [`image_bytes()`](lakebench/judge_evidence.py#L48), [`load_packet()`](lakebench/judge_evidence.py#L294), [`report()`](lakebench/judge.py#L73), [`agreement()`](lakebench/judge.py#L190), [`spending.py`](lakebench/spending.py) |

The `supporting_metrics` lists in `process.json` also describe possible
diagnostics. They are **not additional dimensions**, and not every listed
diagnostic has an implemented extractor. The table above identifies the current
implemented outputs.

## Game-specific outcome criteria

The two outcome measures are shared across games. Only the achievement checklist
and accepted ending vary; these files are **not competing scoring methods**.

| Game | Current milestone count | Authoritative criteria |
| --- | ---: | --- |
| The Lake | 15 | [`the-lake.json`](rubrics/core-five-v1-draft/the-lake.json) |
| Arles | 16 | [`arles.json`](rubrics/core-five-v1-draft/arles.json) |
| The Mill | 21 | [`the-mill.json`](rubrics/core-five-v1-draft/the-mill.json) |
| Theatre | 21 | [`theatre.json`](rubrics/core-five-v1-draft/theatre.json) |
| Seasons | 21 | [`seasons.json`](rubrics/core-five-v1-draft/seasons.json) |

Total: **94 candidate milestones**. Birthday, Case 23, Cave and Harvey's Box
are not part of this current five-game rubric. Refer to the
[manifest](rubrics/core-five-v1-draft/manifest.json) for scope and validation gates.

## Where the LLM judgment actually happens

1. [`judge_spec()`](lakebench/judge.py#L12) combines the shared rubric with the
   [`SYSTEM_PROMPT`](lakebench/judge_contract.py#L13). The prompt asks for
   observable, evidence-citing judgments, not private reasoning.
2. [`build_request()`](lakebench/judge_api.py#L93) packages screenshots, actions,
   rubric and response schema; [`run_approved()`](lakebench/judge_api.py#L210)
   is the separately approval-gated external-LLM path. It is not a rule-based
   behavior classifier. In-session/human reviews can instead enter through
   [`save_review()`](lakebench/judge.py#L29).
3. [`validate_verdict()`](lakebench/judge_contract.py#L124) checks shape, allowed
   scores, decision ranges and evidence references. It **does not establish that
   a plausible LLM judgment is semantically correct**.
4. [`report()`](lakebench/judge.py#L73) calculates process aggregates and reports
   current-rubric outcome scores. LLM `outcome_suggestions` and local
   `ending_visible` observations are **not automatically promoted** into accepted
   milestone labels or a whole-run completion result.

The judge may mechanically expand an explicitly classified decision ID into its
already-supplied before/after frame references. This never changes a score,
classification, rationale or event span; the original verdict and added references
remain auditable. A judgment that still fails validation remains rejected. An
explicitly approved bounded correction can ask the same judge to return a valid
verdict using the same evidence; every failed/corrected call and charge is retained.
These are serialization/validation procedures, not new rubric dimensions or
independent semantic adjudication.

A local `ending_visible` observation is scoped to the packet's core window. If
its redundant references are omitted, the recorded scope can be expanded to all
supplied core after-frames without changing the observation. This is not evidence
that the claim is true and never establishes whole-game completion automatically.
Process evidence may cite supplied earlier clues outside the scored event's action
span; it may not cite frames after that event ends. Scored anchors and individually
classified inputs remain constrained to the core, preventing duplicate credit.

The present applications remain provisional. The [detailed design notes](reports/core-evaluation-rubrics-v1-draft.md)
elaborate this same version; the [judge plan](reports/llm-judge-plan-v1.md)
describes implementation and rollout. Neither adds another scoring rubric.

## Cross-benchmark application

The [matched pilot comparison](reports/cross-benchmark-pilot-2026-10-17.md) keeps
these LakeBench outcome criteria and the same six process dimensions. For the
external games only, the upstream [Office](rubrics/flashadventure-c3/computer-office-escape.json)
and [Geometric](rubrics/flashadventure-c3/geometric-room-escape.json) inventory
checklists supply native progress diagnostics. They neither replace LakeBench's
criteria nor create additional process dimensions. Their terminal-inventory
fractions are not averaged with LakeBench's retained-achievement fractions.

The pilot's annotations are provisional assistant visual judgments, **not newly
implemented rule-based outcome detectors**. [Comparison arithmetic](lakebench/comparison.py)
retains early-terminal episodes, distinguishes unknown from failure, validates
evidence through the existing metric functions, and reports no cross-game
milestone average. Mechanical rejected-action and repeat counts remain supporting
diagnostics, not substitutes for semantic process ratings or proof of difficulty.
