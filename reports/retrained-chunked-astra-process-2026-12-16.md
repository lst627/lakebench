# retrained_chunked Astra process scores

The unchanged LakeBench six-skill process judge scored the four 500-decision
retrained_chunked Astra runs used in the README outcome table. Each run has
full coverage: 63/63 packets judged, no rejected packets, and no held judge
charges. Scores are event-weighted means over scored opportunities on a 0–4
scale, from one run per game. The process scores do not establish completion.

| Game | Packets judged | Judge calls | Settled judge cost | Result SHA-256 |
| --- | ---: | ---: | ---: | --- |
| Arles | 63/63 | 71 | $2.2510185 | `ee834ff4bf8a4946e5c1d4a07848ec339098f6a3b88b006e1dceca6a58e5f0de` |
| The Mill | 63/63 | 69 | $2.2052880 | `e0bc7fd24340ded4857346b17b5e578408504dda1f7f42db2ed9b870b050f2f2` |
| Theatre | 63/63 | 70 | $1.8790425 | `56688c5a5e9fda413f41a1e48c455407ca6afccbb88a652357ae63debde70c02` |
| Seasons | 63/63 | 68 | $2.1526515 | `ad9a9d50ab10c54d5fa01b64705d38d39c753564cc90f7520f08370e75511f1d` |

Total settled judge cost: **$8.4880005**. The result hashes refer to the
preserved process-summary JSON files from Klone job array 44238083. A separate
zero-API preflight, job array 44237864, validated all four 63-packet bundles
before paid judging.

| Dimension | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: |
| Interface control | 3.59 (56) | 3.59 (61) | 3.51 (59) | 3.89 (55) |
| State tracking | 3.38 (50) | 3.34 (62) | 3.37 (54) | 3.73 (55) |
| Clue integration | 3.09 (23) | 3.16 (37) | 3.18 (34) | 3.79 (19) |
| Exploration planning | 3.25 (59) | 3.42 (62) | 3.30 (60) | 3.56 (55) |
| Error recovery | 3.21 (19) | 3.26 (23) | 2.88 (8) | 3.54 (13) |
| Verification and stopping | 3.26 (23) | 3.41 (22) | 3.06 (18) | 3.82 (22) |

Parentheses are the numbers of scored opportunities, which vary by dimension
and game. These values appear with the previously reported stateless and
Paradigm 3 means in the [comparison plot](../docs/figures/process-three-astra-harnesses.png).
The stateless Mill and Theatre runs ended at 479 and 362 decisions, respectively;
the other plotted runs have 500 decisions. The Lake is outside this comparison:
its first retrained_chunked rollout stopped at decision 175 after a provider
refusal. Its partial deterministic outcome was 9/15 supported milestones,
without an ending; no full-episode process score is reported for it.
