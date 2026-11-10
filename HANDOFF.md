# LakeBench handoff

Updated **November 9, 2026 — per-milestone outcome judge, four-model outcome table**
(America/Vancouver). `lakebench/outcome_judge.py` is a deterministic judge that
decides each milestone from the game's own printed labels (OCR of the label band)
and, for visual state changes, validated pixel regions, over hash-verified
after-frames. Per-game specs are `rubrics/core-five-v1-draft/outcome-judge-<game>.json`,
and `MILESTONES.md` lists every milestone with its criterion, signal and detector
status. Coverage: The Lake **15 of 15** milestones detected, Arles **14 of 16**
(two print text that is not unique to the object and are reported `unsupported`,
not zero).

Current four-model results (one 1,000-action run per cell; no model completed
either game): DeepSeek V4.1 Flash 0/15 Lake, 2/16 Arles; Qwen3.8-27B 0/15, 1/16;
GPT-6 Astra **7/15**, 2/16; Claude Opus 5.5 **8/15**, 2/16. The five P0+ Qwen
harness cells on The Lake all reach 0 of 15. Full tables, per-model run IDs and
step-log verification: `reports/outcome-judge/four-model-outcome-2026-11-09.md`
(post-format: `four-model-post-format-2026-11-09.md`). Process scores are unchanged
(reused from the LLM judge), and outcome counts supersede the earlier
annotation-based figures (Astra 6→7, Opus 6→8). Still not independently adjudicated.

Updated **October 27, 2026 — first rule-based outcome detector implemented**
(America/Vancouver). `lakebench/outcome_detectors.py` adds the missing rule-based
layer: it reads a trajectory, re-verifies every frame against its recorded
SHA-256, and emits `compute_metrics`-ready annotations from pixels. A validated
whole-game ending detector now exists for *Cube Escape: The Lake*
(`rubrics/core-five-v1-draft/outcome-detector-the-lake.json`). It matches the
ending panel's unique social/app icon row and separates the accepted reference
ending (distance 0.000) from **2,143** negative and look-alike frames (minimum
distance 0.396 vs a 0.2 threshold). It reproduces the reference ending as
`verified` at action 206 and returns `not_achieved` on both full model Lake
episodes (1,000 and 696 decisions) — zero false positives. A whole-frame feature
was tried first and wrongly accepted the dark "I found abandoned cabin at Rusty
Lake" intro title card; the region scope exists to reject it. Validation:
[report](reports/outcome-detector-the-lake-ending-2026-10-27.md) and
[aggregate](reports/outcome-detector-the-lake-ending-2026-10-27.json). 15 offline
tests pass. This is one ending detector, not a scored game: milestone detectors
and the other games' endings remain unimplemented, the template file is
game-derived and excluded from the published release, and there is no
independent adjudication. Next: milestone/ending detectors for the other core
games, reusing the existing labelled frames without new gameplay.

Updated **October 27, 2026 — diagnostic pilot outcomes reviewed offline** (America/Vancouver). The 30 collected checkpoint episodes were validated offline with no API calls: zero before/after hash failures, zero detector disagreements, **11 terminal `done` claims unsupported** by a recomputed success, and **one** local success (DeepSeek, Office, reminder r2, 46 decisions). See the [review](reports/diagnostic32-outcome-review-2026-10-27.md) and [aggregate](reports/diagnostic32-outcome-review-2026-10-27.json). No ranking is established; independent adjudication of the one positive and the claims remains the next step. Earlier October 20 observations below are dated; verify live scheduler state before calling a job active or stopped.

Updated **October 20, 2026 — all 18 pending grouping cases reviewed in v2** (America/Vancouver). Observations below
are dated; verify live scheduler state before calling a job active or stopped.
See the [judging report](reports/lake-c2-judging-2026-10-16.md) and
[aggregate](reports/lake-c2-judging-2026-10-16.json).

## Current priority: evidence-linked offline evaluation, no new API calls

