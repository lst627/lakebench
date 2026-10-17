---
name: lakebench-reference-discipline
description: Select and reuse LakeBench trajectories, control evaluation conditions, collect guided references, and recover interrupted runs without losing evidence or budgets. Use for LakeBench reference, evaluation, recovery, and progress reconciliation; not unrelated coding work.
---

# LakeBench reference and evaluation discipline

Deliver a completed reference, qualified trajectory set, controlled evaluation,
or verified continuation—not merely setup, tests or reports. This skill grants
no extra spending, gameplay, scheduling or publication authority. Read the
latest HANDOFF.md and owner directions; historical notes are not the work queue.

Read the relevant incident reference:
- [October 12](references/oct-12-lessons.md): reference collection, failed restores,
  repeated restarts and invented finishing deadlines.
- [October 15](references/oct-15-evaluation-lessons.md): reuse, setting mismatches,
  counters, judging, pause/resume and provider-rate-limit recovery.

## 1. Audit reuse before another paid run

Inventory existing local and remote evidence first. Age alone neither qualifies
nor disqualifies a trajectory. Evaluate two independent gates:

- **Eligibility:** exact model variant and game/build, requested length,
  terminal status, complete ancestry, logs and image integrity.
- **Comparability:** actual prompts and efficiency instructions, visible counters,
  model/provider/precision and reasoning settings, observation/action interface,
  history/memory, output limits, budget units, retries, timing and starting state.
  Compare reuse candidates within the same model/game cell; across cells vary
  only the intended experimental factor. Config labels alone are insufficient.

A matched main table must satisfy **both** gates. A 1,000-step trace with a
changed prompt belongs in a separate group, not a replacement cell. Leave a
cell pending rather than silently mix conditions. Prefer already qualified
records over redundant runs; do not choose repeats by their scores.

Different development money/time guards do not automatically mean different
observed behavior: check whether they bound the run and disclose them. Distinguish
compatible historical replication from an exactly identical protocol.

A new rubric does not itself require new gameplay. Rescore saved evidence where
sufficient; mark missing observations unknown. For a requested full-length set,
keep genuine early successes and false-completion stops separately; do not pad,
resume or erase them. Such a selected set is not an unbiased overall success-rate
sample. Changing trajectory selection does not create another rubric.

## 2. State the counting contract

| Counter | Meaning |
| --- | --- |
| Returned decisions / attempts | Received model turns; include invalid/terminal responses when the approved protocol specifies it. |
| Executed inputs | Clicks, drags, keys and explicit waits actually sent; misses and unproductive inputs still count. |
| Transport attempts | API requests/retries and their costs; an unreturned HTTP request is not automatically a model decision. |
| Demonstrated solution length | Inputs through a verified ending, not a budget, partial trace or theoretical minimum. |

If “1,000 actions” changes which records qualify, state the interpretation before
selection. Report both counters; never call 1,000 decisions / 945 inputs a
1,000-input trace. Do not change a running counting rule or use walkthrough
paragraphs, video duration or human playtime as executed-input counts.

## 3. Bind the execution before launch

Write a short execution note covering:
- Purpose: guided reference, calibration, final comparison or recovery.
- Existing work: exact source/run IDs, live workers, terminal/pending requests,
  checkpoint agreement and newer repository evidence; no duplicate live trial.
- Start and success: accepted build, actual scene/inventory, and ending evidence.
  A model's `done` is a claim, not verified completion.
- Authority: distinguish steps, money, operational guards and planning estimates.
  Apply the latest approval's scope; an old cap is neither fresh funds nor a
  permanent restriction on a separately authorized allocation. Preserve liabilities.
- Observation contract: prompts, tools, memory, counters, input timing and limits.
  Validate the actual first request and returned response, not just flags.

For guided references, use a walkthrough and verified targets. Do not supply
solutions or evaluator criteria to blind players or solve puzzles during setup.
A self-chosen timer is not an owner deadline or a new permission gate. New
budgets should use completed reference evidence; do not override an owner's
chosen comparison budget with an unapproved heuristic.

## 4. Preserve and verify continuation

1. Reconcile live process/scheduler state and uncertain commands before retrying.
   A polling timeout, saved counter or synthetic fixture is not termination or
   proof of game-save fidelity.
2. Prefer a usable terminal save over replaying the entire route. Compare the
   actual restored scene, inventory and observable progress with source frames.
   Restore only source-backed view/selection/stacking state, not new puzzle progress.
3. If replay is necessary, verify the playable start, an early prefix and
   meaningful checkpoints. Stop on divergence. Omitting deliberation delays is
   a disclosed model-free-reference option, not an equivalent paid/timed replay.
4. Carry forward decisions, inputs, history, notes, tokens, active play time,
   costs and holds under the original allowance. Log restoration-only controls
   separately and preserve original traces, missed actions and failed attempts.
5. On owner pause, stop gracefully and verify process exit, terminal files and
   matching counts. Resume only after renewed direction and visual verification.
   Do not resume an exhausted budget or a genuine model terminal declaration.
6. For infrastructure failures, use the approved bounded retries/backoff. Preserve
   attempt records and liabilities; do not silently change provider/model/precision.
   A continuation with retained holds requires a supported policy enforcing the
   original cap—not erased holds, assumed zero charges or unresolved live requests.

Assess recovery readiness before long runs and planned shutdowns. An awake
server and an operator-gated restore are different capabilities; tmux or a user
service cannot make a powered-off local device run. If recovery is unavailable
or bounds are exhausted, state the real blocker and attempts made. Never imply
that a future retry is scheduled unless an actual mechanism is configured.

## 5. Keep evaluation claims aligned with evidence

Use current RUBRICS.md and its declared version. Score aggregation is not an
outcome detector. Validate and freeze the rubric and player protocol before
final controlled comparisons; exploratory regrading remains provisional.
Label provisional annotations, external judging and independent
adjudication accurately; unknown evidence is not failure. Keep completion,
milestone coverage and process diagnostics distinct. Equal milestone weights
are not equal difficulty. Historical scores remain archival, not substitutes
for missing current annotations.

Hash-checking every frame or sampling a few windows is not full process review.
When all decisions are requested, cover them all and report opportunity counts
and coverage. Do not infer private reasoning or originality from an action note.

Evaluate **model + harness + environment**, not a bare model. Hold model/harness
settings fixed across game sets; hold harness/games fixed across models. Harness
changes are separate experiments, not mid-run upgrades. Establish “longer” from
comparable completed references and “harder” from matched, discriminating model
performance; widespread failure or higher budget usage alone establishes neither.

## 6. Report and publish verified progress

Verify live worker/scheduler state plus fresh artifacts. Distinguish active,
stopped, operator-gated and planned work. Keep operational prefixes outside
model-result tables. Derive ETAs from measured rates with uncertainty; reaching
a step limit is not solving the game or finishing evaluation.

For authorized GitHub sync, use the real checkout, not this workspace's read-only
parent `.git` placeholder. Fetch first; preserve remote-only work and frozen
snapshots. Publish reviewed source/docs and allowed aggregates only. Exclude
credentials, browser state, game media, raw requests/reasoning, private audit
exports and caches. The literature review remains local-only unless the owner
changes that instruction. Review/check the exact outgoing files, re-fetch before
a normal push, and verify the remote commit. No force-push, erased remote work,
visibility/license change, empty sync commit or extra paid trial is implied.
