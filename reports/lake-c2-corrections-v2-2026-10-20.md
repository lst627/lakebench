# The Lake: remaining grouping cases resolved — October 20, 2026

**All 18 pending source events have evidence-linked dispositions.** The five
grouping-blocked model/dimension cells now have provisional numerical results.
Qwen clue integration remains **not scorable**, not zero; it was a different
issue and has no retained scored opportunity in the current annotations.

This is **annotation/schema v2, not a new rubric**. The 0–4 anchors, six process
dimensions and equal-puzzle aggregation remain unchanged. Original judgments,
v1 annotations/results, game trajectories, outcome labels and ledgers are intact.
No external model API calls or new gameplay were made.

## Current provisional process table

| Dimension | DeepSeek V4.1 Flash | Scored opportunities / groups | Qwen3.8-27B | Scored opportunities / groups |
| --- | ---: | ---: | ---: | ---: |
| Interface control | 53.3 | 133 / 7 | 65.2 | 130 / 6 |
| State tracking | 45.5 | 119 / 6 | 59.8 | 103 / 8 |
| Clue integration / observable insight | 62.5 | **2 / 2** | Not scorable | **0 / 0** |
| Exploration / planning | 49.7 | 122 / 6 | 54.0 | 122 / 6 |
| Error recovery / non-repetition | 38.1 | 117 / 7 | 60.7 | 94 / 7 |
| Verification / stopping | 32.7 | 11 / 3 | 68.8 | 12 / 2 |

Scores are conditional on retained, reviewable opportunities and reached tasks.
They are **not an overall ability ranking**, an independently adjudicated result,
or proof of a benchmark difficulty ordering. DeepSeek's clue number has only two
opportunities and cannot establish an insight advantage over an unscorable cell.
Opportunity counts and group coverage differ; no combined process score is used.

The existing provisional outcome assessment remains unchanged: neither Lake
episode has verified game completion, and each retains 0 confirmed and 1 unresolved
milestone out of 15. No new ending detector or wall-key adjudication was added.

## How the 18 cases were handled

The owner authorized resolving the pending events, including separation and
re-rating where needed. All **17 containing packets / 136 core decisions** were
examined as before/after pairs, with **272 image references** verified. This
overlaps the prior inspection; it is not 136 additional model decisions or a new
whole-trajectory semantic review.

| Disposition | Parent events | Meaning |
| --- | ---: | --- |
| Split into task-level segments | 14 | Mixed controls/subgoals receive explicit disjoint segments rather than one arbitrary puzzle group. |
| Assign a supported existing group | 2 | DeepSeek's upper-glass-cabinet sequence and inventory-inspection sequence have supported common groups; source ratings remain provisional. |
| Withdraw an unsupported composite rating | 2 | Evidence does not establish DeepSeek's claimed accidental-menu/exact-repeat recovery or Qwen's alleged drawer-bug planning opportunity. These become `unobservable`, not zero. |

The 14 splits yield **54 segments: 34 scored, 18 unobservable and 2
no-opportunity**. Every replaced parent's owned core span is covered exactly once.
Earlier context supports judgment but earns no extra scored decisions. The
unobservable segments remain explicit in the result; they were not silently
deleted or assigned zero/perfect scores. Original-window coverage is still the
same 250 packets / 2,000 decisions, not a fresh independent review of all frames.

After retaining v1's 238 amendments and appending these 18 dispositions, v2 has
**256 parent-event amendments**: 191 group revisions, 51 withdrawals and 14 splits.
There are **965 retained scored opportunities**:
`996 original - 51 withdrawn - 14 retired composite ratings + 34 scored segments`.
This changes annotation granularity, not game decisions or executed-input counts.
All 236 original grouping issues now have a disposition; no retained scored event
has an `unassigned` group. This does not mean that every behavioral uncertainty
has disappeared.

### Concrete corrections

- **Intent is not effect.** Qwen's d901 navigation attempt clicks the inventory
  and selects insect. Its d860 supposed item selection instead changes the room.
  These are not successful executions of the stated controls.
- **A registered click is not automatically a successful manipulation.** Where
  a closed cabinet stays unchanged, the evidence often cannot distinguish a
  prerequisite-dependent puzzle response from a control error. Those intervals
  remain unobservable rather than receiving failure scores merely for no progress.
- **Precise errors can be rated.** Some declared handle/latch targets visibly
  miss their controls; correct menu/room/selection controls show corresponding
  state changes. Ratings refer to those observable effects, not inferred wins.
- **The source recovery premise can be wrong.** DeepSeek deliberately targets the
  gear at d352; the later menu closing is not established as recovery from an
  accidental opening. Its d359/d360 points also differ, allowing a precision-test
  interpretation rather than the asserted identical repeat.
- **Unsupported contents cannot justify a planning penalty.** Qwen's drawer
  frames do not establish the collectible bugs used to justify the original
  composite planning score. A replacement number is not guessed.

The new task partitions were recorded before calculating v2 aggregates, using
changes in intended UI task/target rather than choosing boundaries for higher
scores. This is nevertheless a **targeted, non-blinded assistant review**, not an
originally preregistered experiment or independent adjudication. Only the pending
parents were resegmented; broader granularity/semantic consistency still needs
checking before a final comparison.

## Reproduction and preservation

- [Current aggregate and new-event audit](lake-c2-corrections-v2-2026-10-20.json).
- [Versioned v2 annotations](evaluations/lake-c2-offline-v2/corrections.json).
- [Unchanged v1 annotations](evaluations/lake-c2-offline-v1/corrections.json) and
  [v1 report](lake-c2-corrections-2026-10-20.md), retained for provenance.
- [Implementation](../lakebench/judge_corrections.py) and
  [split/lineage tests](../tests/test_judge_splits.py).

```bash
python3 -m lakebench.judge_corrections \
  --bundle /path/to/lake-c2-judge-v2-20261016 \
  --reviews /path/to/reviews/gemini38-flash-low-c2-lake-v1 \
  --corrections reports/evaluations/lake-c2-offline-v2/corrections.json \
  --parent-corrections reports/evaluations/lake-c2-offline-v1/corrections.json \
  --output /path/to/new-derived-v2-report.json
```

The code checks the exact parent hash and preserves every inherited annotation.
It rejects gaps, overlap, consuming another original opportunity anchor, invalid
segment ratings/statuses, out-of-segment classified inputs, future evidence and
invented or altered frame references. Unassigned scored children still withhold
their dimension; non-scored intervals cannot carry hidden ratings or classified
inputs. The arithmetic remains the same equal-puzzle formula.

**77 judge/inspection/correction tests and 4 documentation tests pass.** Real-corpus
reproduction confirms that the extended code reproduces v1 byte-for-byte and
repeats v2 identically. All 250 original judge records remain unchanged. Public
artifacts contain reviewed annotations/aggregates, not game images, raw model
responses, private reasoning, browser state or credentials.

**Additional external model API calls/cost: 0 / $0**, excluding assistant usage
and ordinary compute. Historical charges and liabilities are not released by
this offline pass. No sealed episode, deferred game or completed judge job was
restarted. The next evaluation work is broader semantic validation and independent
adjudication, not another gameplay rollout merely to fill missing scores.