After the saved-evidence inspection, the owner explicitly approved implementing
the proposed correction pipeline using the existing rubric, preserving originals
and retaining unsupported cases as unknown. This is now implemented and run:
`python3 -m lakebench.judge_corrections`. Do not treat the earlier method-selection
discussion as an outstanding approval gate for this already approved offline work.

Read the [current v2 report](reports/lake-c2-corrections-v2-2026-10-20.md),
[aggregate](reports/lake-c2-corrections-v2-2026-10-20.json) and
[versioned corrections](reports/evaluations/lake-c2-offline-v2/corrections.json).
The owner explicitly authorized resolving the 18 remaining cases. All now have
dispositions: **14 task-level splits, 2 supported group assignments and 2
withdrawals as unobservable**. The splits have **34 scored, 18 unobservable and
2 no-opportunity segments**. No retained scored event has an unassigned group;
the five formerly grouping-blocked cells now have provisional numbers. Qwen clue
integration remains not scorable, not zero; DeepSeek's clue score still has only
two opportunities. This is not a validated overall ability ranking.

V2 preserves all 238 v1 amendments verbatim and appends 18, for **256 parent-event
amendments and 965 retained scored opportunities**. The original 250 records,
v1 files, trajectories, outcomes and ledgers remain unchanged. The rubric and
equal-puzzle formula did not change. V2 is an annotation/schema version, not a
new rubric. Task partitions preserve the parent core span exactly once and never
credit earlier context twice. Unknown subsegments remain explicitly reported.

**77 judge-related tests plus 4 documentation tests pass.** The extended code
reproduces v1 byte-for-byte and repeats v2 identically. New external model API
calls/cost are **0 / $0**. Private derived reports and review sheets are under
`judging/lake-offline-review-20261020/`; the latest paired-frame inspection is in
`remaining18/` (17 packets, 136 core decisions, 272 verified before/after refs).
This remains targeted, non-blinded assistant review, not independent full-frame
semantic adjudication of every decision.

**Next:** broaden semantic and annotation-granularity validation before final
comparison claims. Do not repeat the completed 18-case review or call it pending.
Further amendments need explicit new provenance; no silent replacement of v1/v2.
No new paid judge or resumed gameplay is authorized, and completed judges and
sealed game episodes must not be rerun.

## Diagnostic outcomes — offline review completed October 27

The 30 collected checkpoint episodes now have an offline outcome review (`python3 runs/diagnostic-32-v1-20261018/review32.py`), with no player or judge API call. Zero before/after hash failures and zero detector disagreements; the frozen detector reproduces **one** local success (DeepSeek, Office, reminder r2, 46 decisions, first success at decision 45) and shows **all 11 terminal `done` claims unsupported**. Every condition's intervention was present in its first request. Review script SHA-256 `b222f17b9a4f5695e9a7d2380921ae4eec9f1cf20ad0d6df50ca294dc1617827`. Read the [review](reports/diagnostic32-outcome-review-2026-10-27.md) and [aggregate](reports/diagnostic32-outcome-review-2026-10-27.json). This is targeted, non-blinded assistant review, not independent adjudication and not a ranking. A targeted adjudication pass then corroborated the one success (the player's hit frame is byte-identical to the accepted Office reference ending, which also calibrates the detector) and confirmed all 11 `done` claims unsupported well beyond tolerance; it also flagged a stale `reference-evidence/*/reference-end.png` pair as a labelling hazard. See the [adjudication](reports/diagnostic32-adjudication-2026-10-27.md) and [aggregate](reports/diagnostic32-adjudication-2026-10-27.json). Next: independent (non-assistant) adjudication of the one positive and the shared process review. Do not restart any sealed episode or launch a paid judge without new authorization.

## Diagnostic retry — latest reconciliation and historical snapshots

