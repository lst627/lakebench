# LakeBench vs FlashAdventure: matched pilot evaluation

**October 17, 2026 — provisional outcome review.**

## Result

**This pilot does not establish that LakeBench is harder than FlashAdventure.**
Neither selected game set produced a completed episode in this review: **0/4
for LakeBench and 0/4 for FlashAdventure**. This is a floor effect, not evidence
that the benchmarks have equal difficulty. It also does not establish which
benchmark requires longer successful solutions.

| Selected benchmark subset | DeepSeek V4.1 Flash | Qwen3.8-27B | All assigned episodes |
| --- | ---: | ---: | ---: |
| LakeBench: The Lake + Arles | 0/2 | 0/2 | 0/4 |
| FlashAdventure: Office + Geometric | 0/2 | 0/2 | 0/4 |

The same zero observed completions apply at **100, 250, 500 and 1,000 returned
decisions**. The 767-decision Arles and 959-decision Geometric no-action terminals
remain in the denominator. They were not resumed, padded, replaced or silently
discarded. These are descriptive episode counts conditional on provisional visual
labels, **not** a confidence interval, independent adjudication or a leaderboard.

## What was evaluated

The [selection manifest](../experiments/cross-benchmark-review-v1.json) includes
all eight existing episodes: **7,726 decisions / 7,498 executed inputs**. The
same C2 player settings apply: two exact model variants, low reasoning, pinned
model-specific provider routes, screenshot/action interface, prompt, memory,
history, output limit, 750 ms settling and 1,000-decision maximum. Native UI,
canvas scale, engine and author-build differences remain declared environmental
differences. This is our matched harness comparison, not a reproduction of the
published FlashAdventure COAST leaderboard.

| Game | Model | Decisions / inputs | Terminal | Provisional ending assessment |
| --- | --- | ---: | --- | --- |
| The Lake | DeepSeek V4.1 Flash | 1,000 / 945 | Budget | Not reached in reviewed evidence |
| The Lake | Qwen3.8-27B | 1,000 / 996 | Budget | Not reached in reviewed evidence |
| Arles | DeepSeek V4.1 Flash | 767 / 677 | Returned no action | Not reached in reviewed evidence |
| Arles | Qwen3.8-27B | 1,000 / 992 | Budget | Not reached in reviewed evidence |
| Computer Office Escape | DeepSeek V4.1 Flash | 1,000 / 983 | Budget | Not reached in reviewed evidence |
| Computer Office Escape | Qwen3.8-27B | 1,000 / 1,000 | Budget | Not reached in reviewed evidence |
| Geometric Room Escape | DeepSeek V4.1 Flash | 959 / 908 | Returned no action | Not reached in reviewed evidence |
| Geometric Room Escape | Qwen3.8-27B | 1,000 / 997 | Budget | Not reached in reviewed evidence |

## Progress within each game

Use the existing core-five outcome criteria for Lake/Arles. For the comparator,
use the upstream inventory-item checklist, adapted into the same annotation
format. It is **not** a second set of LakeBench process dimensions. The upstream
Office checklist excludes USB items still attached to devices; Geometric counts
five specified objects, not every inventory tool.

| Game and progress definition | DeepSeek | Qwen | Visible evidence |
| --- | ---: | ---: | --- |
| The Lake: 15 current landmarks | 0 confirmed; 1 unresolved | 0 confirmed; 1 unresolved | Basic tools/rod were manipulated, but no catch/reward/ending sequence was observed. Hidden-wall key remains unknown rather than forcing a label. Bounds: 0–1 of 15 for each. |
| Arles: 16 current landmarks | 2/16 | 2/16 | A painting fragment and the paintbrush/water-vessel acquisitions. Neither painting was observed fully restored and no cube-exit sequence appeared. |
| Office: 4 upstream terminal inventory targets | 0/4 | 0/4 | No detached red/green/blue USB or hub appeared in the inventory. Devices containing attached connectors do not count. |
| Geometric: 5 upstream terminal inventory targets | 0/5 | 1/5 | Qwen acquired the blue solid marked 0 at decision 930. Tweezers do not count toward these five targets. |

**Do not average or rank these fractions across games.** LakeBench achievements
are retained once obtained, whereas these upstream comparator checks inspect
terminal inventory. The lists also differ in granularity and placement along
the solution. For example, basic Lake tool collection is not itself one of its
15 current landmarks. A low fraction is not an equal fraction of difficulty.

