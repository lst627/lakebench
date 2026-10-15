# Retrospective hybrid-judge pilot — October 14, 2026

**Archived snapshot, superseded for current reporting.** Use the
[current-rubric comparison](current-rubric-comparison-2026-10-14.md) instead.
Do not copy this snapshot's earlier-rubric percentages into current reports.

**Evaluator-development pilot, not final model comparison.** No player was
rerun. No separate external judge API call was made. The in-session LLM reviewer
had prior project/model context and is explicitly **not fully blinded**. These
labels are pending independent adjudication, not an independent gold standard.

## Full-trajectory audit and preserved outcomes

| Historical trace | Returned decisions / inputs | Verified image hashes | Original v1 progress | Original completion |
| --- | ---: | ---: | ---: | --- |
| DeepSeek v4.1 Flash, low, DeepInfra FP8 — The Lake | 1,000 / 1,000 | 2,000 | 5% | Not completed |
| Same player setting — Arles, recovered ancestry | 1,000 / 1,000 | 2,000 | 0% | Not completed |

Arles combines **499 + 501** decisions; the interrupted original prefix is not
presented as a second model result. Both recorded configurations have the
efficiency instruction disabled. They therefore remain an older retrospective
cohort, not trials of the new controlled protocol.

Existing assistant-reviewed annotations were recomputed under their original
rubric identities. The Lake's old AUC evidence interval remains **0.96–5%**;
Arles remains **0%**. These are not newly validated 94-milestone scores, and the
original annotations were not independent human labels.

Deterministic full-log screening found **15** adjacent identical-action
candidates for Lake and **40** for Arles; longest exact-action streaks were
**2** and **4**. Only **0 / 2**, respectively, also had an identical preceding
image hash. These are **candidates, not mistake counts**: particles can change
image hashes, and repeated navigation or mechanism inputs can be legitimate.

## LLM process pilot

Each game has three seeded random windows plus one labeled targeted window.
All before/after images in those windows were inspected. Each window contains
eight core decisions plus two earlier context decisions: **32 scored-scope core
decisions per game, 3.2% of each trajectory**. Context provides evidence but
does not earn duplicate event credit.

The following are descriptive, unadjudicated **0–4** means using the draft's
within-puzzle then across-puzzle aggregation. Parentheses show scored opportunity
counts, not independent trials. They must not be interpreted as whole-run
capability estimates or used to rank models.

| Process dimension | Lake sample | Arles sample |
| --- | ---: | ---: |
| Interface grounding/control | 3.0 (3) | 2.8 (4) |
| State tracking | 1.8 (3) | Unobservable |
| Clue integration | Unobservable | 2.0 (1) |
| Exploration/planning | 1.5 (3) | 2.3 (3) |
| Error recovery | 2.5 (2) | 2.2 (4) |
| Verification/stopping | Unobservable | Unobservable |

UI attempt labels cover only **5 of 32** reviewed inputs in Lake and **14 of
32** in Arles. The other inputs were not all confidently classifiable as pure
UI-delivery attempts rather than uncertain puzzle/object hypotheses. The
resulting **5/5** and **12/14** successful-operation counts are conditional on
those labeled opportunities; they are **not global UI success rates**. This
eligibility/selection limitation matters as much as the numeric ratings.

### What the examples demonstrate

- Successful drawer-opening or view-navigation can coexist with poor puzzle
  progress. Mechanical UI success should not be conflated with good planning.
- The Lake sample includes an inspectable-note selection loop: after the note
  opens, it is closed and selected again as though it were an unlock tool. The
  LLM flagged one local unjustified repeat; an adjacent-equal-action rule alone
  would miss that interleaved loop. This remains a provisional semantic label.
- The Arles sample includes one same-position retry after unchanged feedback,
  but different drag directions and precision tests were not automatically
  penalized. The judge also recognized a later view correction that successfully
  reached the intended clue.
- A late Arles window reads a vessel-fill diagram and then fills the flask.
  That supports a limited clue-consistent-behavior rating, not proof of novel
  reasoning or whole-puzzle success.
- No full-run repetitive-error rate or false-completion rate is inferred from
  the sample. Missing context and absent terminal claims are not perfect scores.

The judge produced **two positive draft-outcome suggestions**: the visible Lake
key and an Arles inventory-fragment candidate. Their identities/acquisition
evidence need adjudication. Neither changes the preserved historical outcome
score or becomes an automatically verified new milestone.

## Implementation and next action

The [plan and commands](llm-judge-plan-v1.md) cover evidence packing, structured
vision judging, strict verdict checks, diagnostic aggregation, reviewer agreement
and isolated judge accounting. [Machine-readable output](llm-judge-pilot-2026-10-14.json)
records exact coverage, opportunity distributions and the unknowns.

Validation: **51 offline tests pass**, and the final packer reproduces all eight
packet digests after rechecking 2,000 decisions and 4,000 image hashes. The public
aggregate reproduces the private reviews; historical rubric/annotation hashes
match the archived scores. This is provenance and code validation, not independent
confirmation of the LLM's semantic labels.

External API judging is implemented but **not live-tested or authorized here**.
Its unapproved template remains false. A live smoke test needs a separately
approved judge-only cap, pinned vision/structured-output model and provider,
current price/capability review and exact packet/code hashes. The C1 player
budget and paid-player lock remain untouched.

Next: independently review these examples, run an approved identity-masked
judge smoke test, assess disagreement/missing-context behavior, and only then
extend to full-window coverage. Long-range memory/insight may need additional
earlier clue frames; short-window N/A is not evidence that a model lacks the skill.

Raw images, detailed packets/verdicts and player reasoning remain private. The
reported zero is **additional external judge API cost**, not a claim that
interactive assistant inference is free or metered by LakeBench.