**Update on return, 12:17 PDT October 20:** the seven-task retry wave has terminal
Slurm accounting; its last worker ended at **01:59:27 PDT**. **30/32 terminal
trajectories** are collected, with **2,461 decisions / 2,349 inputs**. The two
remaining slots, DeepSeek/Lake reminder r1 and subgoal r2, exhausted their bounded
setup attempts. All 30 terminal count/image checks and all 25 pre-wave summary
hashes pass. Costs are **$3.323774643 settled / $0 in flight / $0 unresolved**.
No new retry or inference job was launched. Read the
[retry reconciliation](reports/diagnostic32-retry-final-2026-10-20.md) and
[aggregate](reports/diagnostic32-retry-final-2026-10-20.json). The paragraphs below
retain their earlier dated snapshots; do not present those workers as current.

The owner requested **retry** on October 19. Cluster array **42066818** was submitted
at 23:58:46 PDT for exactly the seven previously unused Lake slots. At **01:02 PDT
October 20**, **27/32 terminal trajectories** were collected, three model episodes
were running, one task was queued, and one slot had exhausted setup attempts with
zero API calls. The full campaign had **2,337 decisions / 2,226 inputs**, including
active prefixes. The retry contributed **229/226**. New terminals are Qwen/Lake
baseline r1 (**36/35**) and DeepSeek/Lake execution r1 (**20/18**), both unverified
completion claims, not accepted successes. Do not restart either terminal.

Read today's [daily report](reports/daily-progress-2026-10-20.md) and
[aggregate](reports/daily-progress-2026-10-20.json) for the full condition matrix,
fresh accounting, process opportunities and next actions. At the live snapshot,
Qwen baseline r2 was **84/84**, execution r2 **73/73**, and execution r1 **16/16**;
DeepSeek subgoal r2 was queued. All 27 terminal counter/image-hash checks passed
at 01:03. The one prior assistant-reviewed Office local success remains the only
confirmed positive; it is not independent adjudication or a full-game win.

Read the [retry report](reports/diagnostic32-retry-2026-10-20.md) and
[aggregate](reports/diagnostic32-retry-2026-10-20.json). The private authorization
is `seven-slot-retry-20261019.json` in the existing campaign; its claims/statuses
are under `retry-waves/seven-slot-retry-20261019/`. The controller permits at most
three new zero-request setup attempts per approved slot, preserves every earlier
prefix, and refuses a fresh restart after any API request. A returned genuine
terminal is not retried. All 25 earlier terminal-summary hashes were rechecked
and remain unchanged. No funds, counters, model settings or thresholds were reset.

Two fresh model-free checkpoint replays (job **42066501**) passed the original
gate immediately; passive sampling did not change their scores. No settling
modification or relaxed matcher was deployed. The retry controller passed nine
offline tests and uses the existing frozen player and loading-readiness overlay.

At the snapshot: **$0.398793329** newly settled for the retry, **$3.113603193** total
pilot settled, **$0.60** reserved in flight and **$0** unresolved, under the same
guard. These are not final costs. Array throttling starts queued work automatically
when workers finish; local shutdown does not stop these submitted server jobs.

**Immediate next action:** verify live queue/ledger and the four active or queued
slots; review newly terminal evidence when available. DeepSeek/Lake reminder r1
still needs targeted setup investigation after exhausting this wave's attempts.
It has no model result or API liability. Do not duplicate live assignments or
restart any of the 27 terminal episodes. No additional blind setup retry is
scheduled. Further startup repair must preserve
accepted state and player conditions; no new funding permission is needed merely
to inspect or repair the already approved scope.

## October 19 collection reconciliation (before this retry)

**25 of 32 terminal diagnostic trajectories were collected; seven Lake slots were
uncollected and no pilot jobs were running at this dated check.** Live queue, Slurm accounting,
trajectory journals and the original ledger were checked on October 19 at
17:13–17:19 PDT. The last worker ended **October 18 at 15:41:36 PDT**. Access is
restored; the [01:00 report](reports/daily-progress-2026-10-19.md) remains an
accurate record of its earlier access gap, not current status.

