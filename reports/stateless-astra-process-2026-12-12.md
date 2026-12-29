# Stateless Astra process comparison

The four stateless prefixes were selected to match the retained-conversation runs now labeled `retain_all_history` in the README outcome comparison. Their recorded harness ID was `baseline`; historical `paradigm3` identifies the retained arm. The same six-skill process judge and game rubrics scored both conditions. Scores are event-weighted means on a 0–4 scale; they describe one run per condition.

| Stateless game | Decisions | Packets judged | Judge spend | Result SHA-256 |
| --- | ---: | ---: | ---: | --- |
| Arles | 500 | 62/63 | $2.10057075 | `ed3fd0917ba0c85d195f6cd1961b13cea1bec69d6b8ae8c90bc94cae64660b50` |
| The Mill | 479 | 60/60 | $2.04232275 | `d957a0455e80f593e21f070a41a3d4191f9ac2581ccc14d195b56c208f70a526` |
| Theatre | 362 | 46/46 | $1.33369875 | `5c4607ac34b69fba9ef508d05e625230b6b61c15012be0383bce69b3c5c9000d` |
| Seasons | 500 | 62/63 | $2.29504650 | `47a669f7ee88473e898a60138edf8a075a0ebc65b3d4dfd8b259ca4f00516a98` |

Total settled **judge** spend was **$7.77163875**. Arles packet `d0025-0032` and Seasons packet `d0017-0024` were rejected after the allowed corrections; their plotted means use the covered packets. The Mill and Theatre had no rejected packets. The Lake stateless run was judged separately; its authoritative profile is recorded in the [five-game comparison provenance](astra-harness-results-provenance.md#process-figure).

| Dimension | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: |
| Interface control | 3.32 (53) | 3.50 (60) | 3.67 (45) | 3.30 (60) |
| State tracking | 3.29 (49) | 2.80 (49) | 3.39 (44) | 2.45 (55) |
| Clue integration | 2.76 (25) | 2.50 (10) | 3.48 (21) | 1.70 (23) |
| Exploration planning | 3.13 (54) | 3.02 (59) | 3.25 (44) | 2.77 (60) |
| Error recovery | 3.04 (25) | 2.50 (26) | 3.08 (13) | 1.62 (39) |
| Verification and stopping | 3.09 (11) | 3.33 (18) | 3.37 (19) | 3.00 (25) |

Parentheses give scored opportunities, not decisions. The historical `paradigm3` values are now labeled `retain_all_history` in the [current plot](../docs/figures/process-stateless-vs-retain-all-history-five-game-mean.png).

## The Mill cost metadata

Decision 411 in the preserved Mill rollout is a returned OpenRouter `server_error` with empty output and usage. Its generation-ID lookup returned 404, so there is no authoritative per-request charge record. The original trajectory and outcome result were not changed. The process packager now preserves `recorded_player_cost_usd: null` with `recorded_player_cost_status: "unavailable"` for an unpriced decision; it still rejects unrelated packaging errors. The **player episode cost is unavailable**. This is separate from the measured $2.04232275 judge charge above.

The isolated Mill bundle preserved the original 479-decision `steps.jsonl` SHA-256 `bac497933f8b9bc58cd7d0cff5b53bde2f6d1b5d04235ea9076591ed6a34d0f7`. Klone job 44087255 validated its 60 transport packets without an API call. Job 44087287 process-judged all 60 with 65 calls and no rejected packets. The six scores in the plot come from that judge result, not from an inferred cost.
