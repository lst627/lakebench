# Diagnostic pilot: offline outcome review — October 27, 2026

**30 collected terminal trajectories reviewed offline; no player or judge API call.**
This pass recomputes the frozen screenshot-only success detectors from the saved
after-frames, verifies every recorded before/after hash, reviews terminal claims,
and checks that each condition's intervention was actually present in its first
request. It is a targeted, non-blinded assistant review, **not** independent
adjudication and **not** a model or benchmark ranking.

## What this answers

The checkpoint pilot was built to test whether bounded assistance changes local
performance after the full-game comparison hit a floor. Collection is done
(30/32 episodes). Before any intervention effect can be read, the saved outcomes
must be validated against the player's own frames rather than accepted from the
in-run detector alone. That is what this review adds.

## Method

- Recompute the frozen **10×7 BOX RGB** success detector (`evaluate_success`)
  for every executed decision, using the detector template whose SHA-256 still
  matches the protocol's recorded value.
- Verify each recorded `before`/`after` frame against its stored SHA-256.
- Compare the recomputed verdict with the in-run `local_detector` verdict.
- Read the final decision of each episode to classify a terminal `done`/`blocked`
  claim, and test whether a `done` claim is supported by any recomputed success.
- Confirm intervention activation from the first request's `controlled_assistance`
  field (baseline = none; reminder/subgoal = the fixed text; execution = the
  12-pixel snap clause).

The review imports the frozen detector module, whose SHA-256 matches
`implementation_hashes['scripts/diagnostic32_images.py']` in the protocol. That
module is committed at `scripts/diagnostic32_images.py`.

## Integrity result

| Check | Result |
| --- | ---: |
| Assigned episodes | 32 |
| Collected episodes | 30 |
| Returned decisions / executed inputs | 2,461 / 2,349 |
| Before/after hash failures | **0** |
| Detector disagreements (saved vs recomputed) | **0** |
| Recomputed local successes | **1** |
| Terminal `done` claims | 11 |
| `done` claims unsupported by a recomputed success | **11** |

Every one of the 11 `done` claims fails the frozen detector: the model declared
the local objective complete, but its final frame does not match the reference
open-box/collected-shrimp state. None of those episodes is a padded or resumed
trace; they are genuine terminal claims, correctly recorded as
`completion_claim_unverified`.

## The single supported success

**DeepSeek V4.1 Flash, Office checkpoint, reminder condition, repetition 2** —
`local_success`, **46 decisions / 46 executed inputs**, first recomputed success
at decision 45. No execution assistance was active in that episode
(`execution_assistance_steps = 0`), so the result is attributable to the reminder
condition under the frozen detector.

This remains a **local objective** (open the four-pattern box), not a full-game
win, and a single repetition cannot establish a reminder effect. It is also
assistant-reviewed, not independently adjudicated.

## Per-cell summary

Counts are decisions / inputs. `succ` is recomputed local successes; `claims` are
terminal `done` claims; `unsup` are those unsupported by a recomputed success;
`assist` counts decisions where the 12-pixel snap actually moved a click.

| Game | Model | Condition | Terminal/assigned | dec / in | succ | claims | unsup | assist |
| --- | --- | --- | ---: | --- | ---: | ---: | ---: | ---: |
| Lake | DeepSeek | Baseline | 2/2 | 161 / 141 | 0 | 1 | 1 | 0 |
| Lake | DeepSeek | Reminder | 1/2 | 100 / 84 | 0 | 0 | 0 | 0 |
| Lake | DeepSeek | Bounded execution | 2/2 | 120 / 109 | 0 | 2 | 2 | 5 |
| Lake | DeepSeek | Subgoal | 1/2 | 100 / 73 | 0 | 0 | 0 | 0 |
| Lake | Qwen | Baseline | 2/2 | 133 / 131 | 0 | 2 | 2 | 0 |
| Lake | Qwen | Reminder | 2/2 | 200 / 199 | 0 | 0 | 0 | 0 |
| Lake | Qwen | Bounded execution | 2/2 | 200 / 200 | 0 | 0 | 0 | 20 |
| Lake | Qwen | Subgoal | 2/2 | 200 / 199 | 0 | 0 | 0 | 0 |
| Office | DeepSeek | Baseline | 2/2 | 200 / 186 | 0 | 0 | 0 | 0 |
| Office | DeepSeek | Reminder | 2/2 | 146 / 146 | **1** | 0 | 0 | 0 |
| Office | DeepSeek | Bounded execution | 2/2 | 125 / 111 | 0 | 2 | 2 | 38 |
| Office | DeepSeek | Subgoal | 2/2 | 200 / 200 | 0 | 0 | 0 | 0 |
| Office | Qwen | Baseline | 2/2 | 101 / 99 | 0 | 1 | 1 | 0 |
| Office | Qwen | Reminder | 2/2 | 162 / 161 | 0 | 1 | 1 | 0 |
| Office | Qwen | Bounded execution | 2/2 | 119 / 117 | 0 | 1 | 1 | 26 |
| Office | Qwen | Subgoal | 2/2 | 194 / 193 | 0 | 1 | 1 | 0 |

Two Lake DeepSeek cells have only one collected repetition
(`lake-deepseek-reminder-r1`, `lake-deepseek-subgoal-r2`); both slots exhausted
their bounded zero-request setup attempts and remain outside model-result tables.

## What this does and does not establish

**Supported:** the saved evidence is internally consistent (zero hash failures,
zero detector disagreements); the detector reproduces exactly one local success;
the 11 `done` claims are unsupported completion claims; each condition's
intervention was present in its first request.

**Not supported:** any model, condition, or benchmark-wide ability ranking. Two
repetitions per cell, one local success, and a narrow provisional detector cannot
establish an intervention effect. This review does not score the core-five process
rubrics, does not adjudicate game completion, and does not reopen any sealed
full-game episode.

**Next:** independent adjudication of the one positive and the terminal claims,
plus the existing shared-process review, before any assistance claim is made.
No new paid judge or gameplay is authorized by this report.

## Reproduction

```bash
python3 scripts/review_diagnostic32_outcomes.py <diagnostic-32-run-dir> <output.json>
```

`<diagnostic-32-run-dir>` is the pilot root containing `protocol.json` and `trials/`.
The script imports the frozen detector from `scripts/diagnostic32_images.py`, whose
SHA-256 still matches the protocol's `implementation_hashes` entry. The run script
SHA-256 was `b222f17b9a4f5695e9a7d2380921ae4eec9f1cf20ad0d6df50ca294dc1617827`; the
published copy `scripts/review_diagnostic32_outcomes.py` differs only in importing
the detector from `scripts/` instead of the frozen validation snapshot;
source artifact SHA-256 `7d5e7ef3d26fc3ed9e25d39f90de4225aeecfc39b7131fcf3d4de8366b2087f6`.
Raw frames, detector templates and per-decision responses remain private; only the
reviewed script, protocol hash and aggregate counts are published here.