Read the [current progress report](reports/diagnostic32-progress-2026-10-19.md)
and [aggregate](reports/diagnostic32-progress-2026-10-19.json). The collected
records contain **2,108 decisions / 2,000 executed inputs**: 16 decision-budget
terminals, eight unverified model `done` claims, and one local success. All 25
counter reconciliations and terminal-image hashes passed; full-frame/semantic
review is not implied. Do not resume genuine terminals or pad exhausted budgets.

**DeepSeek + reminder, Office repetition 2** visibly opened the pattern box at
46 decisions / 46 inputs. Its terminal image matches the accepted reference
ending hash. This is assistant-reviewed local-task success, not independent
adjudication or a full-game win. Other detector-negative/claimed-ending evidence
still needs review; the incomplete two-repetition matrix supports no ranking.

The seven pending slots are DeepSeek/Lake reminder r1, execution r1 and subgoal r2;
Qwen/Lake baseline r1/r2 and execution r1/r2. Each exhausted three preserved setup
attempts with **zero API calls**. Across these 21 attempts: 12 checkpoint
view/inventory rejections, five missing accepted-SWF checks and four page timeouts.
These are setup/validation failures, not model failures or Slurm wall-time kills.
Their missing current trial directories reflect archived failed setup attempts,
not unsubmitted jobs. Inspect `precall-setups/` as well as current trial folders.

**Next action:** inspect those failed setup frames and loading evidence, validate
a repair preserving the accepted state and player conditions, and collect only
those seven unused assignments under the original protocol and pools. Do not
weaken frozen checks, erase attempts, repeat the 25 terminal model episodes or
invent a new owner-funding gate for the existing scope. No relaunch was performed
by this status check. After collection, finish local-outcome adjudication and the
separate shared-process evaluation plan.

**Pilot cost:** $2.714809864 settled; $0 in flight; $0 unresolved. All 2,108 requests
are settled within the separate $40 implementation guard. Older campaign holds
remain separate and were not cleared.

## Frozen protocol and evidence

Campaign: `$LAKEBENCH_PROJECT_DIR/runs/diagnostic-32-v1-20261018`.
Player source: `validation/diagnostic32-20261018-r2`. Base protocol SHA256:
`62eb9972ccc9c0c2d349b3b9555824207fc3b88ca869afc9ea7b0f3e4ea12a0c`.
Read `protocol.json`, `approval.json`, `ledger.sqlite`, `jobs.tsv`, `trials/`,
`first-request-review.json`, `precall-setups/`, `precall-retries.jsonl` and the
separate `setup-readiness-amendment.json`. Preserve all frozen versions and costs.

The [protocol](reports/diagnostic32-protocol-2026-10-18.md) has two checkpoints,
two exact models/providers, four conditions and two repetitions, with **100
returned decisions per local episode**. Accepted assisted suffixes are Office 8
inputs and Lake 17, not full-game minima. The four-condition first-request audit
passed before dispatch; the audit gate is released. The setup-only readiness
overlay changed page loading before unchanged controls, not player prompts,
limits, success detectors or funds. The [launch snapshot](reports/diagnostic32-launch-2026-10-18.json)
preserves the earlier running/queued state; never use it as current liveness.

## Latest result: provisional matched outcome comparison

The outcome/trace-diagnostic pass now covers **all eight assigned episodes**:
7,726 returned decisions, 7,498 executed inputs, and **15,452 verified image-hash
references**. The assistant reviewed 798 scene representatives, direct support
frames, terminal states and all exact FlashAdventure inventory variants. This
is not independent adjudication, a validated automatic ending detector, or
frame-by-frame semantic process scoring.

The provisional completion assessment is **0/4 for LakeBench and 0/4 for
FlashAdventure**, retaining both genuine early no-action stops. This pilot
therefore **does not establish a harder/easier ordering or longer solution
lengths**. Game-specific progress: Lake 0 confirmed/1 unresolved of 15 per model;
Arles 2/16 per model; Office 0/4 per model; Geometric 0/5 DeepSeek and 1/5 Qwen.
Do not compare or average these native progress fractions across games.

