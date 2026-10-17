# LakeBench handoff

Updated **October 16, 2026, 19:21 PDT** (America/Vancouver). Observations below
are dated; verify live scheduler state before calling a job active or stopped.
See the [judging report](reports/lake-c2-judging-2026-10-16.md) and
[aggregate](reports/lake-c2-judging-2026-10-16.json).

## Current priority: matched FlashAdventure pilot on Cluster

The owner requested continuing the comparator plan. Four primary episodes now
use the same C2 players/settings on two official FlashAdventure room-escape tasks.
Each original episode has **1,000 returned decisions and at most $100**, including
retries and held liabilities. No additional paid judging is included.

| Player | Game | Cluster job | Decisions / inputs at 19:21 PDT |
| --- | --- | --- | ---: |
| DeepSeek V4.1 Flash | Computer Office Escape | 41933976 | 45 / 43 |
| Qwen3.8-27B | Computer Office Escape | 41933978 | 27 / 27 |
| DeepSeek V4.1 Flash | Geometric Room Escape | 41933977 | 4 / 4 |
| Qwen3.8-27B | Geometric Room Escape | 41933979 | 2 / 2 |

All four were RUNNING in live and accounting queries, with actual returned
actions, matching first-request prompt hashes, and zero used/1,000 remaining
initial counters. Fresh rooms, empty inventories and Geometric's English setting
were inspected before release. Costs were **$0.050448481 settled / $0.60 in-flight**
at the ledger read; live counters and costs are not an atomic snapshot. No ending
or comparative difficulty conclusion is established. See the
[pilot report](reports/flashadventure-pilot-2026-10-16.md), its
[aggregate](reports/flashadventure-pilot-2026-10-16.json), and the
[protocol](experiments/flashadventure-c3-pilot-1000.json).

Under `$LAKEBENCH_PROJECT_DIR`, the campaign is
`runs/flashadventure-c3-pilot-20261016/` and active source is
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
Slurm limit. Do not rerun it. The active comparator jobs are independent of the
local device, but do not promise uninterrupted completion or infer their liveness
from saved progress files.

Private server paths, under `$LAKEBENCH_PROJECT_DIR`:
- Evidence, ledger, receipts, progress and final aggregate:
  `runs/lake-c2-judge-v2-20261016/`.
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
`runs/lake-arles-c2-20261015/resumes/resume3-deepseek-arles/20261016T205551Z-8b56bb4c`.
All segment counters/checkpoints and 1,534 DeepSeek plus 2,000 Qwen Arles image
hashes were rechecked. Neither whole-game completion is established.

DeepSeek/Arles has **$0.674361250 settled + $2.60 held** from earlier rate-limit
attempts; Qwen/Arles has **$1.481636775 settled, no holds**. These player costs
are separate from judge spending. C2's original four $100 player pools are not
reset. DeepSeek/Arles is outside the owner's full-length-only main selection;
keep its genuine early terminal evidence separate, rather than replacing it with
an older different-prompt run. No new player episode is authorized by judging.

## How to proceed

1. **Monitor the four comparator jobs and receipts.** Reconcile `squeue`, `sacct`,
   terminal files, counts and each pool's liabilities. Keep genuine early stops;
   do not pad them. Infrastructure recovery requires a terminal source, verified
   matching saved scene/build and unchanged remaining decisions/cost allowance.
   Never fresh-restart an attempted cell through the pilot launcher or duplicate
   a live worker. The Lake judge is completed, not waiting for recovery.
2. **Review the completed labels and outcomes.** Report applicable opportunity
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
