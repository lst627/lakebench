# Historical Astra on Arles: three harnesses at 500 decisions

This comparison uses one recorded Astra trajectory per harness. Each outcome
file contains 500 decisions and reports against the same 14 supported Arles
milestones. The stateless observation is the first 500 decisions of an earlier
1,000-decision run; the other two are separate 500-decision episodes.

![Two bar charts comparing Arles milestones and recorded player API charge for stateless, retrained_chunked, and Paradigm 3](../docs/figures/astra-arles-three-harnesses-500.png)

| Harness | Context available to Astra |
| --- | --- |
| Stateless | Current screenshot, recent actions, and persistent text notes; no retained model-turn conversation. |
| `retrained_chunked` | Retained conversation, cut from 36 to 18 prior turns at a boundary; historical images are stripped in batches from more than 7 committed images down to 2. The current screenshot is added separately. |
| `retain_all_history` (recorded as `paradigm3`) | Retained conversation and prior screenshots accumulate without those cuts. |

The stateless and `retrained_chunked` trajectories each reached the same two
milestones: `first_fragment` and `painting_tools_ready`. Paradigm 3 also reached
`first_painting_restored`, `both_paintings_restored`, and `palette_obtained` at
decisions 380, 389, and 398. None reached the verified ending. In this dated figure, “Paradigm 3” labels the historical implementation now named `retain_all_history`, not the new upstream-derived `paradigm3`.

The stateless player's first 500 calls cost **$18.9569625**. The
`retrained_chunked` player calls cost **$14.705468** versus **$143.208091**
for Paradigm 3. These amounts exclude process-judge charges. The chart rounds
the costs to cents.

`retrained_chunked` was the later name of the now-retired harness registered as
`m4_retained_chunked` during the recorded trial; the rename did not change its
context algorithm. The 500-decision trial shows that it bounded cost, but its
2/14 outcome missed the predeclared 4/14 Arles baseline-substitution gate. It
was therefore **not selected to replace the retained arm now named `retain_all_history`**. No 1,000-decision Astra
run or three-way process-judge comparison has been completed. These are single,
unmatched trajectories, so the outcome difference does not establish that
context pruning caused the different gameplay route.

## Source records

- Deterministic outcome files: [stateless](three-harness-arles-2026-12-14/stateless-outcome.json), [`retrained_chunked`](three-harness-arles-2026-12-14/retrained-outcome.json), and [Paradigm 3](three-harness-arles-2026-12-14/paradigm3-outcome.json). These are byte-identical copies of the saved judge outputs, with SHA-256 values `f62aaa1a…`, `9053a668…`, and `8e565ae3…`, respectively.
- Stateless player API charge: sum of the 500 `usage.cost` receipts in `runs/arles-gpt-6-astra-500-prefix/steps.jsonl` in the project records (SHA-256 `a2b44fb74f6bd09d88e1e8d005095ef7373f9818da79987b62d1087be8f100d9`). All 500 sequential decisions have a recorded charge.
- Other player API charges and the predeclared gate: `experiments/m4-astra-baseline-20261211/result-2026-12-11.md` in the project records (SHA-256 `89b6df7a…`).
