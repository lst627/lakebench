# LakeBench four-model results — The Lake and Arles (post format, 2026-11-09)

Four models, two games, one attempt each, at a 1,000-action ceiling with identical
prompt and screenshots. Same three-table layout as the four-model post.

**Outcome** is recomputed with the deterministic outcome judge
(`lakebench/outcome_judge.py`, stride 1, over hash-verified after-frames; no
model/API spend). **Process** and **Diagnosis** reuse the existing judged
evidence and are **not** recomputed — see the provenance note under each table.

## Table 1 — Outcome

Milestones confirmed in the recording, by rule, out of the game's total.
**No model completed either game.**

| Model | The Lake | Arles |
| --- | ---: | ---: |
| DeepSeek V4.1 Flash | 0 of 15 | 2 of 14 |
| Qwen3.8-27B | 0 of 15 | 1 of 14 |
| GPT-6 Astra | **7 of 15** | 2 of 14 |
| Claude Opus 5.5 | **8 of 15** | 2 of 14 |

Supported milestones: **15 of 15** for The Lake; **14 of 14** for Arles. Two Arles
milestones (`drink_fragment`, `sunflower_key`) print the same label text as other
objects, so they are reported `unsupported`, not zero — the Arles denominator is 14 (the supported milestones), so the model rows read "N of 14".

Source: `reports/outcome-judge/four-model-outcome-2026-11-09.md` (per-model detail,
run IDs, and the step-log verification of every fire).

## Table 2 — Process

Event-weighted means over judged interactions, 0–4 (higher is better). Events the
judge left unassigned to a puzzle are excluded; a dash means no scorable event,
not zero. One 1,000-decision run per cell. **Reused, not recomputed.**

**The Lake**

| Skill | DeepSeek | Qwen | Astra | Opus |
| --- | ---: | ---: | ---: | ---: |
| Controlling the game | 2.32 | 2.72 | 3.12 | **3.35** |
| Remembering state | 1.59 | 2.20 | 3.02 | **3.17** |
| Using clues | 2.50 | — | **3.12** | 2.93 |
| Exploring / planning | 1.97 | 2.48 | 3.01 | **3.05** |
| Adapting after failure | 1.65 | 2.28 | 2.69 | **2.80** |
| Knowing when to stop | 1.82 | 2.67 | **3.15** | 3.07 |

**Arles**

| Skill | DeepSeek | Qwen | Astra | Opus |
| --- | ---: | ---: | ---: | ---: |
| Controlling the game | 2.25 | 2.72 | **3.32** | 2.52 |
| Remembering state | 2.54 | 2.52 | **3.13** | 2.71 |
| Using clues | 2.00 | 2.20 | 2.47 | **2.48** |
| Exploring / planning | 2.69 | 2.77 | **3.06** | 2.69 |
| Adapting after failure | 1.98 | 2.11 | **2.94** | 2.08 |
| Knowing when to stop | 2.88 | 2.84 | **3.06** | 2.54 |

Bold marks the best cell in each row. Provenance: the DeepSeek and Qwen Lake cells
come from the corrected v2 annotation set; the other six come from the
full-coverage pass recorded for that bundle. 465 of 465 judge windows covered;
one Astra-Arles window was retried after two validator rejections, charges settled.
Caveat: in a minority of windows the judge cannot tie an interaction to a named
puzzle step; both tables average the events that *are* assigned, so read small
gaps between adjacent cells as noise.

## Table 3 — Diagnosis

The 100-action checkpoint pilot (mid-game The Lake states × help condition). This
is a different episode type from Tables 1–2 and is **not** comparable with them.
**Reused, not recomputed.**

| Help given | Model | Ran | Actions | Completed | False “done” | Controlling the game | Adapting after failure |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| none | DeepSeek | 2/2 | 161 | 0 | 1 | 1.95 | 1.33 |
| none | Qwen | 2/2 | 133 | 0 | 2 | 1.65 | 1.20 |
| reminder | DeepSeek | 1/2 | 100 | 0 | 0 | 1.46 | 1.25 |
| reminder | Qwen | 2/2 | 200 | 0 | 0 | 1.81 | 1.62 |
| execution | DeepSeek | 2/2 | 120 | 0 | 2 | 1.12 | 0.92 |
| execution | Qwen | 2/2 | 200 | 0 | 0 | 2.04 | 1.40 |
| subgoal | DeepSeek | 1/2 | 100 | 0 | 0 | 1.54 | 1.46 |
| subgoal | Qwen | 2/2 | 200 | 0 | 0 | 2.27 | 1.76 |

16 attempts planned, 14 ran (two never started — a setup failure, not a model
failure); none completed, and the models declared `done` five times anyway, all
rejected against an accepted ending frame. Pooled, the weakest skills were
adapting after failure (1.42) and controlling the game (1.80).

## Caveats

- One run per model per game; not a ranking or a significance claim.
- Table 1 replaces the earlier outcome numbers for these runs. The earlier figures
  came from the LLM judge's `outcome_suggestions`, which are empty for the Astra
  and Opus runs here, so they could not be reproduced and are not carried forward.
- Table 1's Astra/Opus runs are the `c3` pilots; DeepSeek/Qwen are the `c2` trials.
  Same four models and games, not guaranteed to be the exact episodes the earlier
  post measured (Astra 7 vs the post's 6; Opus 8 vs 6).
- The Lake's 15/15 reference score concatenates four separate runs with renumbered
  frames; the model rows are single runs.
