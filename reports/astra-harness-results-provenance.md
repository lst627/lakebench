# Astra harness comparison: result provenance and run limits

This companion preserves run-specific context behind the [README's outcome and process comparisons](../README.md#results). It does not define a new evaluation protocol or alter any recorded score. The public checkout contains aggregate reports and selected deterministic outputs; raw browser trajectories and API receipts remain private.

## GPT-6 Astra outcome cells

Each cell is one episode. Fractions mean reached/detectable milestones under the current per-game deterministic outcome specifications, not reached/total defined milestones. The current Arles comparison uses its v1.0.3 specification; The Lake's corrected rescore uses v1.0.2. The reported process comparisons use the `0.1.0-draft` rubric and the registered `google/gemini-3.8-flash` judge.

| Game | Stateless | Retained conversation (`paradigm3`) | Chunked retained (`retrained_chunked`) |
| --- | --- | --- | --- |
| The Lake | 7/15; 1,000 decisions | 15/15; ended in 214 of 500, ending detected at decision 212 | 15/15; ended in 357 of 1,000, 356 actions executed |
| Arles | 2/14; 1,000-decision basic-player run (first 500 also scored 2/14) | 5/14; 500 decisions | 2/14; 500 decisions |
| The Mill | 0/15; stopped at 479 | 5/15; stopped at 493 | 4/15; 500 decisions |
| Theatre | 2/8; stopped at 362 | 2/8; stopped at 362 | 2/8; 500 decisions |
| Seasons | 2/7; 500-decision comparison prefix | 3/7; 500 decisions | 3/7; 500 decisions |

The basic-player Lake/Arles values come from the [four-model deterministic rescore](outcome-judge/four-model-outcome-2026-11-09.md). The [Arles three-harness report](astra-arles-three-harnesses-2026-12-14.md) supplies the common 500-decision slice and its source JSON files. The four non-Lake chunked outputs are [Arles](outcome-judge/retrained-chunked-arles-500.json), [The Mill](outcome-judge/retrained-chunked-the-mill-500.json), [Theatre](outcome-judge/retrained-chunked-theatre-500.json), and [Seasons](outcome-judge/retrained-chunked-seasons-500.json). The [chunked process report](retrained-chunked-astra-process-2026-12-16.md) records those run lengths, packet coverage and Lake judge result. The retained four-game cells were assembled from resume ancestry before judging; an earlier partial-segment score is not the full-episode score.

The Lake chunked run's prior 12/15 count was superseded by its v1.0.2 deterministic rescore (private output SHA-256 `374488d6c8e751112025443b6aed243fb4db70b8997f3a60162ce30191e89d5c`), which finds **15/15** and the ending in saved frame `0355-after.png`. The raw trajectory is unchanged. Its process judge covered **45/45** packets; event-weighted 0–4 means were 3.73 interface control, 3.57 state tracking, 3.76 clue integration, 3.47 exploration planning, 3.00 error recovery, and 3.38 verification and stopping. The [process report](retrained-chunked-astra-process-2026-12-16.md) records the corrected outcome and preserves the superseded score's provenance, process scores, and charges.

The retained Lake run's private corrected outcome output has SHA-256 `b2a316b0335d3412cf33595f37c46a83964b6758eece613b137ff2dbd91233fc`. Its process judge covered **27/27** packets. Its canonical per-dimension scores spanned 75/100 for error recovery (one scored opportunity) to 100/100 for interface control and state tracking. Its ending was independently verified; the model's completion declaration alone was not used as proof. The Mill retained episode has a suspected post-resume game-state desynchronization, so its outcome is preserved with this caveat. The Theatre retained episode's earlier 3/8 score included a false ending detection on a settings screen; the current 2/8 score removes that false positive without discarding the rollout.

The Arles 500-decision player API receipts were $18.9569625 for the stateless prefix, $143.208091 for Paradigm 3, and $14.705468 for chunked context, excluding judge charges. The chunked 2/14 result missed the predeclared 4/14 baseline-substitution gate. These unmatched runs do not isolate the effect of context pruning. See the [Arles comparison](astra-arles-three-harnesses-2026-12-14.md) for the outcome and cost figure and source hashes.

## Process figure

The [three-harness figure](../docs/figures/process-three-astra-harnesses-five-game-mean.png) takes the arithmetic mean of five game-level event-weighted scores for each dimension and harness. This gives each game equal weight, rather than pooling opportunities across games. Its 0–4 values are distinct from the rubric's puzzle-weighted 0–100 aggregate. The [stateless four-game](stateless-astra-process-2026-12-12.md), [retained four-game](paradigm3-astra-process-2026-12-21.md), and [chunked five-game](retrained-chunked-astra-process-2026-12-16.md) reports provide the non-Lake values, opportunity counts, and coverage.

The previously omitted Lake stateless profile comes from the authoritative `fullgame-v2` rejudge of the 1,000-decision basic-player episode: 125/125 packets and 1,000/1,000 decisions covered. Its provisional outcome suggestions are not used; the current deterministic outcome remains 7/15. The Lake retained profile comes from the `lakebench-grade-judge` bundle of the 214-decision episode: 27/27 packets and 214/214 decisions covered. Ordered as interface control, state tracking, clue integration, exploration planning, error recovery, and verification/stopping, their script-produced 0–4 means and opportunity counts are:

| The Lake harness | Interface | State | Clue | Exploration | Recovery | Verification |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Stateless | 3.12 (116) | 3.02 (112) | 3.12 (16) | 3.01 (120) | 2.69 (61) | 3.15 (41) |
| Retained | 4.00 (27) | 4.00 (26) | 3.69 (13) | 3.92 (25) | 3.00 (1) | 3.75 (16) |

The stateless Mill and Theatre runs stopped at 479 and 362 decisions. Two stateless packets were rejected (one each in Arles and Seasons); their means use the covered packets. Opportunity sets and run lengths vary. The first figure is generated with `python scripts/plot_astra_harness_process.py`; the model-version figure with `python scripts/plot_astra_version_process.py`. Both average published two-decimal game-level values.

## GPT-6.3 Astra comparison through 500 decisions

Both model versions used `retrained_chunked` with low reasoning effort. The Lake reached **15/15** and a verified ending after 217 decisions; the other GPT-6.3 comparison episodes reached the 500-decision ceiling without a verified ending. The deterministic judge used every saved after-frame (stride 1), with the current per-game specifications. The Lake and Mill score outputs were rechecked without modification. The three local scores were computed from the completed 500-decision evidence after verifying frame hashes; resumed episodes were assembled into ordered scoring views, with original frames left untouched.

| Game | GPT-6.3 episode | Decisions scored | Deterministic outcome | Private outcome JSON SHA-256 |
| --- | --- | ---: | ---: | --- |
| The Lake | Klone run `20261217T200646Z-ad05d41f` | 217 | 15/15 | `8d73e2853dbf12cf38e6f09b3e1928f2748e36cf354f618b95647b58f3c30efb` |
| Arles | Local run `20261218T174559Z-a153d5d8` | 500 | 4/14 | `ec7b8d65a2892ccc86b747c52ae1fad6f8a5a925bee09791d9eafa30e5d3f897` |
| The Mill | Klone run `20261217T200646Z-11e505f3` | 500 | 2/15 | `30624835f486f1f0c3c2ee33bc816dd41dbb4cac32fb1187b1bbf61790bbced9` |
| Theatre | Local run `20261218T035030Z-a0e4f233` + resumes `20261218T075930Z-f2c542de`, `20261218T084457Z-1c054635` | 500 | 2/8 | `93dffdcd2d57b9f3c681ec1d97890ebd79dfea67fb370098a2d80fe3cebeebf0` |
| Seasons | Local run `20261218T025613Z-9d47254b` + resume `20261218T184055Z-15834a94` | 500 | 3/7 | `9be5c627f45d140a69caff9a59f4a3f3782e92c1cce6ce34d8efb991d91a4079` |

The Theatre ancestry contributes 133 + 3 + 364 decisions; Seasons contributes 134 + 366. The earlier 331-decision Arles prefix, its **3/14** partial score, and separate 1,000-decision explorations are excluded. Earlier Theatre and Seasons interruptions and their receipts remain preserved as partial evidence. The [GPT-6.3 process report](retrained-chunked-astra63-process-2026-12-19.md) gives full packet coverage, six-skill means, opportunity counts, and judge charges for these same comparison episodes.

The Mill's process-grade command did not carry outcome annotations; its **2/15** in the table comes from the separate deterministic outcome judge over 500 saved frames, not from the process-grade output.

No model-version or harness row is a repeated estimate. Decision ceilings, earlier stops, differing token cost, detector coverage, and the retained Mill restore caveat limit comparison. The current results support case-level observations, not causal or statistical claims.
