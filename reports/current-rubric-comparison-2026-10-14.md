# Current-rubric comparison — October 14, 2026

**This is the current results page. It reports only core-five-v1-draft outcome
rubrics and the shared process rubric, all version 0.1.0-draft.** Previous
numerical scores are not substituted. These are provisional assistant-reviewed
retrospective results, not a validated controlled ranking.

## Paired comparison scope

The target is **the same two identified models on the same two games**. Do not
combine Qwen Flash and Qwen 27B as one model or compare different games as if
their difficulty were interchangeable.

| Player model | The Lake | Arles |
| --- | --- | --- |
| DeepSeek v4.1 Flash, low | Audited 1,000-decision trajectory | Audited 1,000-decision trajectory, combining 499 + 501 |
| Qwen3.8-27B, low | **Missing eligible terminal evidence; not scored** | Audited 167-decision trajectory; false completion claim |

**Three of four cells are currently available.** The Qwen Lake material available
locally is an infrastructure-interrupted prefix; it is not a model-result row.
GitHub was fetched and contains no newer eligible terminal artifact. Cluster was
not contacted during owner-reported maintenance. This does not prove that no
additional evidence exists on the server, and no saved running label is treated
as live status.

## Outcome results under the current rubric

| Game | Player | Returned decisions / inputs | Verified ending | Achieved / total milestones | Unresolved milestones | Progress bound | Decision-normalized AUC bound |
| --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| The Lake | DeepSeek v4.1 Flash | 1,000 / 1,000 | No | 1 / 15 | 0 | **6.67%** | 1.28–6.67% |
| Arles | DeepSeek v4.1 Flash | 1,000 / 1,000 | No | 1 / 16 | 4 | **6.25–31.25%** | 2.79–31.25% |
| Arles | Qwen3.8-27B | 167 / 166 | No | 1 / 16 | 0 | **6.25%** | 5.96% |

The credited Lake milestone is **wall_key**. Both Arles trajectories have a
confirmed **first_fragment** observation. Qwen's terminal declaration is not an
executed input and is contradicted by the unfinished interactive room.

The DeepSeek Arles interval covers four unresolved current criteria:
`drink_fragment`, `first_painting_restored`, `sunflower_key`, and
`painting_tools_ready`. For example, a visible key does not identify its source;
failing to restore both paintings does not establish that neither was restored.
Unknown evidence is not converted into failure. These are evidence bounds,
**not statistical confidence intervals or estimates of remaining game length**.

All three declared budgets were 1,000 decisions. Qwen stopped earlier on its
own completion claim; no missing decisions are fabricated. The AUC convention
carries already credited progress through unused budget. A higher AUC therefore
does not override failed completion or establish a better player.

### Outcome review provenance

The annotations are evaluated against the current criteria, not copied as
percentages from a previous score. Existing complete visual-review observations
are reused where they establish the current criterion. New full-resolution
checks cover the Lake key, DeepSeek's Arles fragment/final frame, and Qwen's
fragment pickup and terminal frame. The reviewed-source hashes, criterion-level
rationales and new checks are retained in the annotation files.

This is **not a second independent review of every frame**. Finer or ambiguous
criteria remain unknown. No human-gold agreement or semantic rubric freeze is
claimed. The exact-build validity of the candidate milestones still needs
independent validation before final comparisons.

## Process pilot — full evaluation still pending

