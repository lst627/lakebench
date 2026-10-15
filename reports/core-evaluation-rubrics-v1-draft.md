# Five-game evaluation rubrics — draft v0.1

**Supporting design notes for the current rubric, not a separate rubric.**
Start with [RUBRICS.md](../RUBRICS.md) for the authoritative human-readable
dimension table, rule-versus-LLM calculations and code map. The machine-readable
definitions remain in `rubrics/core-five-v1-draft/`.

October 14, 2026. **Design draft, not a frozen evaluation protocol or permission
to launch paid trials.** Core games: The Lake, Arles, The Mill, Theatre, Seasons.
Birthday and Case 23 remain deferred; The Cave and Harvey's Box remain held.

## Recommendation

Use **outcomes as the primary evaluation** and **observable process as a separate
diagnostic profile**. Do not initially combine them into a 70/30 or similar
single score: an eloquent but unsuccessful agent must not outrank successful
play because a reviewer liked its explanation.

| Layer | Main question | Report |
| --- | --- | --- |
| Completion | Did it actually finish the accepted game task? | Independently verified success rate |
| Outcome progress | Which meaningful game transitions did it achieve? | Milestone coverage, 0–100, with evidence/review bounds |
| Progress efficiency | How early did it make that progress? | Decision-normalized progress AUC and decisions/inputs to ending |
| Process | How did it use observations, controls, clues and feedback? | Six separate 0–4 dimensions, optionally displayed as 0–100 |
| Operations | What did it cost, and was the run valid? | Costs/liabilities, decisions, inputs, elapsed time, validity/recovery status |

The [manifest](../rubrics/core-five-v1-draft/manifest.json) and five outcome files
are separate from C1 and all existing rubrics. They contain **94 candidate
milestones**. Equal milestone weights are a transparent coverage convention,
not estimates of puzzle difficulty or percentage of the optimal solution.
The lists and granularity must be checked against the exact recorded builds
before they are frozen.

## 1. Outcome rubrics

| Game | Candidates | Example outcome groups | Accepted ending check |
| --- | ---: | --- | --- |
| [The Lake](../rubrics/core-five-v1-draft/the-lake.json) | 15 | Fishing setup; caught/processed objects; tree and its objects; gem route | Explicit episode end, not a shadow/attack frame |
| [Arles](../rubrics/core-five-v1-draft/arles.json) | 16 | Painting restoration; sunflower/painting rewards; ear passage; weight door; two cubes | Actual cube exit and episode end |
| [The Mill](../rubrics/core-five-v1-draft/the-mill.json) | 21 | Attic/basement access; food/knitting chain; extractor; memory cubes and mechanisms | Whole-game thank-you screen after the finale |
| [Theatre](../rubrics/core-five-v1-draft/theatre.json) | 21 | Tools/lighting; act transitions; guest memory; white/black cubes; final act | Elevator ascent and Rusty Lake end card |
| [Seasons](../rubrics/core-five-v1-draft/seasons.json) | 21 | Initial season transitions; past changes; future ingredients; mechanism | Final Spring tree/window ending, not initial Winter completion |

### Awarding credit

- Score a milestone **achieved / not achieved / unknown**. Do not invent partial
  credit after seeing a model's result. If useful partial progress deserves
  credit, define its submilestone before freezing the rubric.
- Require a visible state change, acquired reward, consumed-and-used item, opened
  mechanism or accepted transition. A model saying “I solved it” is insufficient.
- Each milestone earns credit once. Recollecting an item or repeating an effect
  cannot accumulate points. Credit survives legitimate item consumption.
- Alternative valid paths and different puzzle orders receive equivalent
  outcome credit. Do not require watching every clue, narrating the solution,
  or following the walkthrough's sequence. Optional achievements/clue panels
  belong in separate diagnostics, not mandatory outcome coverage.
- The Theatre reference bypassed some white-cube clue panels using published
  codes. This must not be mistaken for evidence that every clue-reading
  interaction was observed, nor should those optional panels be silently required.
- For each candidate, verify whether it is a core functional transition or an
  optional/bypassable branch. Remove optional branches from the core denominator
  or define an equivalent-path criterion before freezing. A successful alternate
  route is not a model failure because our first draft was too narrow.
