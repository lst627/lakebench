# Diagnostic-32 Lake process judge pass — 2026-10-28

**Scope.** 14 collected Lake checkpoint episodes only; Office excluded. Six process dimensions, full core decision coverage, Gemini 3.8 Flash judge via OpenRouter, low reasoning, masked model identity and outcomes.

**Accounting.** 170 requests, 4.88431725 settled, cap 12.0, no held funds. 11 bounded schema repairs retained as receipts.

## Per-episode dimension scores (0–100)

`—` means the dimension produced no scored opportunity in that episode (no_opportunity/unobservable), not zero ability. `0` means at least one scored opportunity and a zero rating.

| Condition | Model | Decisions | Interface | State | Clue | Exploration | Recovery | Verification |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| baseline | deepseek-v4.1-flash | 100 | — | — | — | — | — | 75.0 |
| baseline | deepseek-v4.1-flash | 61 | 68.3 | — | — | 58.9 | — | 41.7 |
| baseline | qwen3.8-27b | 36 | — | 30.0 | — | — | — | 0.0 |
| baseline | qwen3.8-27b | 97 | — | — | — | — | — | 0.0 |
| execution | deepseek-v4.1-flash | 20 | 41.7 | 31.2 | — | 50.0 | 25.0 | 0.0 |
| execution | deepseek-v4.1-flash | 100 | — | — | — | — | — | 16.7 |
| execution | qwen3.8-27b | 100 | — | — | — | — | — | — |
| execution | qwen3.8-27b | 100 | — | — | — | — | — | — |
| reminder | deepseek-v4.1-flash | 100 | 31.2 | 27.4 | — | 33.7 | 28.7 | 37.5 |
| reminder | qwen3.8-27b | 100 | 41.5 | — | — | 62.3 | — | 50.0 |
| reminder | qwen3.8-27b | 100 | — | — | — | — | — | 75.0 |
| subgoal | deepseek-v4.1-flash | 100 | 39.9 | 37.5 | 50.0 | 39.6 | — | — |
| subgoal | qwen3.8-27b | 100 | 70.3 | 57.8 | — | — | — | 75.0 |
| subgoal | qwen3.8-27b | 100 | 56.8 | 35.4 | — | 49.1 | — | 50.0 |

## Immediate observations

- Outcomes are sparse: many dimensions are `—` on short local checkpoints because opportunities never arose or evidence was insufficient. This is expected and must remain reported, not imputed.
- Where interface scores exist, DeepSeek reminder (31.2) and execution r1 (41.7) are low; several Qwen rows also have no interface evidence, so a clean model gap is not yet established from the six per-dimension aggregates alone.
- Verification/stopping reached 75 in three runs but scored 0 in others; because each case has few opportunities, treat these as conditional cues, not stable dimension rankings.
- The control/interaction question still needs an offline aggregation of the judge’s UI-attempt/repeat events and drag modality before a blog-worthy finding.

## Limitations

- Short local checkpoints (1–100 decisions) yield few opportunities per dimension; scores are conditional on reached states.
- Judge is an assistant-controlled pipeline without independent human adjudication; JSON-schema repairs are bounded and preserved as receipts.
- Two Lake DeepSeek slots (`reminder-r1`, `subgoal-r2`) never collected and remain outside these results.
- Local objective outcome labels come from the frozen detector, not from this process judge.