Read the [comparison report](reports/cross-benchmark-pilot-2026-10-17.md),
[aggregate](reports/cross-benchmark-pilot-2026-10-17.json), and
[review annotations](reports/evaluations/cross-benchmark-v1/reviews.json).
The Qwen/Lake shrimp-processing suggestion at decision 430 was rejected as an
insect interaction; its original judge packet and process scores are preserved.
No external model API calls or resumed player actions were made for this pass.

Remaining work is independent outcome checking, the unresolved Lake key, and
full shared-process scoring. Lake's six process aggregates remain null pending
evidence-based puzzle grouping; do not substitute mechanical error/repetition
counts for those dimensions. Private review assets/tools are in
`runs/cross-benchmark-review-v1/` in the local workspace.

## Preserved FlashAdventure collection

The owner requested continuing the comparator plan. Four primary episodes now
use the same C2 players/settings on two official FlashAdventure room-escape tasks.
Each original episode has **1,000 returned decisions and at most $100**, including
retries and held liabilities. No additional paid judging is included.

| Player | Game | Cluster job | Final decisions / inputs | Episode terminal |
| --- | --- | --- | ---: | --- |
| DeepSeek V4.1 Flash | Computer Office Escape | 41933976 | 1,000 / 983 | Decision budget |
| Qwen3.8-27B | Computer Office Escape | 41933978 | 1,000 / 1,000 | Decision budget |
| DeepSeek V4.1 Flash | Geometric Room Escape | 41933977 | 959 / 908 | `model_no_action`; sealed |
| Qwen3.8-27B | Geometric Room Escape | 41933979 | 1,000 / 997 | Decision budget |

At 17:57–17:58 PDT, all four jobs were absent from the live queue and accounting
reported COMPLETED/0:0. No workers remain active. Summary/checkpoint counters and
action/response logs agree. These are terminal collection records, not game wins.
DeepSeek Geometric's final response was `completed`, with no API error/incomplete
flag and no assistant action/message. Following the owner's instruction, **do
not continue or pad it**; preserve 41 unused decisions. The three budget-exhausted
episodes also remain closed. Costs are **$6.162473926 settled, $0 in flight and
$0.60 unresolved** in the original four pools. See the
[latest status](reports/flashadventure-status-2026-10-17.md) and
[aggregate](reports/flashadventure-status-2026-10-17.json). The
[earlier daily report](reports/daily-progress-2026-10-17.md) retains its dated
morning snapshot and full Lake scoring plan. The later comparison report adds
the provisional outcome assessment and completes Geometric image-integrity
checking. Independent semantic adjudication remains pending.

Under `$LAKEBENCH_PROJECT_DIR`, the campaign is
`ops/flashadventure-c3-pilot-20261016/` and active source is
`validation/flashadventure-c3-pilot-20261016-r2/`. Preserve `jobs-r2.tsv`,
`approval.json`, `ledger.sqlite`, `trials/`, `logs/`, and `controls/`. The initial
adapter-forwarding failure made zero API calls; its source and `precall-r1/`
ledger/approval backup are preserved. The tested fix rebound the same empty
ledger without new pools/funds. Each job uses two CPUs/8 GiB/zero GPUs and a
12-hour operational limit. This is not a gameplay stopping criterion.

All workers have passed setup. Do not send manual puzzle controls. Any necessary
launch/recovery control must run through `srun --jobid=… --overlap` on its allocated
node: shared-storage FIFOs do not send messages across nodes. Starting-state
storage export passed, but advanced save restoration is not yet validated.

## Lake judging: full coverage completed

The owner approved **$30 total new API judging spend for the two existing C2
Lake trajectories**, including validation/corrections. This is not $30 per model,
not a new player allowance, and not a second independent judge. The earlier
judge smoke's **$2 unresolved holds remain separate and unchanged**.

At **19:18 PDT**, job **41931048** was verified **COMPLETED**, exit code 0:0,
with no live allocation. All **250 packets / 2,000 core decisions** were reviewed:
exactly decisions 1–1,000 per player, without duplicate core credit. The final
aggregate exists. Accounting is **$9.76091145 settled / $0 held**, from 257 API
requests against the $30 combined allowance. Of the accepted packets, 248 used
disclosed mechanical reference normalization. Full coverage is not independent
semantic adjudication; accepted whole-run outcomes also remain pending.

