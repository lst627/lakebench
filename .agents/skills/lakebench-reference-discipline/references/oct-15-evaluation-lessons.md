# LakeBench evaluation lessons — October 15, 2026

This is a dated incident record, not the current run queue, a financial approval,
or an instruction to repeat these experiments. Read the latest handoff and owner
directions before acting. The October 12 reference/recovery lessons remain valid.

## 1. Length and comparability are different gates

The owner wanted full 1,000-step trajectories and asked why old runs were not
being reused. Two opposite mistakes were possible: rejecting every old run,
or accepting any 1,000-step run into one controlled comparison.

The actual audit found:

| Checked older evidence | Important comparison with C2 | Appropriate use |
| --- | --- | --- |
| DeepSeek V4.1 Flash, Lake/Arles v3, 1,000 cumulative decisions each | Efficiency instruction off; visible used/remaining counters absent. C2 has both. | Rescore for development or a separate prompt-condition analysis, not as matched counterparts to current Qwen runs. |
| Qwen3.8-27B, C1 Arles, 167 decisions | Identical actual system prompt and matching checked model/provider, reasoning, memory/action settings, browser and SWF. Different time/cost guards did not bind. | Potential compatible historical replication with provenance disclosed, but not eligible for the owner's 1,000-step-only main set. |
| Older 83-decision Qwen Lake trace | Qwen3.8-Flash, not Qwen3.8-27B; different routing/reasoning condition. | Keep the variant separate. Do not use it to fill a Qwen3.8-27B cell. |

The older Qwen/Arles run stopped on its own completion claim after roughly
41 minutes and $0.19, below its seven-hour/$3 guards. A lower unused guard is
not evidence of a different observed stopping cause. Its early false-completion
outcome still matters; do not discard it merely to improve a reported score.

**Owner's final clarification:** full length does not make unlike settings
comparable. Require both full requested length and matched gameplay conditions
for the main comparison. Leave a cell pending rather than fill it with a
different-condition historical trace. Keep repeats separately identified; never
select the best outcome after seeing the scores.

Audit actual request text and metadata, not just experiment names. Prompt
hashes, visible state fields, exact model IDs, requested/returned identity,
provider pins, history/memory settings, crop, browser version, SWF hashes and
terminal evidence were useful checks. Identical requested reasoning labels
do not establish identical internal compute across different models.

## 2. A budget-complete trace may contain fewer executed inputs

In one checked snapshot, DeepSeek/Lake had 337 decisions and 319 inputs:
18 returned drag commands lacked destination coordinates. DeepSeek/Arles had
268 decisions and 255 inputs: 11 incomplete drags, one coordinate-free click
and one key action without a key. Qwen/Arles had one out-of-bounds click.
These were rejected commands, not missing logs or infrastructure downtime.

Under the approved C2 contract, such returned attempts consume the decision
budget and receive corrective feedback. A valid but ineffective click counts
as an executed input. HTTP requests rejected before a model decision returns
belong to transport/accounting records, not fabricated gameplay decisions.

The owner used “actions” and “steps” in discussion. Always expose both counters
and state the selection unit. If exactly 1,000 executed inputs are required,
do not substitute a 1,000-decision trace with rejected commands. Do not extend
an exhausted episode or genuine early stop merely to make the counts line up.

## 3. Reuse data when changing the judge, not the experiment

A new outcome/process rubric can often be applied to saved screenshots and
actions. It does not automatically require new player calls. Conversely, a new
state-based outcome oracle cannot retroactively create hidden-state observations
that were never recorded; those criteria remain unknown when images are insufficient.

Use one authoritative rubric document. Changing which trajectories are selected
does not create another rubric. The early 95-decision process pilot was not a
full evaluation of 2,167 decisions, even though 4,334 image hashes were checked.
Integrity, semantic scoring and independent adjudication are different deliverables.

For cross-benchmark difficulty claims, compare the same model–harness setup on
both game sets. A user mentioning a harness as an example does not authorize
adopting it or changing running trials. Longer guided routes, semantic-action
counts and failed agents' budgets are not interchangeable solution-length measures.

