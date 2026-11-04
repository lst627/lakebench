# Diagnostic pilot: outcome adjudication — October 27, 2026

**Targeted, non-blinded assistant adjudication of the one positive and the 11
terminal `done` claims.** Read-only over saved evidence; no player or judge API
call; no gameplay; no sealed episode restarted. This narrows the uncertainty left
by the [offline outcome review](diagnostic32-outcome-review-2026-10-27.md); it is
**not** independent adjudication and not a model or benchmark ranking.

## What was checked

1. **Detector provenance.** Confirm the frozen success template is calibrated on a
   reviewed *reference* ending, not on a player frame (which would be circular).
2. **The positive.** Test whether DeepSeek/Office/reminder r2 actually reached the
   verified success state, or merely tripped a loose threshold.
3. **The 11 `done` claims.** Rank each terminal frame by distance to the success
   template against the frozen threshold.
4. **Reference-artifact hygiene.** Check that the frames used as success exemplars
   agree with the accepted ending hash.

## 1. Detector provenance is legitimate

For both games the success template equals the success-region feature vector of the
**accepted reference ending** recorded in `reference-acceptance.json` and mirrored
in the protocol's `success_hashes`:

| Game | Accepted ending SHA-256 (first 16) | Template == accepted reference feature |
| --- | --- | --- |
| Office | `a40e27782df90d2a` | **yes** |
| Lake | `0ba4d2ef48e71b86` | **yes** |

The template is therefore anchored to an operator-run, model-free reference capture
(`accepted-reference-candidates-*/…/suffix-08.png` for Office, `…/suffix-17.png` for
Lake), not to any player trajectory. The detector is narrow but not circular.

## 2. The positive is corroborated at the pixel level

The player's frame at the first detector hit
(`trials/office-deepseek-reminder-r2/0045-after.png`) has **SHA-256
`a40e27782df90d2a…`, byte-identical to the accepted Office reference ending** — the
same file that calibrates the detector. It is also byte-identical to the operator
manual capture `validation-41995031/0024-office-manual.png`.

Three independently produced captures (operator accepted reference, operator manual
validation, model player) converge on the same frame, which is consistent with a
deterministic render of the same success state (box door open, reward visible).

**Conclusion:** the one local success is real, not a threshold artifact. It remains
a *local objective* (open the four-pattern box), assistant-adjudicated, with one
repetition — not a full-game win and not proof of a reminder effect.

## 3. All 11 terminal `done` claims are unsupported

Distance from each claim frame to the frozen success template (threshold 0.15 Office,
0.25 Lake):

| Episode | Game | Distance | Threshold | Matched |
| --- | --- | ---: | ---: | --- |
| office-deepseek-execution-r1 | Office | 0.3127 | 0.15 | no |
| office-deepseek-execution-r2 | Office | 0.3127 | 0.15 | no |
| office-qwen-subgoal-r2 | Office | 0.3127 | 0.15 | no |
| lake-deepseek-execution-r1 | Lake | 0.7336 | 0.25 | no |
| lake-qwen-baseline-r1 | Lake | 0.7355 | 0.25 | no |
| lake-deepseek-baseline-r2 | Lake | 0.7358 | 0.25 | no |
| lake-qwen-baseline-r2 | Lake | 0.7534 | 0.25 | no |
| lake-deepseek-execution-r2 | Lake | 0.8063 | 0.25 | no |
| office-qwen-baseline-r1 | Office | 0.9776 | 0.15 | no |
| office-qwen-reminder-r2 | Office | 0.9776 | 0.15 | no |
| office-qwen-execution-r2 | Office | 1.4654 | 0.15 | no |

Every claim sits at **2×–10× the threshold**, with no near-threshold cases. The
smallest distance (0.3127, three Office claims) is exactly the calibration's
recorded `minimum_negative_success_distance` — the closest any reviewed negative
ever came to the positive — so those frames are indistinguishable from known
non-success states.

## 4. Reference-artifact hygiene issue (flagged, not corrected)

The `reference-evidence/office-replay-*/reference-end.png` files (SHA-256
`7b0334a7edd2a2c5…`, both repetitions) are **not** the accepted Office ending
(`a40e2778…`). Their success region is indistinguishable from the checkpoint
("box closed") frame, and they predate the accepted candidates by several hours.

These earlier captures are **not** valid success exemplars. Any comparison that
treats them as the positive reference measures the wrong state. This does not
change the outcome above — the canonical success is defined by `success_hashes` —
but the stale files should not be reused as references, and their presence under a
name ending in `reference-end` is a labelling hazard.

## What this does and does not establish

**Supported:** the detector is calibrated on a reviewed reference ending; the one
local success is corroborated by byte-identity with that ending; all 11 `done`
claims are unsupported well beyond tolerance.

**Not supported:** any model, condition, or benchmark ranking; any full-game
completion; any intervention effect. One repetition per cell and a narrow detector
cannot carry an assistance claim, and this review is assistant-performed, not
independent adjudication.

**Next:** independent (non-assistant) adjudication of the one positive, the shared
process review, and a decision on whether to re-run the two missing Lake DeepSeek
slots. No new paid judge or gameplay is authorized here.