The completed batch used **1 CPU, 4 GiB memory, zero GPUs** and an eight-hour
Slurm limit. Do not rerun it. The comparator jobs also stopped normally; do not infer future activity
from their saved progress files or restart a terminal episode.

Private server paths, under `$LAKEBENCH_PROJECT_DIR`:
- Evidence, ledger, receipts, progress and final aggregate:
  `judging/lake-c2-judge-v2-20261016/`.
- Active implementation: `validation/lake-judge-c2-20261016-r3/`.
- Current bound approval: `approval-41931048.json` inside that evidence directory.
- Progress: `progress.json`; accepted labels: `reviews/gemini38-flash-low-c2-lake-v1/`.
- Final aggregate: `current-report.json`; full per-model coverage was verified.

Earlier implementation snapshots and failed-response receipts are preserved.
Implementation revisions keep the **same ledger, cap, evidence and all charges**;
they do not create new funds. Already accepted judgments are not replaced by a
more favorable later response. Bounded model corrections and deterministic
reference expansion are recorded explicitly, not hidden as initial successes.

## What is being scored

Use [RUBRICS.md](RUBRICS.md), the single current `core-five-v1-draft` definition.
This run uses Gemini 3.8 Flash, low reasoning, the pinned standard Google AI Studio
route, 16,384 output tokens, no tools/fallbacks, and the same rubric for both players.
The player trajectories are unchanged.

| Lake player | Returned decisions | Executed inputs | Current use |
| --- | ---: | ---: | --- |
| DeepSeek V4.1 Flash | 1,000 | 945 | 1,000/1,000 reviewed; adjudication pending |
| Qwen3.8-27B | 1,000 | 996 | 1,000/1,000 reviewed; adjudication pending |

The [selection manifest](experiments/lake-c2-comparison-v1.json) is a **frozen
selection-time snapshot**, not current judging progress. Its actual prompts,
counters, game build and shared harness settings were checked. Its initial zero
review counts must not replace the live campaign's coverage.

All 2,000 decisions are covered by 250 non-overlapping eight-decision windows,
with two adjacent context decisions and up to six retrieved earlier decisions.
Retrieved context is not exhaustive history and earns no duplicate credit.
The 3,716 distinct images were losslessly re-encoded and every decoded pixel
checked against its source. All 250 request bodies passed the byte-limit check.
No private player reasoning, browser saves or game binaries enter the judge bundle.

The first pair passed automated schema, evidence-reference and priced-accounting
checks before the rest of the batch continued. These checks do **not** establish
semantic judge accuracy. Process labels remain provisional. Outcome suggestions
and local ending observations are not automatically accepted milestones or game
completion. Validated automatic ending/milestone detectors are still missing.
Do not publish partial-window means as full-trajectory results or an overall winner.
The October 17 audit confirms that all six dimension aggregates remain null due
to unassigned puzzle opportunities; full review coverage is not finished scoring.
A provisional outcome annotation pass is now recorded in the comparison report.
This does not resolve process grouping or establish independent semantic accuracy.
The daily report preserves the earlier opportunity counts and remaining work.

## Arles trajectories: both stopped

| Player | Decisions | Inputs | Terminal evidence |
| --- | ---: | ---: | --- |
| DeepSeek V4.1 Flash | **767** | **677** | Returned response contained reasoning but no action; `model_no_action` |
| Qwen3.8-27B | **1,000** | **992** | Decision budget reached |