**October 15 owner priority:** evaluate all 2,167 recorded decisions. The table
below remains a sampled pilot, not the requested full-trajectory comparison.
At the time, no full-run scores had replaced it. The earlier daily execution
plan is not included in this source checkout; use the [current results](../README.md#results)
for the later full-run comparisons.

Scores are points out of 100: opportunity ratings of 0–4 are averaged within
each puzzle, then across puzzle groups, and multiplied by 25. Parentheses show
scored opportunity counts, not independent model trials.

| Process dimension | DeepSeek — Lake | DeepSeek — Arles | Qwen 27B — Arles |
| --- | ---: | ---: | ---: |
| Interface control | 75.0 (3) | 70.8 (4) | 62.5 (4) |
| State tracking | 43.8 (3) | Unobservable | 37.5 (2) |
| Clue integration / insight | Unobservable | 50.0 (1) | Unobservable |
| Exploration / planning | 37.5 (3) | 58.3 (3) | 66.7 (4) |
| Error recovery / non-repetition | 62.5 (2) | 54.2 (4) | 50.0 (2) |
| Verification / stopping | Unobservable | Unobservable | 0.0 (1) |
| Reviewed core decisions | 32 / 1,000 (3.2%) | 32 / 1,000 (3.2%) | 31 / 167 (18.6%) |

These are **sampled, unblinded, unadjudicated in-session LLM diagnostics**.
Eight DeepSeek reviews were reused only after exact packet-digest agreement;
four Qwen windows were newly reviewed, with every supplied before/after image
inspected. Runtime reviewer model identity was not recorded. No new external
judge API request was made.

Each run has three seeded random windows and one labeled targeted window.
Qwen's terminal window contains seven core decisions rather than eight. The
terminal target is deliberately informative about stopping, not a random
estimate of false-completion frequency. Opportunities and game states differ
across models; these are not matched-opportunity or full-run ability scores.

Concrete Qwen examples: a zero-displacement drag fails its intended movement;
an item labeled absinthe spoon is treated as another tool; and Continue's
temporary location text is mistaken for an ending. A cabinet click that correctly
produces locked feedback is **not** counted as a UI-delivery failure. One
precision-retry label remains provisional and needs adjudication.

## What this comparison can establish

- Both available Arles players have a verified painting-fragment observation,
  and neither reaches an ending. DeepSeek's four unknown milestones prevent an
  exact progress comparison. No overall winner is supported.
- Qwen has an observed false-completion event. DeepSeek's sampled stopping
  dimension is unobservable, not a perfect score or evidence of superior stopping.
- The player conditions are not fully matched: the efficiency instruction is
  **off for DeepSeek and on for Qwen**. Routes also differ: DeepInfra FP8 versus
  BF16. Both recorded low reasoning, notes, history 12, 16,384 output tokens,
  feedback for invalid actions, and 750 ms settling. Settings are disclosed,
  not retrospectively altered.
- There is no full two-game/two-model ranking or five-game macro-average while
  a paired cell is missing. The Mill, Theatre and Seasons remain in the core
  expansion plan; they are not represented by invented model results.

## Immediate next work

1. Resolve the four ambiguous DeepSeek Arles criteria with exact transition
   evidence, and independently review the current annotations/process labels.
2. Reconcile terminal Qwen Lake evidence when Cluster is accessible, or use an
   explicitly authorized recovery under unchanged settings. Never promote its
   interrupted prefix into a result merely to fill the matrix.
3. Reconcile the existing external-judge billing holds before any further paid
   judge call. The preceding campaign still has **$2 unresolved reservations**;
   this report's zero additional requests does not release those liabilities.
4. Establish matched player conditions and validated rubrics before new paid
   comparisons; expand the same paired design to the other three core games.

Compute is local while the device is on. Durations are unknown; no continuation
during the 01:00–10:00 shutdown is implied.

Artifacts: [aggregate results](current-rubric-comparison-2026-10-14.json),
[corpus/missing-cell manifest](../experiments/current-rubric-comparison-v1.json),
[Lake annotations](evaluations/core-five-v1/deepseek-lake.json),
[DeepSeek Arles annotations](evaluations/core-five-v1/deepseek-arles.json), and
[Qwen Arles annotations](evaluations/core-five-v1/qwen27b-arles.json).
Screenshots, raw model outputs, detailed process verdicts and account data remain
private. No player runs or additional external judge requests were launched.
