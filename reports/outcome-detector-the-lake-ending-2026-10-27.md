# Rule-based ending detector: Cube Escape: The Lake — October 27, 2026

**The first implemented rule-based outcome detector for LakeBench.** It decides
whole-game completion from recorded frames by rule, not by a reviewer's or a
model's claim. No player or judge API call; no gameplay.

## Why this exists

`lakebench.metrics` computes progress and completion from *supplied* labels. Until
now nothing produced those labels from pixels, so "rule-based outcome" was a design
target, not an implementation. This adds the missing component for one game and
measures how well it separates real endings from look-alikes.

## What it detects

Only the **explicit whole-game ending screen** of *Cube Escape: The Lake* (the
thank-you panel) — the primary outcome, not a per-milestone progress detector. It
matches the panel's unique **social/app icon row**, a fixed region.

Detection is deliberately region-scoped. A whole-frame feature was tried first and
**falsely accepted** the dark "I found abandoned cabin at Rusty Lake" intro title
card and repeated transition frames (distance `0.17`, below the `0.2` threshold).
The intro card is exactly the look-alike `RUBRICS.md` warns must not imply an ending
("an intro title card ... must not imply an ending"). The icon row rejects those
dark screens at `>= 0.396`, so it is used instead.

## Calibration and separation

| Quantity | Value |
| --- | ---: |
| Positive (accepted reference ending) distance | **0.000** |
| Threshold | 0.200 |
| Minimum negative distance | **0.396** |
| Negative / look-alike frames scanned | **2,143** |
| Separation | min negative ≈ **2×** threshold |

Negatives cover reference non-ending frames, two full model Lake episodes
(1,000 and 696 decisions), and the dark intro/transition look-alikes. No frame
in the pool approaches the threshold.

## End-to-end behaviour

The detector runs offline over a trajectory, re-verifying each frame against its
recorded SHA-256, and emits the exact annotation schema `compute_metrics` consumes.

| Trajectory | Decisions | Result |
| --- | ---: | --- |
| DeepSeek, The Lake (2026-10-15) | 1,000 | `not_achieved` |
| Qwen, The Lake (2026-10-15) | 696 | `not_achieved` |
| Reference ending (operator, model-free) | 41 | **`verified` at action 40** |

Zero false positives across 1,696 model frames; the reference ending is verified
exactly. This is consistent with the frozen diagnosis that neither model reached a
Lake ending.

## What this does and does not establish

**Supported:** one game now has a rule-based ending verdict; it separates cleanly
from the known look-alike; it reproduces the reference ending and rejects the model
runs; it produces `compute_metrics`-ready labels with hash-verified evidence.

**Not supported:** a benchmark score, a difficulty order, or an assistance effect.
One detector for one ending is not a scored game. Alternative valid endings still
need their own review (rubric accepted-ending policy), milestone detectors are not
implemented, and the review is assistant-performed, not independent adjudication.

**Next:** detectors for the remaining core-game endings and for milestone
transitions; that converts existing labelled frames into a fully rule-based outcome
layer without new gameplay.

## Publication

The detector *spec* is published (`rubrics/core-five-v1-draft/outcome-detector-the-lake.json`)
with no embedded game pixels: it pins the template file's SHA-256 and omits the
bytes, per `PUBLISHING.md`. The template file itself is excluded from the source
release and supplied at runtime.
