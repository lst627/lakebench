# LakeBench handoff

Updated October 15, 2026 (America/Vancouver).

## Current progress

**Build the core protocol using the five completed games. Birthday is deferred
from the core; do not spend more effort on it without renewed owner direction.**

| Game | Recorded progress | Next action |
| --- | --- | --- |
| The Lake | Completed: **206 inputs** | Validate rubric using existing trace |
| Arles | Completed: **428 inputs** | Validate rubric using existing trace |
| The Mill | Completed: **495 inputs**; 990 image hashes verified | Reuse audited trace |
| Theatre | Completed: **617 through ending; 618 total**, including one post-ending click | Reuse other operator's [audited trace](reports/theatre-seasons-completions-2026-10-14.md) |
| Seasons | Completed: **781 inputs** | Reuse other operator's audited trace |
| Birthday | **257 inputs, incomplete; deferred** | Preserve evidence; no automatic resumption |
| Case 23 | **278 inputs, incomplete; owner-deferred** | Preserve; do not resume until requested |
| The Cave | Fidelity/provenance hold | Resolve acceptance before any scored run |

Counts are walkthrough-assisted, unoptimized routes, not minimum lengths.
Final rubrics and model budgets are not yet frozen. Harvey's Box remains held
out for audio/timing limitations. The eight-game roster remains broader
candidate scope, not a requirement that deferred games block core development.

**Canonical rubric reference:** [RUBRICS.md](RUBRICS.md) gives the dimension table,
meanings, rule-versus-LLM calculation methods and code locations. It documents
the same current version, not another rubric. The [machine-readable manifest](rubrics/core-five-v1-draft/manifest.json)
links the authoritative criteria and scoring anchors.
There are 94 candidate outcome milestones and six shared process dimensions.
They are not frozen or independently semantically validated. Preserve C1 player
conditions and accounting, but **report only the current rubric**, not prior
rubric percentages. Earlier files are archives, not active result tables.

**Current comparison:** [new-rubric results tables](reports/current-rubric-comparison-2026-10-14.md)
cover DeepSeek v4.1 Flash on Lake/Arles and Qwen3.8-27B on Arles. The paired
two-model/two-game target has **three of four eligible cells**; Qwen Lake is
not scored from an interrupted prefix. All 2,167 decisions / 4,334 image hashes
were audited. Current outcome annotations reuse criterion-relevant full-review
observations plus spot checks; four DeepSeek Arles criteria remain unknown.
Twelve process windows have in-session review, not full-run or blinded judging.
Prompt differences prohibit a controlled model ranking. No player reruns occurred.

**Latest priority: full decision coverage, not more sampled comparisons.** The
95 pilot-reviewed core decisions do not fulfill the requested evaluation of all
**2,167 recorded decisions** (1,000 + 1,000 + 167). Complete evidence-linked
process review with sufficient earlier clue/state context and no duplicated
credit. Hash auditing all frames is not the same as judging all decisions.
See the [October 15 daily plan](reports/daily-progress-2026-10-15.md).

**External smoke test needs billing reconciliation:** the owner approved a
separate $2 judge-only cap. Gemini 3.8 Flash rejected the first packet and one
diagnostic retry; there are **zero external judgments, $0 settled and $2 held**,
not $2 confirmed spending. Both request processes stopped. See the
[smoke-test handoff](reports/external-judge-smoke-2026-10-14.md) before any retry;
do not reset the cap or count these transport failures as model results.

## Preserved Birthday work

The needle is installed, but the real-time poster puzzle remains unfinished.
The reference is **146 + 111 = 257 inputs**, with **514 image hashes verified**.
Both continuation workers are stopped; no controller is running. This is a
development deferral, not a model failure or proof that the game is impossible.

Latest private save: `runs/local-birthday-guided-reference-v1-resume2/20261015T001820Z-bb95b8f7`.
It stopped normally after restoration with **zero new inputs** and 257 prior
inputs. Proposed zero-settling gameplay never began; all counted inputs used
750 ms settling. Logs, saves and unsuccessful attempts remain preserved.
See the [deferral audit](reports/birthday-reference-deferral-2026-10-14.json).
Private paths refer to the evidence workspace, not files hosted in this repo.

## How to proceed

1. **Complete full process review of the available model trajectories.** Cover
   every one of the 2,167 recorded decisions, retaining earlier evidence needed
   for state tracking and repetition. Rate applicable opportunities rather than
   forcing a score on every dimension at every click. Existing pilot labels are
   not full-run scores. Local evidence review can proceed during device-on hours
   without new external API spending; the paid route still needs reconciliation.
   Preserve and reuse all five reference traces rather than replaying them.
2. **Validate the new outcome/process drafts.** Annotate actual positive and
   negative frames for each milestone and adjudicate process opportunities.
   Check alternate paths, optional criteria and reviewer agreement. Keep
   completion/progress primary and process profiles separate; resolve timing/audio
   limits before scored comparisons. Use the hybrid judge pipeline for
   retrospective calibration, independently check its semantic labels, and
   reconcile the approved smoke test's unresolved charges before any further
   external calls. Its candidate schema adapter is offline-tested, not yet
   live-validated. Full external judging remains later work.
   Prioritize the four unresolved current Arles criteria and paired Qwen Lake
   evidence. Keep both models on the same games; do not merge Qwen variants,
   score infrastructure prefixes, or publish a partial-matrix overall ranking.
3. **Establish the controlled protocol with cheaper-model calibration**, after
   the relevant approval gates. Justify per-game budgets from measured evidence,
   not video lengths or an automatic 1,000-step assumption. Preserve C1's frozen
   settings, real failures and shared spending accounting; no new paid batch is
   authorized by this handoff.
4. **Freeze the validated settings before final model comparisons**, including
   Opus/gpt-astra only under the agreed protocol. Publish reviewed code/docs and
   aggregate results, not game assets, browser saves or raw private logs.

Work locally during device-on hours; normal shutdown is **01:00–10:00 Vancouver**.
Cluster remains under owner-reported maintenance. Do not retry Duo repeatedly or
claim remote jobs are live without current scheduler evidence. Local protocol
work does not depend on Cluster becoming available.
