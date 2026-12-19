# GPT-6.3 Astra process scores with `retrained_chunked`

The unchanged LakeBench six-skill process judge scored the GPT-6.3 Astra episodes in the [README model comparison](../README.md#model-comparison-under-a-fixed-harness). The Lake reached a verified ending after 217 decisions; Arles, The Mill, Theatre, and Seasons reached the 500-decision comparison ceiling. These are separate, single episodes, all run with low reasoning effort. The numbers below are event-weighted means on a 0–4 scale over scored opportunities. They do not measure whole-game ability or prove an ending.

| Game | Validated packets | Judge calls used for displayed score | Settled cost used for displayed score | Result SHA-256 |
| --- | ---: | ---: | ---: | --- |
| The Lake | 28/28 | 36 | $1.0093044 | `21cc6306766403ead502dc940fd651ddcc20b14ea681f97a7a259848690f4239` |
| Arles | 63/63 | 71 | $2.26592625 | `9b606a26c0b60b796a3e11f3106f0cd95a40bf5dbf7bd2ea1cbfc0e75f4c9cc6` |
| The Mill | 63/63 | 70 | $2.215521 | `6526ffebf5f0bfd66ab46610ece0c5ef32fb9519f866c6c936fcc56221cb4398` |
| Theatre | 63/63 | 67 | $1.82605275 | `46cd1ea842520438e877a2b5ccccb1b8498ab5a5736636b5e2ffe3783faa31e2` |
| Seasons | 63/63 | 71 | $2.266692 | `d1140647aaac0a20f50be9ea53a10974b332a4c6a16320fb591216c26d1c3a7b` |

The Lake's first pass validated 27/28 packets (33 calls, $0.9835545). Its rejected final packet was judged in a separate, one-packet bundle with the existing judge API (3 calls, $0.0257499); the displayed profile combines the original 27 validated verdicts and the one new validated verdict. The original files and charges remain preserved. Theatre's first independent pass validated 62/63 packets (70 calls, $1.909716), so its partial profile is excluded. The displayed Theatre profile comes from a second independent pass with 63/63 coverage. The settled cost of all attempts, including that excluded Theatre pass, is **$11.4932124**; the cost of the passes underlying the displayed profiles is **$9.5834964**. There were no held charges on these completed passes.

| Dimension | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| Interface control | 4.00 (27) | 3.59 (59) | 3.45 (58) | 3.36 (61) | 3.81 (59) |
| State tracking | 3.96 (27) | 3.43 (56) | 3.11 (55) | 3.18 (57) | 3.65 (54) |
| Clue integration | 3.82 (11) | 2.97 (33) | 3.07 (15) | 2.49 (39) | 3.60 (20) |
| Exploration planning | 3.88 (26) | 3.30 (61) | 3.13 (60) | 3.15 (60) | 3.59 (58) |
| Error recovery | 3.50 (2) | 3.29 (24) | 3.00 (22) | 2.73 (22) | 3.25 (8) |
| Verification and stopping | 3.88 (17) | 3.22 (18) | 3.16 (19) | 3.25 (20) | 3.50 (32) |

Parentheses give the number of scored opportunities. The judge's opportunity sets vary across games and episodes. Raw trajectories, packet verdicts, and API receipts remain in the private run directories. The source and outcome provenance is recorded in [Astra harness result provenance](astra-harness-results-provenance.md).
