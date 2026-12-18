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

The [three-harness figure](../docs/figures/process-three-astra-harnesses.png) shows event-weighted means for the four non-Lake games. It is a descriptive 0–4 summary over scored opportunities, distinct from the rubric's puzzle-weighted 0–100 dimension aggregate. The [stateless](stateless-astra-process-2026-12-12.md) and [chunked](retrained-chunked-astra-process-2026-12-16.md) reports provide opportunity counts, packet coverage, and settled process-judge charges. The stateless Mill and Theatre runs stopped at 479 and 362 decisions; the other plotted stateless runs and the chunked runs reached 500. Two stateless packets were rejected (one each in Arles and Seasons); their means use the covered packets. Opportunity sets vary by run, and higher process means do not prove completion.

## Preliminary GPT-6.3 Astra comparison

Both model versions use chunked retained context with low reasoning effort. The previously scored GPT-6.3 Lake episode reached **15/15** and the verified ending after 217 decisions; the Mill episode reached **2/15** at the 500-decision ceiling. Their private deterministic output files were rechecked without modification: Lake `astra63-retrained-chunked-the-lake-outcome-main-b83ee1c.json` has SHA-256 `8d73e2853dbf12cf38e6f09b3e1928f2748e36cf354f618b95647b58f3c30efb`; Mill `astra63-retrained-chunked-the-mill-outcome.json` has SHA-256 `30624835f486f1f0c3c2ee33bc816dd41dbb4cac32fb1187b1bbf61790bbced9`. These private score outputs are not distributed in this checkout. The Arles episode stopped at 331 decisions after a provider refusal; its **3/14** prefix is retained as partial evidence but excluded from the fixed-harness results table.

Local Theatre and Seasons retries reached their verified first scenes, then stopped at 56 and 134 decisions, respectively. Seasons received an OpenRouter 403 moderation refusal that explicitly stated no credits were charged. The accounting layer held that request as unresolved; the concurrent Theatre run then stopped at the shared-ledger guard. Both prefixes and their receipts remain preserved, and neither is a completed 500-decision comparison cell. The same issue is recorded in the project's shared rollout-bug report. An em dash in the README means missing, not zero; add a cell only after a valid trajectory is scored.

No model-version or harness row is a repeated estimate. Decision ceilings, earlier stops, differing token cost, detector coverage, and the retained Mill restore caveat limit comparison. The current results support case-level observations, not causal or statistical claims.
