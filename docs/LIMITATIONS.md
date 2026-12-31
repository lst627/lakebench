# Interpretation and limitations

LakeBench is a research prototype covering five games from one narrative-puzzle family. Its outcome and process results answer different questions and should be reported separately. The [rubric](../RUBRICS.md) defines the criteria; the [milestone inventory](../MILESTONES.md) records each detector's status.

## Games outside the current benchmark

Four other Cube Escape games have Newgrounds uploads but are not registered for current LakeBench rollouts or scores:

| Game | Current limitation |
| --- | --- |
| [Harvey's Box](https://www.newgrounds.com/portal/view/660098) | Held out pending validation of audio and timing requirements for the screenshot-only interface. A title-menu launch check did not validate gameplay. |
| [Case 23](https://www.newgrounds.com/portal/view/661829) | Deferred; its preserved reference is incomplete and no whole-game ending has been verified. |
| [Birthday](https://www.newgrounds.com/portal/view/671000) | Deferred from the current five-game rubric and runner. |
| [The Cave](https://www.newgrounds.com/portal/view/691196) | Held pending a rendering and provenance acceptance check. |

These are scope and validation limits, not claims that the uploads themselves are unavailable. The historical [scope record](../reports/benchmark-scope-2026-10-13.md) and [current game registry](../lakebench/games.py) document the distinction. The browser runner also depends on the Newgrounds/Ruffle player starting successfully, which can fail independently of a game's benchmark status.

## Outcome detector coverage

| Game | Defined milestones | Currently detectable |
| --- | ---: | ---: |
| The Lake | 15 | 15 |
| Arles | 16 | 14 |
| The Mill | 21 | 15 |
| Theatre | 21 | 8 |
| Seasons | 21 | 7 |

The outcome judge reports `reached/detectable`. A milestone without a validated detector is `unsupported`: it is excluded from that denominator and is **not** treated as unachieved. For example, 14/14 in Arles would mean all currently detectable milestones were observed, not all 16 defined milestones. The full checklist remains visible so readers can see what the score does not measure and later detector additions do not silently redefine the game. Report both the score and detector coverage. Do not compare fractions across games as if their measured subsets were equivalent.

A detector that misses a real achievement can undercount progress; one that fires on a look-alike can overcount it. OCR and visual predicates depend on the recorded game build and the quality of saved after-frames. Corrections require validation against positive, negative, and look-alike evidence, a versioned spec, and a separate rescore of preserved trajectories. [The Lake](../MILESTONES.md#the-lake-15-milestones) has a separately validated whole-game ending detector whose template is private and absent from this checkout. Each game's current milestone spec also has an ending landmark; its detection is one milestone, not a substitute for independent completion verification.

## Process judge coverage

The six process dimensions are contextual LLM judgments of observable actions, not direct measurements of a model's private reasoning. An opportunity can be scored, have no opportunity, or be unobservable from the supplied evidence. The latter two are not zeros or perfect scores. Coverage, opportunity counts, and the aggregation method must accompany any comparison. The event-weighted 0–4 means plotted in the README are descriptive; the canonical rubric aggregates by puzzle and scales to 0–100. Incomplete packet coverage means a process profile does not represent the entire episode.

## What the current comparisons establish

The README tables contain one recorded episode per model, game, and harness cell. They are not success rates or estimates of repeatability. Episode lengths and decision ceilings differ: the stateless Lake and Arles runs allowed up to 1,000 decisions; the earlier retained runs usually targeted 500, while some ended or stopped earlier. The new `paradigm3` episodes also vary in length, with Arles and Mill assembled from verified source and continuation segments. Context length and cost differ. These comparisons show what happened in the recorded episodes, but cannot isolate a causal harness effect. The [result provenance](../reports/astra-harness-results-provenance.md) records run-specific conditions, including the earlier Mill restored-state caveat. Retired chunked-arm results and their baseline-substitution gate are preserved in the [dated Arles report](../reports/astra-arles-three-harnesses-2026-12-14.md).

The Qwen3.8-27B Lake and Arles episodes used DeepInfra BF16, while its Mill, Theatre, and Seasons episodes used Crusoe BF16. This provider change is another condition to consider when comparing its five recorded scores.