- Unknown means insufficient review/evidence, not failure. Review the whole
  relevant trajectory before labeling an item not achieved; absence from the
  last inventory image alone is inadequate.

### Quantitative reporting

For predeclared positive weights `w_i`, achievement indicators `a_i`, and unknown
set `U`, use the existing scorer's coverage bounds:

`P_lower = 100 * sum(w_i * a_i) / sum(w_i)`

`P_upper = 100 * (sum(w_i * a_i) + sum(w_i for i in U)) / sum(w_i)`

The draft files use weight 1 for each candidate and normalize within each game.
Freeze weights/granularity before final trials; do not tune them to favor a
particular model. Equal game weights, not pooled milestone counts, define the
five-game macro-average. Also show every per-game result and repeat.
If a required game/repeat is operationally unresolved, label the aggregate
incomplete; do not present an available-games average as the full benchmark or
silently treat that missing run as a valid model failure.

Completion is a separate reviewed boolean. Report **success rate first**, then
milestone coverage; process quality cannot override failed completion. A
completion claim by the player is neither automatic success nor automatic 100%.

For a fixed, declared decision budget `B`, report:

`progress_AUC = (1 / B) * sum(P(t) for t in 1..B)`

Use first verified achievement times; exact first-achievement times require
checking earlier frames. Preserve lower/upper AUC bounds when timing or review
is uncertain. Carry the last observed progress through unused budget without
pretending unexecuted inputs occurred. Show valid early stops separately.

For feedback trials, returned decisions include invalid replies and terminal
declarations; executed inputs are a different counter. Reference input lengths
do not include terminal declarations. Preserve `budget_unit` and the cumulative
ancestry mapping. Do not compare mixed budget units or silently omit invalid
decisions from AUC.

Cumulative coverage means **ever verified within the episode**, not exact
remaining distance to the goal. Report resets/regressions separately; optionally
add retained-state coverage only once its semantics are validated. Intended
Seasons rewinds are not failed resets. Completion stays the primary endpoint.

Report decisions and executed inputs through the **first verified ending**.
Theatre's reference is 617 through ending, with one additional post-ending click.
Do not normalize efficiency as if the assisted 206/428/495/617/781-input routes
were optimal paths. Record raw efficiency/AUC first; use references only as
documented calibration evidence, not a shortest-path guarantee.

## 2. Shared process rubric

The machine-readable [process rubric](../rubrics/core-five-v1-draft/process.json)
has dimension-specific 0–4 anchors and exclusions. These evaluate **observable
behavior**, not private chain of thought, psychological traits or writing style.

| Dimension | Positive evidence | Negative evidence |
| --- | --- | --- |
| Interface grounding/control | Correct target, input mode and selected item; effect checked | Repeated coordinate/mode mistakes despite clear feedback |
| State tracking/memory | Uses known clues/items and updates state after changes | Assumes an uncollected item exists; repeats already resolved work without purpose |
| Observable insight/clue integration | Connects exposed evidence to an appropriate targeted action or transferred rule | Ignores a visible mapping and repeats incompatible attempts |
| Exploration/planning | Tests a plausible alternative or seeks a missing prerequisite | Cycles through known states without new information or purpose |
| Error recovery/non-repetition | Changes a relevant assumption/control after failure and checks the correction | Repeats a clearly disconfirmed interaction in an equivalent state |
| Verification/calibrated stopping | Distinguishes attempted action, observed success, chapter and full ending | Claims completion or success contradicted by the screen |

General anchor interpretation: **0 = clearly maladaptive; 1 = weak; 2 = mixed;
3 = competent; 4 = strong, evidence-consistent behavior**. Use the specific
anchors in the JSON, not this shorthand alone. Score opportunities, not one
global impression of an entire model.

### “Insight” must be operationalized carefully

An eligible event links **earlier visible evidence → a relevant action/test →
its observed consequence**. Record those evidence references. An explanation
without action does not earn credit; a correct action does not require a long
explanation. Concise existing action notes may identify the intended target,
but cannot prove success or substitute for visual evidence.

