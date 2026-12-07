# Outcome-judge results — The Lake and Arles (2026-11-09)

Deterministic outcome judge (`lakebench/outcome_judge.py`), stride 1, over
hash-verified after-frames. No model/API spend.

## Result

The four-model outcome table (same layout as the published post) is in
`reports/outcome-judge/four-model-outcome-2026-11-09.md`:

| Model | The Lake | Arles |
| --- | ---: | ---: |
| DeepSeek V4.1 Flash | 0 of 15 | 2 of 14 |
| Qwen3.8-27B | 0 of 15 | 1 of 14 |
| GPT-6 Astra | 7 of 15 | 2 of 14 |
| Claude Opus 5.5 | 8 of 15 | 2 of 14 |

Earlier outcome numbers for these runs are **superseded** and not carried forward;
see the note at the top of `four-model-outcome-2026-11-09.md`.

Reference positives are reported below. The Qwen baseline Lake cell remains
valid; four other P0+ cells are invalid as harness comparisons because the
runner did not dispatch their named harnesses.

| Run | Milestones reached | Supported |
| --- | ---: | ---: |
| The Lake — full reference lineage (4 segments, 312 frames) | **15 of 15** | 15 |
| Arles — `local-arles-guided-reference-v1` (428 frames) | **14 of 14** | 14 |

## The Lake — reference lineage

| milestone | status | first step |
| --- | --- | ---: |
| `fishing_rig` | achieved | 22 |
| `wall_key` | achieved | 47 |
| `shrimp_caught` | achieved | 39 |
| `shrimp_processed` | achieved | 48 |
| `cabinet_supplies` | achieved | 54 |
| `mold_obtained` | achieved | 64 |
| `fish_caught` | achieved | 173 |
| `coin_obtained` | achieved | 239 |
| `shell_obtained` | achieved | 223 |
| `tree_grown` | achieved | 199 |
| `apple_obtained` | achieved | 82 |
| `eye_obtained` | achieved | 89 |
| `ending_gem` | achieved | 272 |
| `tree_objects_installed` | achieved | 303 |
| `ending` | achieved | 311 |

## Arles — reference run

| milestone | status | first step |
| --- | --- | ---: |
| `first_fragment` | achieved | 28 |
| `drink_fragment` | unsupported | — |
| `first_painting_restored` | achieved | 114 |
| `both_paintings_restored` | achieved | 154 |
| `sunflower_key` | unsupported | — |
| `knife_obtained` | achieved | 182 |
| `palette_obtained` | achieved | 264 |
| `painting_tools_ready` | achieved | 43 |
| `black_cube` | achieved | 421 |
| `ear_obtained` | achieved | 194 |
| `ear_passage` | achieved | 212 |
| `revolver_obtained` | achieved | 216 |
| `weight_door` | achieved | 241 |
| `white_cube` | achieved | 247 |
| `exit_cubes_installed` | achieved | 425 |
| `ending` | achieved | 427 |

## What changed in this pass

The Arles visual detectors shipped with two defects:

- **Cross-game "held-out" validation.** Negatives were drawn from a *Lake* run, so
  "separation" was meaningless for a different game. Re-validated against
  same-game held-out runs, four of five leaked.
- **Duplicated regions.** `both_paintings_restored` and `exit_cubes_installed`
  shared the identical region `[128,384,64,48]` and both false-fired at frame 2.

Both are fixed. Every Arles visual region is now anchored on the frame where the
state actually appears, and the label rules use the text the game really prints
(`painting piece`, `bldck cube`, `white cube`, `edr`, `thank you for playing`).

## Validation

| Check | Result |
| --- | --- |
| The Lake, P0+ Qwen baseline cell | **0 of 15**; four named-harness cells excluded from comparisons |
| Arles visuals vs 6 same-game held-out runs (3,758 frames) | 0 false fires on all 6 detectors |
| `ending` vs 3,718 held-out frames | 0 false fires |

## Two real bugs fixed in the judge

1. **`after_step` discarded milestones instead of narrowing the window.** It
   nulled a milestone when an *earlier* frame matched the same token, so the floor
   key before the sunflower key, or the sugar cube before the black cube, turned a
   genuine achievement into `not_achieved`. It now searches only frames at/after
   `after_step`.
2. **Whole-frame OCR ran over every frame up front**, which dominated runtime and
   made a 1,000-frame run exceed the job time limit. Text is now computed lazily
   per frame and memoised, and a `full` milestone may declare `max_mean_luma` so
   the dark end-card scan only OCRs dark frames. The Lake lineage went from
   >10 min to 37 s with identical results.

## Honest caveats

- **Two Arles milestones are reported `unsupported`, not zero.** `drink_fragment`
  and `sunflower_key` print the same labels as other objects (`painting piece`,
  `key`), so the label cannot identify which one was collected. Counting them would
  have added two false achievements to each of astra and opus.
- The Lake's reference playthrough is four **separate** runs with renumbered
  frames; 15/15 scores the concatenated lineage, not any single recording.
- Label detectors depend on the game's printed text, which OCR sometimes garbles
  (`hedd` = "shrimp head", `edr` = "ear", `bldck` = "black").
- `tree_grown` also fires on opus-c3 at frames 650+; that is correct — opus
  genuinely grew the tree there.
