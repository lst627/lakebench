# The Lake: offline process corrections — October 20, 2026

The owner approved a scripted, evidence-linked correction pipeline using the
**existing rubric and no new API calls**. The pipeline is implemented and the
first correction set has been applied to a derived report. Original judgments,
trajectories, outcomes and ledgers remain unchanged.

**These are provisional process diagnostics, not an independently adjudicated
model ranking.** Source packet coverage is complete, but the additional semantic
review is targeted. Some scores remain deliberately withheld.

## Current process results

Scores use the unchanged formula: average 0–4 opportunities within each scored
puzzle/UI-subtask group, average groups equally, then multiply by 25. They are
conditional on the opportunities reached and retained, not overall game ability.

| Current dimension | DeepSeek V4.1 Flash | Opportunities / groups | Qwen3.8-27B | Opportunities / groups |
| --- | ---: | ---: | ---: | ---: |
| Interface control | Withheld | 125 / 7; 9 unassigned | Withheld | 119 / 5; 5 unassigned |
| State tracking | 45.5 | 119 / 6 | 59.8 | 103 / 8 |
| Clue integration / observable insight | 62.5 | **2 / 2** | Not scorable | **0 / 0** |
| Exploration / planning | Withheld | 121 / 6; 1 unassigned | Withheld | 123 / 6; 1 unassigned |
| Error recovery / non-repetition | Withheld | 118 / 7; 2 unassigned | 60.7 | 94 / 7 |
| Verification / stopping | 32.7 | 11 / 3 | 68.8 | 12 / 2 |

Groups exclude the unresolved `unassigned` bucket; opportunity counts include
retained unassigned events. No available score ignores an unresolved scored
group. Qwen's clue score is **not zero**: after unsupported labels are withdrawn,
there are no retained scored clue-integration opportunities. DeepSeek's two
remaining clue opportunities are too sparse to establish an insight advantage.
Differences in retained opportunities and group coverage also limit comparisons
of the other displayed numbers. There is no overall combined score.

Outcome annotations are **unchanged**: neither Lake episode has a verified game
completion in the existing provisional outcome review; each retains 0 confirmed
and 1 unresolved milestone out of 15. This process correction pass does not add
an ending detector, clear the unknown wall key, or independently re-adjudicate
outcomes. It does not establish benchmark-wide difficulty.

## What changed, with provenance

- **238 explicit corrections:** 189 grouping changes and 49 withdrawals. No
  original numeric 0–4 rating was overwritten or replaced by a better later score.
- Of the 236 originally unassigned events, **188 receive supported existing
  groups**, **30 lose unsupported scored-event status**, and **18 remain
  unassigned**. The remaining grouping change relocates the recollected-insect
  verification event from shrimp processing to the existing inventory subtask;
  it grants no shrimp outcome credit.
- The 49 withdrawals are **17 `no_opportunity` and 32 `unobservable`**, not zero
  scores or perfect scores. Reasons include credit for merely not claiming
  completion, reading a clue without observable application, mistaken object/tool
  descriptions, and UI scores inferred solely from unsuccessful scene probes.
- **947 of 996 source events remain scored candidates.** The correction set
  touches 101 DeepSeek events in 44 packets and 137 Qwen events in 65 packets.
  Other labels are inherited from the original judge, not newly independently
  validated by this assistant.
- All 250 source records, their frozen bundle/specification, and cited images
  are hash-bound. Originals are rechecked after computation and remain intact.
  Corrections are a separate, versioned overlay with before/after label metadata,
  reasons and exact screenshot references. No raw responses or game images are
  published.

The [inspection](lake-evidence-inspection-2026-10-20.md) covered 121 targeted windows
(968 core after-frames), scene representatives and selected full-resolution
evidence. It was not a new frame-by-frame semantic review of every decision.
The original judge's 250 packets cover all 2,000 decisions, but that inherited
coverage must not be relabeled as 2,000 newly assistant-adjudicated decisions.

## Scripted and API-free

Implementation: [`judge_corrections.py`](../lakebench/judge_corrections.py).
Input annotations: [corrections.json](evaluations/lake-c2-offline-v1/corrections.json).
Public result/audit summary: [aggregate JSON](lake-c2-corrections-2026-10-20.json).
The complete derived report remains in the private evidence workspace at
`judging/lake-offline-review-20261020/corrected-report-v1.json`.

```bash
python3 -m lakebench.judge_corrections \
  --bundle /path/to/lake-c2-judge-v2-20261016 \
  --reviews /path/to/reviews/gemini38-flash-low-c2-lake-v1 \
  --corrections reports/evaluations/lake-c2-offline-v1/corrections.json \
  --output /path/to/new-derived-report.json
python3 -m unittest discover -s tests -p 'test_judge*.py'
```

The CLI has no player or judge API adapter. It rejects mismatched source/event
hashes, invented puzzle groups, fabricated/altered frames, future evidence,
duplicate corrections and invalid scores. It requires prior-state and post-action
evidence for each edit, retains withdrawn status counts, and withholds scores for
unassigned groups, empty scored sets or incomplete original core coverage. A
different-content output cannot overwrite an existing report.

**Validation: 65 judge/inspection/correction tests and 4 documentation tests pass.**
Tests cover source preservation, reproducibility, no-network execution,
unsupported/empty/incomplete cases, evidence validation and equal-puzzle rather
than equal-event weighting. Full-corpus application also succeeded against the
saved Lake bundle. The code does not infer semantic labels from keywords; the
versioned annotation file contains the explicit reviewed decisions.

**New external API calls/cost: 0 / $0.** This excludes assistant usage and ordinary
compute, and does not clear historical charges or unresolved liabilities. No
gameplay, retry, new judge pass, provider change or budget reset was performed.

## Remaining limits and next actions

The 18 retained unassigned events mix scene, inventory and cabinet interactions
or otherwise lack a sufficiently supported single group. They are listed with
original event identities and hashes in the aggregate. Do not assign a group by
majority-click heuristics merely to obtain a number. Resolve the focal opportunity
from evidence or retain the unknown; any further amendment needs a new versioned
correction set, never a silent edit of this published set.

Broader semantic checking and independent adjudication are still needed before
calling these final controlled comparison results. No extra API budget is needed
merely to continue local evidence review, and no new paid pass is authorized here.
The primary comparison remains saved matched trajectories, not repeated gameplay.
