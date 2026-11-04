# LakeBench documentation index

**Rule-based ending detector (October 27):** the first implemented rule-based
outcome detector ships for *Cube Escape: The Lake*. It decides whole-game
completion from frames by rule, re-verifying every recorded hash, and separates
the accepted reference ending from **2,143** negative and look-alike frames
(minimum distance 0.396 vs a 0.2 threshold). It reproduces the reference ending
as `verified` and returns `not_achieved` on both full model Lake episodes, with
zero false positives. See the [report](outcome-detector-the-lake-ending-2026-10-27.md)
and [aggregate](outcome-detector-the-lake-ending-2026-10-27.json). One ending
detector is not a scored game; milestone detectors remain unimplemented.

**Diagnostic outcome adjudication (October 27):** the one local success is corroborated (the player's hit frame is byte-identical to the accepted Office reference ending, which also calibrates the detector), and **all 11 terminal `done` claims are unsupported** well beyond tolerance. A stale `reference-evidence/*/reference-end.png` pair was flagged as a labelling hazard; it does not change any outcome. See the [adjudication](diagnostic32-adjudication-2026-10-27.md) and [aggregate](diagnostic32-adjudication-2026-10-27.json). Still not independent adjudication.

**Diagnostic outcome review (October 27):** the 30 collected checkpoint episodes were reviewed offline with no API calls. All before/after hashes verify and the frozen detector reproduces exactly; **11 terminal `done` claims are unsupported** by a recomputed success, and **one** local success stands (DeepSeek, Office, reminder r2, 46 decisions). This is not a ranking. See the [review](diagnostic32-outcome-review-2026-10-27.md) and [aggregate](diagnostic32-outcome-review-2026-10-27.json).

**Current Lake evaluation, v2 (October 20):** all 18 pending grouping cases have
recorded dispositions. Five previously withheld cells now have provisional
scores; Qwen clue integration remains not scorable. The pass retains explicit
unobservable segments and does not establish a final ranking. See the
[v2 results](lake-c2-corrections-v2-2026-10-20.md) and
[aggregate](lake-c2-corrections-v2-2026-10-20.json). No new model API calls were made.

**Earlier v1 pass (October 20):** the owner-approved offline correction
pipeline applied **238 evidence-linked changes**, preserving every original.
Unassigned events decreased from 236 to **18**; 49 unsupported ratings are
explicitly no-opportunity or unobservable. Available process scores remain
provisional, with counts and nulls shown in the
[current results](lake-c2-corrections-2026-10-20.md) and
[aggregate](lake-c2-corrections-2026-10-20.json). No new model API calls were made.
The inspection and earlier all-null aggregates below are dated evidence, not the
latest corrected state. There is no final model or benchmark-difficulty ranking.

**Return check (October 20, 12:17 PDT):** the bounded retry wave has ended with
**30/32 terminal trajectories**, 2,461 decisions / 2,349 inputs. Two zero-request
setup slots remain uncollected; no new retry was launched. Pilot cost is
$3.323774643 settled, with no in-flight or unresolved reservations. Read the
[reconciliation](diagnostic32-retry-final-2026-10-20.md) and
[aggregate](diagnostic32-retry-final-2026-10-20.json). The saved Lake inspection
remains intact; evaluation-method selection is the next step, not another rollout.

**Latest inspection (October 20, 02:13 PDT):** the targeted saved-Lake-evidence
inspection is complete, with no new API calls or score changes. A deterministic
audit validates all 250 saved verdicts; 100 group-flagged and 21 additional
clue/verification packets were visually inspected. See the
[findings](lake-evidence-inspection-2026-10-20.md) and
[aggregate](lake-evidence-inspection-2026-10-20.json). The owner elected to decide
the evaluation method afterward; this is not a completed semantic evaluation.

**Current status (October 20, 01:02 PDT):** **27/32 terminal diagnostic trajectories**
are collected; three episodes run on Cluster array **42066818**, one task is queued,
and one remains blocked by zero-call setup failures. Campaign totals are
**2,337 decisions / 2,226 inputs** including active prefixes. Both newly collected
terminals are unverified completion claims, not successes. All 27 terminal
counter/image-hash checks pass; original records, protocol and pools are intact.
See the [daily report](daily-progress-2026-10-20.md),
[aggregate](daily-progress-2026-10-20.json) and [handoff](../HANDOFF.md).
The [retry launch report](diagnostic32-retry-2026-10-20.md) retains its earlier,
dated snapshot rather than claiming current liveness.

**Before the retry (October 19, 17:19 PDT):** no pilot jobs were active. **25 of
32 terminal trajectories are collected**, with 2,108 decisions / 2,000 inputs;
seven Lake slots exhausted zero-call setup retries and remain uncollected. One
Office local success is visually confirmed for DeepSeek with reminder (46 inputs).
Pilot cost is $2.714809864 settled, with nothing in flight or unresolved.
Read the [progress report](diagnostic32-progress-2026-10-19.md),
[aggregate](diagnostic32-progress-2026-10-19.json), [protocol](diagnostic32-protocol-2026-10-18.md)
and [handoff](../HANDOFF.md). Setup failures are not model failures, and this
incomplete small matrix is not a model/condition ranking.

The [01:00 daily report](daily-progress-2026-10-19.md) records the earlier access
gap; access is now restored. The [October 18 launch snapshot](diagnostic32-launch-2026-10-18.json)
records earlier running/queued jobs, not current liveness. No genuine terminal
episode was restarted by this status check.

**Latest evaluation (October 17, evening):** the
[matched comparison](cross-benchmark-pilot-2026-10-17.md) and
[aggregate](cross-benchmark-pilot-2026-10-17.json) record a provisional outcome
assessment of **0/4 completions on each selected benchmark subset**. All 15,452
image-hash references passed. This floor effect does not establish a difficulty
ordering or longer solution lengths. Native milestone counts are within-game
diagnostics; full semantic-process scoring and independent adjudication remain
unfinished. No new external model calls were made.

**Collection status (October 17, 17:58 PDT):** all four FlashAdventure episodes
have stopped. Three reached 1,000 decisions; DeepSeek Geometric returned no action
at decision 959 with API status `completed` and remains sealed. No workers are
active and no game win is inferred. See the [latest status](flashadventure-status-2026-10-17.md),
[aggregate](flashadventure-status-2026-10-17.json) and [handoff](../HANDOFF.md).
The [morning daily report](daily-progress-2026-10-17.md) preserves its dated live
snapshot and detailed plan. Lake's full 2,000-decision review still requires
puzzle-group resolution and independent outcome adjudication; its six process
aggregates remain null. The later comparison adds provisional outcome annotations.
DeepSeek/Arles also remains owner-sealed at 767 decisions/677 inputs.

The [Lake selection manifest](../experiments/lake-c2-comparison-v1.json) preserves
the existing matched full-length pair; it is not a live progress file. Keep the
historical mixed-condition 2,167-decision corpus and its 95 pilot-reviewed decisions
separate. Earlier [daily](daily-progress-2026-10-16.md),
[launch](lake-arles-c2-launch-2026-10-15.md) and
[continuation](c2-continuation-2026-10-15.md) reports are dated evidence.

Core development now uses **The Lake, Arles, The Mill, Theatre and Seasons**,
all with completed references. Birthday is deferred at 257 partial inputs;
see its [deferral audit](birthday-reference-deferral-2026-10-14.json).
The [suggested-playtime check](game-lengths-2026-10-13.md) remains dated selection
evidence, not the current work queue. Keep Case 23 deferred at 278 partial inputs
and retain The Cave's acceptance hold. These are preserved historical states,
not additions to the current five-game public scope.

For resuming the actual benchmark-building task, start with the
[task handoff](../HANDOFF.md), including exact reference/checkpoint state and
the current operational recovery and review work.

For measured completion lengths and exactly how they are counted, see
[Guided-reference step counts](reference-step-counts.md).

For evaluation definitions, start with **[Rubrics](../RUBRICS.md)**: the single
dimension table with meanings, rule-versus-LLM calculations and code locations.
The [manifest](../rubrics/core-five-v1-draft/manifest.json) links the current
94 candidate milestones and six process definitions. Detailed design/implementation
notes explain that same rubric, not alternative scoring methods. This does not
change frozen C1 player conditions or authorize paid trials.

The [hybrid LLM-judge plan and implementation](llm-judge-plan-v1.md) now supports
audited evidence packets, LLM process labels/outcome proposals, strict validation,
diagnostic aggregation and a separately gated API judge. The separate historical
[current-rubric comparison](current-rubric-comparison-2026-10-14.md) and its
[aggregate results](current-rubric-comparison-2026-10-14.json) preserve mixed-condition
retrospective evidence, not the C2 matched full-length matrix. Do not substitute
those scores or older rubric files into current result tables.

The subsequently approved [external smoke test](external-judge-smoke-2026-10-14.md)
returned no valid judgments: two provider rejections require request-level billing
reconciliation before more spending. Its $2 unresolved holds are not model scores
or confirmed charges. The completed Lake pass used its separately approved $30
allowance and does not release those earlier liabilities.

The [October 14 Theatre/Seasons completion report](theatre-seasons-completions-2026-10-14.md)
adds Theatre (617 inputs through ending; 618 total) and Seasons (781), with
verified image hashes and assistance/recovery disclosures. There are now five
completed reference routes, including The Mill (495). Birthday is incomplete and
deferred from the core; do not resume it without renewed owner direction.

## Archived development records

These dated records preserve earlier work; their score tables are not current
benchmark results. Use the latest daily report for current collection and scoring status.

The dated [benchmark scope and reference update](benchmark-scope-2026-10-13.md)
clarifies the approved eight-game roster and records completed, unoptimized
references for The Lake (206 inputs) and Arles (428 inputs). It supersedes the
older statements that no guided reference has finished, not the frozen model
protocol, spending approvals, or historical result records.

The [October 12 progress and handoff](progress-2026-10-12.md) records the earlier C1 calibration, costs and unresolved outcomes. It is historical context, not the active rubric or results page.

Read the later [local reference/recovery reconciliation](local-reference-recovery-2026-10-12.md) alongside that snapshot. It adds the reviewed Qwen/Arles outcome, the incomplete 166-input guided-reference lineage, tested development code, and lessons-learned skill without overwriting remote-only status or frozen snapshots.

This documentation collection preserves historical files at their original snapshot paths. Later status does not retroactively change a frozen manifest, baseline, or rubric. Older documents may describe work as pending, unapproved, or unpublished when a later record supersedes that particular status. Use the progress report and the separate C1 approval/smoke records to interpret those labels.

## Current calibration and approval evidence

| Document | Purpose |
| --- | --- |
| [Progress and handoff](progress-2026-10-12.md) | Current consolidated status, exact matrix, costs, unresolved trials, and next steps |
| [C1 frozen manifest](../validation/c1-approved-primary-v1/experiments/calibration-c1-proposal.json) | Exact two-model, three-game development settings and $20 cap |
| [C1 development narrative](../validation/c1-approved-primary-v1/experiments/calibration-c1-proposal.md) | Protocol rationale and recorded offline test history |
| [Recorded C1 approval](development-audit/calibration-c1-approval.json) | Existing approval scope and frozen manifest digest; not new authorization |
| [Recorded smoke review](development-audit/calibration-c1-smoke-review.json) | Reviewed 25-decision smoke pass; permits the approved cheap-model cells only |
| [C1 accounting snapshot](development-audit/calibration-c1-accounting-snapshot.json) | Settled/held costs and recovery-claim count, extracted read-only from the existing ledger |
| [C1 run-status snapshot](development-audit/calibration-c1-run-status.json) | Preserved summary/progress records; missing final summaries remain explicit |
| [Primary launch plan](../validation/c1-approved-primary-v1/experiments/calibration-c1-primary-jobs.json) | Historical primary-job plan, not live scheduler status |
| [Compute strategy](../validation/c1-approved-primary-v1/experiments/compute-strategy.md) | Recorded Cluster execution strategy |
| [Recovery status](recovery-status-2026-10-12.md) | Fixture evidence, paid-recovery gaps, and source-snapshot locations |

The manifest's original awaiting-approval fields remain unchanged to preserve its hash. The separate recorded approval and smoke review establish C1's later status. Neither releases Opus/gpt-astra or approves a final comparison. Historical launch/status plans may precede the observed trajectories in the progress report.

## Games, rubrics, and protocol history

| Document | Purpose |
| --- | --- |
| [Approved game roster](../validation/c1-approved-primary-v1/experiments/approved-game-roster.json) | Eight-game selection and validation limits; not an eight-game spending authorization |
| [Model-free controls](../validation/c1-approved-primary-v1/experiments/v4-control-validation.md) | Recorded start/input checks, failures, and follow-up checks |
| [Rubric review](../validation/c1-approved-primary-v1/reports/v4-rubric-review.md) | Completion, progress, efficiency definitions, and draft rubric limits |
| [Case 23 review](../validation/c1-approved-primary-v1/reports/case-23-rubric-review.md) | Milestone sources and unresolved timed-finale checks |
| [Cave environment review](../validation/c1-approved-primary-v1/reports/cave-environment-review.md) | Rendering/provenance investigation and held acceptance |
| [Rubric definitions](../validation/c1-approved-primary-v1/rubrics/) | Pilot and draft evaluator-only definitions; do not put them into player requests |
| [Later v4 draft](../validation/c1-approved-primary-v1/experiments/efficiency-v4-draft.md) | Historical protocol-development narrative, including the unapproved $220 proposal |
| [Earlier top-level v4 draft](../experiments/efficiency-v4-draft.md) | Earlier source-tree state retained for provenance |
| [Protocol v2](../PROTOCOL_V2.md) and [protocol v3](../PROTOCOL_V3.md) | Older trial conditions; not interchangeable with C1 |

## Historical results and reproducibility

- [Results scope](../validation/c1-approved-primary-v1/RESULTS.md): no final controlled comparison is established.
- [Historical report collection](../validation/c1-approved-primary-v1/reports/): reviewed pilot result tables, infrastructure dispositions, historical Arles recovery, budget calibration, and control comparisons.
- [Historical scoring records](../validation/c1-approved-primary-v1/reports/evaluations/README.md): annotations, audit JSON, and metrics kept separate from C1 outcomes.
- [Later Cluster notes](../validation/c1-approved-primary-v1/CLUSTER.md), [metric definitions](../validation/c1-approved-primary-v1/METRICS.md), [validation notes](../validation/c1-approved-primary-v1/VALIDATION.md), and [runtime requirements](../validation/c1-approved-primary-v1/requirements.txt): recorded documentation for that snapshot, not a claim that the top-level code implements every described feature.
- [Publication procedure](../PUBLISHING.md): source/evidence exclusions and release checks. The user subsequently selected and authorized the private `lst627/lakebench` destination; that does not authorize model spending or publication of raw media.

The full documentation sets from `signal-fixture-v1`, `journal-crash-v1`, `c1-approved-smoke-v1`, and `c1-approved-primary-v1` are preserved under `validation/`. The [documentation manifest](documentation-manifest.json) lists exact included files and hashes.

## What this documentation update does not contain

Raw runs, screenshots/videos, browser state, private runtime files, credentials, session logs, copyrighted game binaries, and the SQLite spending database are excluded. The approval/smoke records and compact numerical accounting/run summaries are included as supporting documents; they do not replace the underlying evidence or provider invoices.

Some historical references point to private evidence or files absent from this workspace, notably `runs/protocol-v4-preflight/`. They are preserved as references, not claimed to exist in GitHub. This documentation update also does not import the newer Python or shell implementation from validation snapshots. Reconcile and test those sources separately before running commands described by newer documents. The currently uploaded runner must not be mistaken for a complete recovery implementation.
