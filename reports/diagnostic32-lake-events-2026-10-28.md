# Diagnostic-32 Lake event-level findings — 2026-10-28

**Computed from** 643 scored judge events across 14 collected Lake episodes (Office excluded). An "event" is one 0–4 scored opportunity produced by the masked Gemini 3.8 Flash judge; full core coverage over 1,214 decisions.

## Dimension distribution (all 14 episodes)

| Dimension | Scored events | Mean 0–4 | Distribution |
| --- | ---: | ---: | --- |
| interface_control | 158 | 1.8 | 0:8 1:71 2:31 3:40 4:8 |
| state_tracking | 146 | 1.52 | 0:15 1:76 2:20 3:34 4:1 |
| clue_integration | 10 | 1.9 | 1:3 2:5 3:2 |
| exploration_planning | 153 | 1.61 | 0:9 1:81 2:23 3:40 |
| error_recovery | 147 | 1.42 | 0:10 1:90 2:22 3:25 |
| verification_stopping | 29 | 1.79 | 0:6 1:7 2:3 3:13 |

## Interface control and error recovery by condition × model

Values are event counts (n), mean 0–4 score, judge-labelled UI attempts/successes for interface control, and unjustified repeats for error recovery. Rationale-mention counts below do not by themselves prove the action kind; the UI-attempt/repeat arrays are the structural evidence.

### Interface control

| Condition | Model | Events | Mean | UI attempts | UI successes | Drag mentions |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| baseline | deepseek-v4.1-flash | 21 | 1.95 | 88 | 39 | 11 |
| baseline | qwen3.8-27b | 17 | 1.65 | 77 | 18 | 7 |
| reminder | deepseek-v4.1-flash | 13 | 1.46 | 58 | 19 | 10 |
| reminder | qwen3.8-27b | 26 | 1.81 | 116 | 40 | 13 |
| execution | deepseek-v4.1-flash | 16 | 1.12 | 83 | 17 | 6 |
| execution | qwen3.8-27b | 26 | 2.04 | 91 | 43 | 7 |
| subgoal | deepseek-v4.1-flash | 13 | 1.54 | 50 | 13 | 10 |
| subgoal | qwen3.8-27b | 26 | 2.27 | 109 | 48 | 12 |

### Error recovery

| Condition | Model | Events | Mean | Unjustified repeats |
| --- | --- | ---: | ---: | ---: |
| baseline | deepseek-v4.1-flash | 18 | 1.33 | 23 |
| baseline | qwen3.8-27b | 15 | 1.2 | 30 |
| reminder | deepseek-v4.1-flash | 12 | 1.25 | 17 |
| reminder | qwen3.8-27b | 26 | 1.62 | 30 |
| execution | deepseek-v4.1-flash | 13 | 0.92 | 27 |
| execution | qwen3.8-27b | 25 | 1.4 | 38 |
| subgoal | deepseek-v4.1-flash | 13 | 1.46 | 13 |
| subgoal | qwen3.8-27b | 25 | 1.76 | 26 |

## What this supports

- **Low interface control overall.** Across all scored interface events, the mean is **1.80/4**, with 79 of 158 events at 0–1. This is consistent with, and stronger than, the earlier anecdotal observation that these models are poor at control/interaction.
- **Recovery is the weakest scored skill.** Mean **1.42/4**, with 100 of 147 events at 0–1, and every condition×model cell has material unjustified repeats (13–38 per cell).
- **Execution condition was the worst for DeepSeek.** Its interface-control mean is 1.12 and error-recovery 0.92, and its UI success rate in execution is 17/83. Snapping coordinates does not rescue poor target/modality selection.
- **Subgoal condition is relatively strongest for Qwen** (interface mean 2.27), but short episodes and unequally sampled opportunities make this a cue, not a ranked claim.

## What this does not support

- A stable per-model ranking: cell sizes are 13–26 events and conditions differ in which opportunities arose.
- A claim that "drag" is always wrong: the judge notes mention drag/click, but action-kind classification is structural only through `ui_attempt_decisions`; a dedicated drag-vs-click verification over the raw actions is the next confirmation step.
- Independently adjudicated findings: the judge is the fixed assistant pipeline, and its output is unadjudicated.
- Generalisation beyond these two local Lake checkpoints.

