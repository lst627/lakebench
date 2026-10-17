# Lake C2 full judging coverage and Arles terminal audit — October 16, 2026

## Current execution

The owner approved **$30 combined new API judging spend** for the two existing
Lake trajectories. The older $2 judge-smoke reservations are separate, remain
unresolved, and were not cleared. This allowance did not fund new gameplay or an
independent second judge. The separately authorized FlashAdventure pilot is
tracked in its [own report](flashadventure-pilot-2026-10-16.md).

At **19:18 PDT October 16**, job **41931048** was absent from the live queue and
accounting verified **COMPLETED**, elapsed 01:42:19, exit code 0:0. The final
aggregate exists and independently counted accepted packet ranges cover exactly
decisions 1–1,000 for each player without duplicate core credit. The run used one
CPU, 4 GiB and no GPU on Cluster. Do not rerun this completed pass.

| Lake trajectory | Source decisions / inputs | Judged core decisions at this snapshot |
| --- | ---: | ---: |
| DeepSeek V4.1 Flash | 1,000 / 945 | 1,000 / 1,000 |
| Qwen3.8-27B | 1,000 / 996 | 1,000 / 1,000 |

**250/250 accepted packets, 2,000/2,000 decisions.** Full coverage does not make
labels independently adjudicated or prove game completion. Accepted JSON and
evidence references have automated checks; semantic adjudication is pending.
Final new-judge accounting: **$9.76091145 settled / $0 held**, 257 requests, within
the $30 cap. Mechanical reference normalization was recorded for 248 accepted
packets. Failed/corrected calls remain charged and preserved.

## Controlled judging scope

- Same current core-five outcome criteria and six shared process dimensions in
  [RUBRICS.md](../RUBRICS.md), not another rubric.
- Gemini 3.8 Flash, low reasoning, standard Google AI Studio only; no tools or
  provider fallback. Output limit 16,384 tokens and input/output price ceilings
  of $0.75/$3.75 per million tokens. Actual usage is recorded per attempt.
- Eight scored decisions per window, two adjacent context decisions, up to six
  retrieved earlier decisions. All 250 windows are included, not sampled.
  Earlier context is evidence only; missing context remains a limitation.
- All 4,000 source before/after references were integrity-checked. The 3,716
  distinct images were losslessly converted with full decoded-pixel equality
  checks. Maximum preflight request size was 18,525,891 bytes, below the
  configured 19,000,000-byte limit. Neither resolution nor gameplay changed.
- The first two valid judgments passed schema/reference/identity/accounting
  checks before full dispatch. That is not independent semantic validation.
- Every failed response, successful correction, charge and reservation is
  retained under the same $30 ledger. Corrections are limited to two per packet
  and 270 total requests for 250 windows. Unknown/unpriced requests block further
  spending until reconciled; no blind resending or ledger reset is permitted.

## Validation recovery, not new trials

The first returned judgment cost **$0.0217485** and failed structural validation.
Subsequent checks exposed missing redundant citations and an evaluator constraint
that incorrectly rejected supplied earlier clues outside a scored action span.
The current implementation permits supplied past evidence but still rejects
future evidence, context-only scored anchors and duplicate credit.

Explicitly named input decisions can be mechanically linked to their supplied
before/after frames. A local ending observation is scoped to the core window and
can be linked to its supplied after-frames. These expansions do not change the
judge's scores, classifications, rationale, event bounds or ending observation;
original outputs and expansion metadata remain available. Unsupported judgments
still fail validation. Bounded model corrections are separately recorded.
Neither expansion nor model correction constitutes independent adjudication or
automatic whole-game completion credit.

Earlier failed jobs and isolated implementation snapshots remain preserved;
recovery did not erase costs or create a new allowance. Implementation-only
policy revisions are checked against immutable evidence/model/financial fields
and preserve every ledger attempt. Already accepted judgments are not replaced
by a later, more favorable response. Operationally interrupted prefixes are not
reported as model performance.

## Arles progress

| Player | Returned decisions | Executed inputs | Terminal state | Settled / held |
| --- | ---: | ---: | --- | ---: |
| DeepSeek V4.1 Flash | **767** | **677** | `model_no_action` | $0.674361250 / $2.60 |
| Qwen3.8-27B | **1,000** | **992** | `action_budget` | $1.481636775 / $0 |

The final DeepSeek response was marked `completed` but contained reasoning only,
with no executable action and no API error/incomplete flag. The frozen harness
therefore stopped; this was not Slurm or an HTTP 429. All counters/checkpoints
and **1,534 DeepSeek + 2,000 Qwen image hashes** were checked. No game completion
is independently established. The 233 unused DeepSeek decisions are not fabricated
or filled by restarting a genuine terminal episode. Preserve that early outcome
separately from the owner's full-length-only comparison.

## Reproduction and next work

The [Lake selection manifest](../experiments/lake-c2-comparison-v1.json) is a
selection-time snapshot. Current runtime identities and private paths are in
[HANDOFF.md](../HANDOFF.md). The [aggregate audit](lake-c2-judging-2026-10-16.json)
contains counts/accounting only, not raw images, requests, reasoning or secrets.

Next: validate outcome evidence and review process-label quality/opportunity
coverage using the completed 250-packet pass. Only then publish the paired
results, clearly marking draft rubric and adjudication status. The old historical
corpus, deferred games and final model-comparison approvals remain separate.

Verification: **82 focused offline tests passed**, covering judge contracts,
recovery/accounting preservation, metrics, rubric/document links and archived
comparison compatibility. No raw evidence or credentials are included in this
publication; the publication commit is verified separately in the task.