DeepSeek's response status was `completed`, with no API error or incomplete flag;
this is **not a Slurm interruption or another HTTP 429 stop**. The frozen harness
stopped on the missing action. Preserve the 233 unused decisions; do not pad or
resume this genuine returned-response terminal just to manufacture 1,000 turns.
The owner explicitly confirmed on October 16: **if it said `completed`, do not
continue it**. This Arles episode must remain sealed; no diagnostic continuation
or appended decisions are authorized. This does not mean the game was completed.
The source is
`runs/arles-deepseek-v4.1-flash-767`.
All segment counters/checkpoints and 1,534 DeepSeek plus 2,000 Qwen Arles image
hashes were rechecked. Neither whole-game completion is established.

DeepSeek/Arles has **$0.674361250 settled + $2.60 held** from earlier rate-limit
attempts; Qwen/Arles has **$1.481636775 settled, no holds**. These player costs
are separate from judge spending. C2's original four $100 player pools are not
reset. DeepSeek/Arles is outside the owner's full-length-only main selection;
keep its genuine early terminal evidence separate, rather than replacing it with
an older different-prompt run. No new player episode is authorized by judging.

## How to proceed

1. **Preserve all four terminal comparator episodes.** No job is running or
   awaiting continuation. Image integrity has passed. Independently check the
   new provisional outcome annotations and continue process review. DeepSeek's
   959-decision no-action terminal is genuine and sealed, not an infrastructure
   prefix or an invitation to use the remaining budget. Keep all charges/holds.
2. **Resolve Lake puzzle grouping and review outcomes.** All 2,000 decisions
   were reviewed, but every process-dimension aggregate is still null because
   some opportunities have unassigned puzzle groups. Preserve original judgments
   and record any evidence-based adjudicated mapping separately; do not change
   the rubric formula or force an unsupported assignment. Report applicable opportunity
   counts, context limitations, correction/reference-normalization provenance,
   unknown outcomes and independent-adjudication status. Validate milestone and
   ending evidence against the existing reference; do not equate hash integrity
   or a syntactically valid LLM label with semantic truth.
3. **Keep the older corpus separate.** The historical mixed-condition 2,167
   decisions still have 95 pilot-reviewed decisions. Preserve that unfinished
   review obligation without using those scores to fill missing C2 cells.
4. **Compare matched outcomes, then expand deliberately.** For the separately
   authorized four-cell FlashAdventure pilot, check endings at common budgets
   100/250/500/1,000 and decisions/inputs to first verified ending. Keep genuine
   early failures in denominators and unresolved infrastructure prefixes out.
   Do not equate cross-game milestone percentages or claim benchmark-wide hardness
   from this pilot. LongPuzzleBench is a secondary comparator, not a launched run.
   Broader final comparisons, repetitions and Opus/gpt-astra still require agreed
   settings/scope; the Lake judge allowance does not fund them. Publish reviewed
   code/docs/aggregates only; the literature review remains local-only.

## References and access

Reuse the five assisted, unoptimized completed references: **The Lake 206,
Arles 428, The Mill 495, Theatre 617 through ending (618 total), Seasons 781**.
These are not minimum lengths. Preserve other operators' Theatre/Seasons work.
See [counting methods](reports/reference-step-counts.md).

Birthday remains deferred at **257 incomplete inputs**, with 514 checked image
hashes and its zero-new-input restoration save preserved; all counted gameplay
used 750 ms settling. Case 23 remains owner-deferred at **278 incomplete inputs**.
Do not resume either without renewed direction. Cave retains its fidelity/
provenance hold and Harvey's Box remains held out. The active core is five games.

Cluster access and a real Slurm allocation were verified on October 16; the older
blanket maintenance assumption is no longer current evidence. In the private
local workspace, use the owner's skill connector:
`.runtime/skills/cluster-compute/scripts/connect_cluster.sh`.
It is an unchanged copy of the `cluster-compute` skill's connector, uses the working
load-balanced hostname, reads `PASSWORD` and `OPTION` separately from `.env`, and
reuses its ControlMaster. Do not print credentials or repeatedly trigger Duo.

The local device's normal shutdown remains **01:00–10:00 Vancouver**. Reporting
may be delayed while it is off; the server job is independent of that schedule.
Durations beyond measured progress remain uncertain; no completion guarantee is made.
