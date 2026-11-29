# Four-model outcome table — The Lake and Arles (2026-11-09)

Deterministic outcome judge (`lakebench/outcome_judge.py`), stride 1, over
hash-verified after-frames of each recorded run. No model/API spend. Same table
layout as the four-model post.

These figures **replace** the earlier outcome numbers for these runs. The earlier
numbers came from the LLM judge's `outcome_suggestions`, which are empty for the
Astra and Opus runs in this workspace, so they could not be reproduced from the
stored evidence and are not carried forward here.

## Table — Outcome

| Model | The Lake | Arles |
| --- | ---: | ---: |
| DeepSeek V4.1 Flash | 0 of 15 | 2 of 14 |
| Qwen3.8-27B | 0 of 15 | 1 of 14 |
| GPT-6 Astra | 7 of 15 | 2 of 14 |
| Claude Opus 5.5 | 8 of 15 | 2 of 14 |

**Supported milestones:** 15 of 15 for The Lake; 14 of 14 for Arles. Two Arles
milestones (`drink_fragment`, `sunflower_key`) have **no usable signal** and are
reported `unsupported`, not zero: the game prints the same label text for other
objects, so the label cannot identify which one was collected. The Arles
denominator is therefore **14** (the supported milestones), and the model rows read
"N of 14".

## Per-model detail

**DeepSeek V4.1 Flash** — The Lake 0 of 15; Arles 2 of 14
- Lake reached: none
- Arles reached: `first_fragment`, `painting_tools_ready`
- Frames: Lake 1000, Arles 767
- Runs: `runs/the-lake-deepseek-v4.1-flash-1000` / `runs/arles-deepseek-v4.1-flash-767`

**Qwen3.8-27B** — The Lake 0 of 15; Arles 1 of 14
- Lake reached: none
- Arles reached: `first_fragment`
- Frames: Lake 1000, Arles 1000
- Runs: `runs/the-lake-qwen3.8-27b-1000` / `runs/arles-qwen3.8-27b-1000`

**GPT-6 Astra** — The Lake 7 of 15; Arles 2 of 14
- Lake reached: `cabinet_supplies`, `coin_obtained`, `fish_caught`, `fishing_rig`, `shrimp_caught`, `shrimp_processed`, `wall_key`
- Arles reached: `first_fragment`, `painting_tools_ready`
- Frames: Lake 1000, Arles 1000
- Runs: `runs/the-lake-gpt-6-astra-1000` / `runs/arles-gpt-6-astra-1000`

**Claude Opus 5.5** — The Lake 8 of 15; Arles 2 of 14
- Lake reached: `cabinet_supplies`, `ending_gem`, `fish_caught`, `fishing_rig`, `shrimp_caught`, `shrimp_processed`, `tree_grown`, `wall_key`
- Arles reached: `first_fragment`, `painting_tools_ready`
- Frames: Lake 718, Arles 1000
- Runs: `runs/the-lake-claude-opus-5.5-718` / `runs/arles-claude-opus-5.5-1000`

## Reference positives (same judge, completed playthroughs)

| Run | Milestones reached | Supported |
| --- | ---: | ---: |
| The Lake — full reference lineage (4 segments, 312 frames) | **15 of 15** | 15 |
| Arles — `local-arles-guided-reference-v1` (428 frames) | **14 of 14** | 14 |

## P0+ Qwen harness cells — The Lake (harness comparison invalidated)

The runner ignored the named harness implementations in four non-baseline cells.
Their raw trajectories and judge outputs are retained for audit but excluded
from harness comparisons.

| Harness | Milestones reached | Supported |
| --- | ---: | ---: |
| baseline | **0 of 15** | 15 |
| cpk_tiered | Invalid harness attribution | — |
| escapeagent | Invalid harness attribution | — |
| mage_tree | Invalid harness attribution | — |
| stacked | Invalid harness attribution | — |

The baseline reached zero milestones with all 15 Lake milestones supported.
The other four trajectories cannot support harness-specific conclusions.

## Verification that the fires are genuine

Every Lake fire was checked against the run's step log:

| Run | Step | Game action | Label band |
| --- | ---: | --- | --- |
| Astra | 32 | Attach selected hook to line | (none) |
| Astra | 41 | Take shrimp | `shrimp` |
| Astra | 542 | Select cabinet key | `key` |
| Astra | 546 | Collect magnet from upper shelf | `magnet` |
| Astra | 562 | Collect caught fish | `fish` |
| Astra | 587 | Inspect shrimp on cutting board | `shrimp hedd` |
| Astra | 640 | Collect round object from cabinet | `coin` |
| Opus | 129 | fishhook on line end | (none) |
| Opus | 141 | cut line with knife | `shrimp` |
| Opus | 150 | take shrimp body | `key` |
| Opus | 151 | take shrimp piece | `shrimp hedd` |
| Opus | 213 | take magnet | `magnet` |
| Opus | 289 | take fish | `fish` |
| Opus | 559 | take diamond | `gem` |
| Opus | 650 | go back to room | (none) |

`fishing_rig` and `tree_grown` are visual predicates with no label, so their steps
show no band text; that is expected. Opus's `tree_grown` at 650 was confirmed by
looking at the frame: the tree is grown.

**One known imprecision.** Opus's `wall_key` reports step 150, where the band still
showed the stale `key` label from a held inventory item; the actual key pickup is at
step 164. The milestone is genuinely achieved, but its `first_step` is early. The
band carries the *selected* item's name and persists across frames, so a label-only
detector can name the wrong frame while still detecting the right milestone.

## Caveats

- One run per model per game; not a ranking or a significance claim.
- Arles held-out false-fire check: 0 fires on all 6 visual detectors across 8 real
  model runs (astra, opus, deepseek, qwen and 4 c2 resumes), 3,758 frames.
- The Lake's 15/15 reference score concatenates four separate runs with renumbered
  frames; per-segment scores are necessarily partial.
- These are the episodes the post reports, not stand-in pilots. `c3` and `c2` are
  **campaign labels, not run lengths**: every cell is a targeted **1,000-step full
  run** (`--steps 1000`), and a model may exit early (accepted ending, `done` claim,
  or `blocked` stop) before the ceiling. Astra/Opus = `c3`; DeepSeek/Qwen = `c2`.