## 4. Do not confuse step limits with money or planning time

The owner clarified that “budget” meant steps, later chose 1,000 decision turns,
and separately authorized four runs at no more than $100 each. That was not
unlimited spending and did not authorize additional games, repetitions or judges.

An earlier C1 $20 campaign allocation was not a perpetual cap for all future
work and was not fresh money available for reuse. Its stale Cluster ledger was a
real uncertainty for that allocation, not an unavoidable blocker once the owner
explicitly authorized a separate allocation. Preserve old liabilities rather
than resetting them or conflating the independent judge budget with player runs.

Read limits from current approval. Do not hard-code the historical dollar
amounts or 1,000-step choice as defaults for every future experiment. Assistant
planning timers are not owner-imposed finishing deadlines or approval gates.

## 5. Pause and resume are evidence-preserving operations

On the owner's afternoon pause, DeepSeek/Lake had already exhausted 1,000
decisions. The other cells stopped at Qwen/Lake 696, DeepSeek/Arles 567 and
Qwen/Arles 519. All workers were queried live, terminal files were saved, and
checkpoint counters matched the action and response logs. That did not yet
prove that browser storage could reproduce the game scene.

Actual restoration later required different view corrections:
- Qwen/Lake's save kept the inventory but reopened a different room view.
- Qwen/Arles needed its recorded inventory scroll offset restored.
- DeepSeek/Arles needed the portrait close-up and fragment stacking restored
  with an already-recorded source click; no new puzzle solution was supplied.

Compare the real restored frame, inventory and observable progress against the
source before any model call. Keep restoration controls in separate logs. Prefer
the usable saved state over replaying hundreds of inputs, but do not claim
generic or hidden-state-perfect fidelity from these successful visual checks.

The resumed requests were checked for original history, notes, system prompt,
used/remaining counters, active play time and ledger costs. Carry the same
1,000-turn/$100 allowance across segments; there is no new allowance per restart.
When reading costs, use the ledger's conservative integer units rather than
demand exact equality with a floating-point display sum.

Assess recovery readiness before long runs and planned shutdowns. A durable
local service, tmux or saved status file does not make a powered-off host run,
and an operator-gated scene check is not unattended recovery. A pause remains
effective until the owner resumes; budget-exhausted cells stay terminal.

## 6. Provider errors are not model failures or permission to change settings

DeepSeek/Arles resumed, returned additional decisions, and encountered repeated
upstream HTTP 429 errors. Bounded retries and a same-provider continuation were
attempted. Two Qwen continuations kept running. The missing DeepSeek result
could not honestly be called complete or silently filled by an older prompt condition.

Retain every request attempt and charge reservation. The recovery-only C2
overlay admitted known, terminal HTTP 429 rejections while preserving their
full conservative holds inside the original pool. It did not release funds or
declare those requests free. That narrow rule does not apply automatically to
timeouts, live in-flight requests, unpriced returned responses or other errors.

Verify source-process termination, finalize only the matching terminal recovery
claim, seal its artifacts, and preserve the whole ancestry before retrying.
Do not switch provider/precision, reset a shared retry allowance, or start a
fresh independent episode to get around a failure. If the pinned route remains
unavailable under the approved policy, state the operational blocker and the
attempts made. Never describe a stopped worker as merely “waiting” or promise
an automatic future retry without an actual configured mechanism.

## 7. Reporting and publication must reflect actual state

Use live worker/scheduler checks plus fresh artifacts. Starting a service,
passing a fixture, preparing a manifest or writing a plan is not evidence of
successful model execution. Record which stage actually completed.

ETAs should use observed rates and distinguish collecting 1,000 decisions from
solving the game and completing its scoring. Do not make a finishing guarantee
or convert an estimate into a hidden timeout.

Fetch remote work before replacing local evidence or publishing. Preserve
other operators' completed references and frozen implementations. Publish only
reviewed source/docs and allowed aggregates, not private traces, saved browser
state, game media, requests/reasoning or credentials. The literature review was
explicitly made local-only; publishing benchmark progress did not override that.
