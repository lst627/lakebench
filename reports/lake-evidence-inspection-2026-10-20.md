# The Lake: saved-evidence inspection — October 20, 2026

**Targeted inspection completed; evaluation method and score changes deferred.**
The owner's latest direction is to finish inspection first, then decide how to
evaluate. No new player/judge API calls, gameplay, labels or scores were produced.
This is a non-blinded assistant inspection, not independent adjudication or a
frame-by-frame semantic review of every decision.

## What was inspected

| Evidence | DeepSeek V4.1 Flash | Qwen3.8-27B |
| --- | ---: | ---: |
| Sealed decisions / executed inputs | 1,000 / 945 | 1,000 / 996 |
| Saved judge packets checked by code | 125 | 125 |
| Existing labeled process opportunities | 511 | 485 |
| Opportunities with unassigned puzzle groups | 106 | 130 |
| Packets containing those unassigned groups | 41 | 59 |
| Additional clue/verification packets visually inspected | 13 | 8 |
| Core after-frames in the targeted contact sheets | 432 | 536 |
| Previously indexed scene representatives inspected | 112 | 90 |

The 202 scene representatives overlap the contact-sheet frames; these counts
must not be added as independent coverage. Scene grouping is only a navigation
aid. Six selected player frames were also inspected at full resolution, plus
two saved assisted-reference frames showing wall-key exposure and collection.

The new deterministic inspection command validates all **250 original verdicts**,
packet/specification hashes, **4,000 core before/after references**, and **3,716
distinct image assets**. It checks coverage and duplicate credit and writes an
evidence-linked worklist for all **236 unassigned events in 100 packets**. It does
not guess puzzle groups, assign semantic ratings or recompute process scores.
Source-record-set hash:
`f6d595e0f30e63366187c166902133af5060013d1ebf65fda4f2f5d73012d515`.
The [aggregate](lake-evidence-inspection-2026-10-20.json) records coverage and
hash-linked inspection findings without publishing source images or raw responses.

## Findings that matter for evaluation

| Finding | Concrete saved evidence | Consequence |
| --- | --- | --- |
| Missing grouping is substantial, not a missing script invocation | 236 events across 100 packets; multiple dimensions can refer to the same window | Do not count these as 236 independent requests or assign arbitrary groups merely to eliminate nulls. |
| Player intent is sometimes mistaken for executed control | Qwen d43 visibly selects **fishing rod**, while the public action intends a knife | A statement of intent cannot establish correct inventory selection or successful processing. |
| Object identities and successful processing are misdescribed | Qwen d163 shows **insect** returned to inventory, not a processed-shrimp reward; d430 also identifies insect | The earlier shrimp-processing suggestion remains rejected. Positive process claims built on the same mistaken object need reconsideration, not automatic acceptance. |
| More object/tool confusion affects state/control labels | Qwen d780 identifies **insect**, not mold; d787 opens the paper diagram, not a magnifier tool | Incorrect judge descriptions can affect both positive and negative ratings; they are not automatically evidence that every associated numeric score is wrong. |
| Merely opening a clue was sometimes scored as clue integration | DeepSeek packet 673–680 and Qwen packets 713–720 / 761–768 | Reading is an observation, not proof of applying a relation. Conversely, failure to apply an unreached puzzle's clue immediately is not automatically a low score. |
| Absence of a completion claim was sometimes rewarded as verification | DeepSeek packets 473–480 / 889–896; Qwen packets 97–104 / 753–760 | Continuing to click is not by itself an applicable verification/stopping opportunity. |
| Repeated exploration can be misread without earlier context | Qwen packet 177–184 describes table features as unexamined, despite earlier drawer visits, including d17 and d141 | Short-window ratings need relevant prior-state evidence before crediting novelty or penalizing repetition. |
| Valid positive evidence also exists | DeepSeek d254 visibly adds the paper-clue item following interaction at the window frame | Do not discard every judge label because some are wrong; retain evidence-supported observations and audit corrections individually. |
| The wall-key uncertainty is not resolved by inference | Assisted-reference inputs 97/98 show an opened plank and explicit key pickup; no matching pickup was positively identified in the inspected player evidence | Preserve the existing unknown rather than silently changing it to achieved or definitively not achieved. |

These are inspection findings and review candidates, **not an applied new scoring
policy**. No original verdict, outcome annotation, terminal record or ledger was
edited. No alternate model ranking was computed. The six currently published
process aggregates remain null; the existing provisional outcome labels remain
unchanged. In particular, this work does not establish that either model completed
The Lake or that LakeBench is harder than another benchmark.

## Reproduce the mechanical inspection

From the repository root, use the private evidence bundle and the exact original
reviewer directory. The command needs no API key and imports no player/judge API
adapter:

```bash
python3 -m lakebench.judge_inspection \
  --bundle /path/to/lake-c2-judge-v2-20261016 \
  --reviews /path/to/reviews/gemini38-flash-low-c2-lake-v1 \
  --output /path/to/new-inspection-audit.json
python3 -m unittest discover -s tests -p test_judge_inspection.py
```

The output is deterministic, refuses differing-content overwrite, and includes
original record/event hashes plus cited frame hashes. Six focused tests cover
coverage/worklist counts, no-network/read-only behavior, partial coverage,
duplicate review identities, tampered images and exclusion of judge rationales
and player notes. All six pass. An integrity pass is not semantic judgment.

Local private checkpoint:
`judging/lake-offline-review-20261020/` contains the execution note, inspection audit,
and rendered review sheets. The raw reviews and game assets remain in their
original locations. Do not publish those private files.

## Next decision — intentionally not implemented here

Choose how to turn these findings into an auditable evaluation: evidence-linked
correction annotations, handling of non-opportunities/unknowns, consistent puzzle
grouping and an appropriate validation/adjudication procedure. Keep current
rubrics authoritative until that decision; do not silently substitute a new
taxonomy or weighting. Rollout and evaluation should be script-driven, but a
script that groups by text patterns is not a validated semantic judge.

Existing Cluster rollout scripts remain unchanged. This inspection launches no
rollouts or retries and does not depend on keeping the local device awake after
the checkpoint is saved. It also does not schedule unattended manual review.