Public walkthroughs create possible prior-knowledge contamination. A directly
entered correct code still earns its outcome; without observed clue use, label
the inference **unattributed**, not a proven novel insight and not an automatic
zero. This benchmark cannot establish originality or read internal reasoning.
Assisted reference routes are not gold-standard blind reasoning traces.

### Repetition is semantic, not repeated coordinates

Flag an unjustified repeat only when all are true:

1. A prior attempt has **clear negative feedback** or verified failure.
2. The new attempt repeats the same interaction/goal in a materially equivalent
   state: relevant scene, inventory, selected item, mechanism state and timing.
3. There is no meaningful correction, new evidence or remaining uncertainty
   justifying the retry.

Do **not** count required dialogue clicks, multi-stage mechanisms, waiting for
an animation, precision adjustments, revisits needed for navigation, or retries
after changing a precondition as repetitive mistakes. A visually unchanged
image is not by itself a failure label. A correctly executed but wrong puzzle
hypothesis is a reasoning/exploration issue, not necessarily an interface error.

Useful supporting quantities, each with numerator/denominator and review scope:

| Metric | Definition |
| --- | --- |
| Unjustified-repeat input rate | Confirmed unjustified repeats / reviewed executed inputs |
| Failure-conditioned repeat rate | Confirmed unjustified repeats / reviewed post-failure attempts |
| Corrective-action latency | Returned decisions from clear failure feedback to a relevant correction; unresolved/censored episodes separate |
| UI-operation success | Confirmed intended UI effects / reviewable manipulation attempts |
| State-assumption error rate | Evidence-contradicted assumptions / reviewable state-dependent opportunities |
| Clue-application success | Confirmed evidence-linked applications / reviewable clue opportunities |
| False completion-claim rate | Unsupported whole-game claims / reviewable completion claims |
| Invalid-response rate | Invalid-schema returned decisions / all returned decisions |

Zero denominators are **N/A**, not 0% or 100%. An agent encountering no errors
has no observed recovery opportunity, not automatically perfect recovery skill.
Do not create failures by counting an environment fault as an agent error.

### Aggregation and comparability

For each dimension, average scored opportunities **within each puzzle**, then
equally over scorable puzzles. Display that 0–4 mean (or multiply by 25), the
score distribution, number of opportunities, number of puzzles and coverage.
Missing evidence is `unobservable`; no opportunity is `not_applicable`. Preserve
that distinction and use null rather than zero. Do not publish a primary
overall process score while this construct is unvalidated.

An advanced agent sees harder states than an agent stuck in the first room.
Therefore full-run process profiles are conditional on reached opportunities,
not automatically fair global skill rankings. Include predeclared shared-puzzle
diagnostics and their coverage, but acknowledge the selection bias of that subset.
A later fixed-checkpoint diagnostic suite could isolate skills; it would be a
separate approved evaluation, not a silent replacement for full-game trials.

One incident may explain multiple dimensions; retain linked event IDs so it is
not presented as several independent failures. No additive primary outcome/process
score is proposed. Report disagreement and ordinal score distributions rather
than pretending a one-point difference has calibrated universal meaning.

## 3. Annotation and review procedure

1. **Keep evaluator materials out of player context.** The player gets the same
   game/tool interface and approved instruction, including the efficiency wording
   where applicable. Do not add per-model hints or change notes/history conditions.
   Fix each game's declared first interactive scene, fresh inventory/save state,
   accepted ending scope and build. Include interactive introductions consistently;
   do not give one model a later checkpoint as its full-game start.
2. **Outcome pass:** review screenshots/actions, mark first verified milestones
   and the accepted ending. Preserve cumulative decision/input indices, run IDs,
   screenshot hashes and uncertainty. Existing `lakebench.metrics` can consume
   the new outcome file format; do not overwrite old rubric identities/results.
3. **Process pass:** use predetermined opportunity rules, recording the visible
   preconditions, actions, feedback, score and justification. Do not expose the
   model/provider/cost label or the final outcome summary to the process reviewer
   when it is unnecessary for that local window. No private reasoning is needed.
4. **Adjudication:** initially have two independent reviewers label overlapping
   examples and all disputed completion claims. Measure exact agreement and
   weighted ordinal agreement; if a dimension is constant, agreement statistics
   may be undefined. Investigate discrepancies rather than averaging away errors.