The [review annotations](evaluations/cross-benchmark-v1/reviews.json) retain
criterion-level labels, unknowns, review method and support references. The
[aggregate](cross-benchmark-pilot-2026-10-17.json) includes scored evidence hashes.
FlashAdventure source: `evaluator/milestone_prompts.json` and its reference images
at commit `c2a9cdad5dc03df1c901f0f5f872f7e21238e248` in
[the official repository](https://github.com/ahnjaewoo/FlashAdventure).
Only checklist definitions/provenance are published here, not game images.

## Mechanical diagnostics, not process ratings

| Game | DeepSeek invalid-action rate | Qwen invalid-action rate |
| --- | ---: | ---: |
| The Lake | 55/1,000 = 5.50% | 4/1,000 = 0.40% |
| Arles | 89/767 = 11.60% | 8/1,000 = 0.80% |
| Office | 17/1,000 = 1.70% | 0/1,000 = 0% |
| Geometric | 50/959 = 5.21% | 3/1,000 = 0.30% |

Both models had more rejected commands on each selected LakeBench game than on
its own comparator runs. That suggests an **interface/action-generation burden
under this harness**, not proof of intrinsically harder puzzles. Drag-heavy
interactions, target size and tool-schema errors can contribute. Conversely,
Qwen/Office had a 239-command identical-command streak: valid syntax plainly
does not guarantee progress. Exact-repeat counts are candidates, not automatic
semantic mistake labels; animations can change pixels without meaningful progress.

The six shared semantic process dimensions have **not** been fully evaluated
across all eight episodes. Lake's existing full-coverage LLM labels still need
evidence-based puzzle-group resolution and independent review; their aggregate
scores remain null. This report does not relabel mechanical rates as those scores
or use the old rubric/pilot means to fill missing cells.

## Verification and limitations

- Rechecked **15,452 before/after image references** against their recorded
  hashes, including the newly completed Geometric traces. These are reference
  checks, not a claim of 15,452 distinct images or semantic judgments.
- Indexed every recorded before/after frame. Visually reviewed all **789 scene
  representatives plus nine additional before-frame representatives**, direct
  supporting frames, and terminal states. Deterministic grouping uses small RGB
  thumbnails for navigation; it is **not an automatic ending detector**. This
  is not frame-by-frame semantic review and cannot exclude every grouping error.
- For the four FlashAdventure inventories, reviewed all **23 case-specific exact
  ROI variants** represented across 7,918 before/after references against the
  upstream target images. Three inventories remained empty; Qwen Geometric had
  tweezers and then the one counted blue solid. No player interacted during review.
- Checked accepted Lake/Arles reference endings. No matching explicit ending
  state appeared in the visual review. This does not turn the reference images
  into a universally validated detector, especially for alternate routes.
- Rejected the prior Qwen/Lake `shrimp_processed` suggestion at decision 430:
  the visible object was the existing insect, not evidence of the shrimp reward.
  The original judge packet is preserved; no process rating was silently changed.
- Review was **assistant-performed and not blinded or independently adjudicated**.
  Outcome and inventory judgments are provisional. This pass made **zero new
  external model API calls** and did not restart any player episode.
- Two selected games per suite and one episode per model/game do not estimate
  benchmark-wide difficulty. Decisions within a run are not independent trials.
  Failed-run decision counts and API wall time do not establish solution length.

## Conclusion and next decision

**Supported:** both selected suites are difficult for these two model–harness
configurations, which mostly stalled before major progression. LakeBench exposed
more rejected-action attempts in this pilot. **Not supported:** that LakeBench is
harder overall, longer to solve, or equivalent in difficulty to FlashAdventure.

The immediate follow-up is an independent check of these outcome labels and
the unresolved Lake key, followed by the existing shared-process review plan.
To obtain a discriminating difficulty comparison, a separately approved stronger
player or controlled harness ablation is more informative than padding these
terminal runs. Preserve this pilot as a baseline; do not tune settings mid-run
or launch new paid comparisons from this report.

## Reproduction

Run from the repository with the retained private artifact workspace available:

```bash
python scripts/prepare_comparison_review.py --manifest experiments/cross-benchmark-review-v1.json --workspace /path/to/private/workspace --output /path/to/new/private-index
python scripts/score_cross_benchmark_review.py --manifest experiments/cross-benchmark-review-v1.json --reviews reports/evaluations/cross-benchmark-v1/reviews.json --workspace /path/to/private/workspace --output /path/to/new/aggregate.json
```

Do not rewrite original configs or overwrite prior annotations/results. Source
assets, contact sheets and full judge packets remain private. Arithmetic, current
criteria, reviewed annotations and aggregate evidence are published. Outcome
detectors and independent semantic adjudication are not claimed complete.