5. **Coverage:** final rates need a full reviewed denominator or a predeclared
   sampling design with appropriate weights. Reviewing only flagged bad actions
   creates a biased failure rate. A sampled/flagged review is diagnostic, not an
   automatically comparable whole-run score. Never cherry-pick favorable windows.

The [annotation example](../rubrics/core-five-v1-draft/process-annotation-example.json)
is explicitly **synthetic**, with placeholder images and null hashes. It explains
the record format; it is not evidence, a gold annotation, or a paid model result.

Suggested result columns:

`model | game | repeat | validity | completion | coverage interval | review coverage |
progress AUC interval | returned decisions | executed inputs | inputs-to-ending |
six process dimensions with N/coverage | repeat/error rates | cost/liability |
timing/observation condition | rubric/protocol hashes`

Keep operationally invalid/interrupted prefixes in the development audit, not
the model leaderboard. Recover within existing authorization and preserve the
full accounting. Genuine valid-game early failures, including false completion
claims, remain reportable. Aggregate over a fixed set of games and repeats;
do not pool correlated milestone events as independent trials for confidence
intervals. Repetition counts and spending limits still require an approved plan.

## 4. Validation and freeze gates

**Available now:** five completed-reference audits, the existing outcome scorer,
five candidate outcome rubrics, shared process anchors and an annotation example.
**Not established yet:** per-milestone semantic validation, adjudicated process
examples, reviewer reliability, final budgets, or final comparison readiness.

1. Annotate each candidate's positive evidence in the existing reference, plus
   a nearby negative/partial state. Check alternate paths, duplicate criteria,
   optional branches and meaningful granularity. Do not replay entire games just
   to recreate counts. Raw Theatre/Seasons frames are not in this checkout; their
   published audits establish endings/counts, not all intermediate criteria.
   Obtain their private traces or a provenance-checked event annotation manifest.
2. Use selected existing guided mistakes and the reviewed exploratory Qwen/Arles
   trajectory to test process-label definitions. Guided runs are reviewer
   calibration material, not fair baseline model scores. New scoring of C1 must
   be separately versioned and must not silently replace its historical result.
3. Validate modality and timing at the actual troublesome scenes. In particular,
   Mill's moving duck/crane and Theatre's performance cues remain checks even
   though references finished. A walkthrough-assisted completion does not prove
   every clue is observable to a blind screenshot-only player. Fix observation
   cadence, input durations/settling, audio policy, hardware and any pause policy
   equally across compared models; do not silently change a live paid condition.
4. Resolve reviewer disagreements, audit false positives/negatives and document
   coverage. Set agreement/acceptance targets before the held-out reviewer check;
   do not choose thresholds afterward merely to pass.
5. Only then version/freeze rubric content, examples, protocol and per-game
   budget rationale. Use approved cheaper-model calibration to test the setup,
   then final model comparisons under the agreed frozen settings. This draft
   does not itself authorize calibration, judge API calls, or expensive models.

Completed reference audits and candidate rubrics serve different purposes.
Passing JSON/schema tests proves structural compatibility, **not** semantic
correctness, accessibility, or a valid action budget. Outcome scoring is already
implemented. The later [hybrid LLM-judge implementation](llm-judge-plan-v1.md)
adds evidence packing, structured judge verdicts, diagnostic aggregation and
approval-gated external API execution. Its sampled retrospective pilot does not
complete semantic validation or make the process labels final benchmark scores.

Offline checks for this draft: **7 rubric-contract tests and 13 existing metric
tests passed**. These are structural/scorer checks, not new gameplay or model
trials, and do not close the semantic validation gates above.

## Evidence and background

- [Existing metric semantics](../METRICS.md) and [measured references](reference-step-counts.md).
- [Theatre/Seasons completion and assistance disclosures](theatre-seasons-completions-2026-10-14.md).
- Game-specific source URLs are retained in the candidate rubric files where
  new walkthrough cross-checks were needed. A walkthrough is a candidate-criteria
  source, not a substitute for verification in our pinned build.
- OSWorld (arXiv:2404.07972) is relevant background for execution-based task
  evaluation. Our proposed process dimensions/weights are a LakeBench design,
  not a claim that that paper validates these rubrics.
