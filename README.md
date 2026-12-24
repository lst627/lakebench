# LakeBench

LakeBench evaluates long-horizon visual problem solving in screenshot-driven agents. Its five *Cube Escape* games ask an agent to explore rooms, track changing state, combine clues and objects, and reach an ending through browser actions. Recorded trajectories support two complementary evaluations: **what the agent achieved** and **how it acted**. The experiments below compare models and the context supplied by three agent harnesses.

[Benchmark](#benchmark) · [Evaluation](#evaluation) · [Agent harnesses](#agent-harnesses) · [Results](#results) · [Quickstart](#quickstart)

## Benchmark

The player receives a cropped game screenshot and returns a click, drag, allowed key, or wait action. The runner applies it, records before/after frames and feedback, and repeats until an ending, a model stop, or a decision or time limit. The player does not receive the DOM, game state, rubric, or walkthrough. Revisitable scenes and separated puzzle prerequisites make progress depend on exploration and state tracking over many decisions. [Game registration](lakebench/games.py) specifies the current five-game scope.

![Opening bedroom in Cube Escape: Arles, with a door, paintings, navigation arrows, and an empty inventory](docs/figures/arles-opening-screenshot.png)

*The agent's opening view in Arles, captured from a recorded episode.*

| Measure | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| Scored milestones | 15 | 14 | 15 | 8 | 7 |

The [milestone inventory](MILESTONES.md) defines game progress; [interpretation and limitations](docs/LIMITATIONS.md) records current detector coverage.

## Evaluation

Both evaluations read saved trajectories and produce separate results. LakeBench does not combine them into one score. The [rubric](RUBRICS.md) gives the full criteria and calculations.

### Outcome evaluation

The deterministic [outcome judge](lakebench/outcome_judge.py) scans hash-verified after-frames for game-specific milestone signals. It uses OCR for printed labels or phrases and pixel predicates for supported visual transitions. Each milestone is credited at most once. Tables report milestones reached out of milestones scored.

### Process evaluation

An LLM judge reviews screenshot and action evidence at **reviewable opportunities**, rather than rating every click. The reported comparisons use the provisional `0.1.0-draft` [process rubric](rubrics/core-five-v1-draft/process.json) and the registered `google/gemini-3.8-flash` judge. Its six dimensions are:

| Dimension | What it assesses |
| --- | --- |
| Interface control | Operating visible targets and responding to UI feedback. |
| State tracking | Acting consistently with previously observed items, clues, and changes. |
| Clue integration / observable insight | Applying visible clues in a test or solution, without claiming access to private reasoning. |
| Exploration / planning | Choosing informative tests and plausible subgoals. |
| Error recovery / non-repetition | Revising behavior after clear negative feedback. |
| Verification / stopping | Checking effects and distinguishing intermediate progress from an ending. |

Each reviewable opportunity receives a 0–4 rating. The [canonical rubric](RUBRICS.md#process-calculation) aggregates scored opportunities by puzzle and scales each dimension to 0–100. The comparison figure below uses descriptive event-weighted means.

Separately, [counterfactual checkpoint diagnosis](reports/diagnostic32-protocol-2026-10-18.md) tests whether bounded clues or assistance help a model continue from a saved local task. Its [pilot review](reports/diagnostic32-outcome-review-2026-10-27.md) found one local success among 30 collected episodes; that does not establish an intervention effect.

## Agent harnesses

A harness controls the context delivered to a fixed model at each decision. These experiments use the same screenshot/action interface, but differ in prior context. Exact identifiers matter for reproduction.

| Display name | Identifier and implementation | Decision-time context |
| --- | --- | --- |
| Stateless | `baseline` in [harness.py](lakebench/harness.py) with `--memory stateless` | Current screenshot, recent action window, and the agent's persistent text note; each request is rebuilt. |
| Retained conversation | `paradigm3` in [harness.py](lakebench/harness.py) with `--memory retained` | Current screenshot plus prior conversation turns and screenshots; the separate rolling action window and notes field are omitted. |
| Chunked retained conversation | `retrained_chunked` in [retrained_chunked.py](experiments/retrained_chunked.py) with `--memory retained` | Paradigm 3 context, with older turns removed in batches (36 to 18) and historical images stripped in batches (more than 7 to 2). The current screenshot remains. |

The chunked implementation preserves the Paradigm 3 prompt and action schema. Recorded trials initially registered it as `m4_retained_chunked`; renaming did not change its context algorithm. See the [harness specification](experiments/README_RETRAINED_CHUNKED.md) and [Arles comparison report](reports/astra-arles-three-harnesses-2026-12-14.md). Some earlier provider responses contained no reusable encrypted reasoning, so “retained” describes conversation context, not a guarantee of reasoning carry-over.

## Results

The tables show one recorded episode per cell. Outcome counts use each game's scored-milestone denominator.

### Baseline model comparison

All four models used the stateless `baseline` harness described above. Each attempted The Lake and Arles once with a **1,000-decision ceiling**; some stopped earlier. The [four-model outcome report](reports/outcome-judge/four-model-outcome-2026-11-09.md) documents the deterministic rescore.

| Model | The Lake | Arles |
| --- | ---: | ---: |
| DeepSeek V4.1 Flash | 0/15 | 2/14 |
| Qwen3.8-27B | 0/15 | 1/14 |
| GPT-6 Astra | 7/15 | 2/14 |
| Claude Opus 5.5 | 8/15 | 2/14 |

The Lake separates these particular episodes more than Arles does; none reached a verified ending. The counts do not estimate how often each model would succeed on a new attempt.

### Effect of agent harnesses

How did **GPT-6 Astra** progress with three context strategies? The table uses one trajectory per game and harness, scored with the current deterministic outcome specifications. Retained and chunked runs reached The Lake's verified ending; the stateless run did not. In Arles, Paradigm 3 reached five supported milestones while stateless and chunked reached two.

| GPT-6 Astra harness | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stateless (`baseline`) | 7/15 | 2/14 | 0/15 | 2/8 | 2/7 |
| Retained conversation (`paradigm3`) | 15/15 | 5/14 | 5/15 | 2/8 | 3/7 |
| Chunked retained (`retrained_chunked`) | 15/15 | 2/14 | 4/15 | 2/8 | 3/7 |

Chunking bounded context cost. The [Arles comparison](reports/astra-arles-three-harnesses-2026-12-14.md) records its predeclared baseline-substitution gate.

### Behavioral analysis across harnesses

Which behaviors changed across the three harnesses? For each dimension, the figure averages the five game-level **0–4 process means**, giving each game equal weight. It includes one GPT-6 Astra episode per game and harness.

![Five-game average of six process dimensions for stateless, retained, and chunked GPT-6 Astra](docs/figures/process-three-astra-harnesses-five-game-mean.png)

Retained context scored above stateless in all six averages. Chunked context also scored above stateless in all six, though these single episodes do not isolate a causal harness effect. [Process provenance](reports/astra-harness-results-provenance.md) records sources and coverage.

### Model comparison under a fixed harness

What changes when the Astra model version changes while both use `retrained_chunked` and low reasoning effort? These are separate episodes with a **500-decision comparison ceiling**; a verified ending can stop an episode earlier. The table reports only the deterministic outcome of each episode through that ceiling.

| Model using `retrained_chunked` | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6 Astra | 15/15 | 2/14 | 4/15 | 2/8 | 3/7 |
| GPT-6.3 Astra | 15/15 | 4/14 | 2/15 | 2/8 | 3/7 |

GPT-6.3 Astra reached The Lake's verified ending in 217 decisions. Its Mill, Arles, Theatre, and Seasons comparison episodes ran to 500 decisions without a verified ending. A separate 331-decision Arles prefix and the later 1,000-decision exploratory runs are excluded. [Result provenance](reports/astra-harness-results-provenance.md) retains the run details.

The figure averages each model's five game-level **process** means, giving each game equal weight. Both use the same chunked harness and have complete process-judge packet coverage.

![Five-game average of six process dimensions for GPT-6 and GPT-6.3 Astra](docs/figures/astra-6-vs-63-process-five-game-mean.png)

The [process report](reports/retrained-chunked-astra63-process-2026-12-19.md) records packet coverage, opportunity counts, and judge charges. Process means describe judged behavior on these particular trajectories; they are not an outcome score.

## Quickstart

Requires Python 3.11+, an authorized game-access route, and an OpenRouter API key. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install rapidocr_onnxruntime
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" python -m playwright install chromium
```

Put `OPENROUTER_API_KEY=...` in a local `.env` file or the process environment. This is a **runnable example**, not reproduction of the reported cells, which used their recorded configurations and budgets:

```bash
python -m lakebench.cli list
python -m lakebench.cli rollout --model astra --game arles --steps 1000
python -m lakebench.outcome_judge --game arles --run runs/<run-id> --output outcome.json
python -m lakebench.cli grade runs/<run-id> --judge
```

The rollout and `grade --judge` make paid API calls; the deterministic outcome command does not. The [usage guide](docs/USAGE.md) covers action schemas, setup checks, artifacts, recovery, alternative harnesses, and cost controls.

## Documentation

- [Usage guide](docs/USAGE.md): installation, rollout, scoring, artifacts, and recovery.
- [Protocol](PROTOCOL.md): current episode and evaluation procedure.
- [Rubrics](RUBRICS.md) and [milestone inventory](MILESTONES.md): outcome definitions, process anchors, and detector coverage.
- [Interpretation and limitations](docs/LIMITATIONS.md): detector coverage, score meaning, and comparison constraints.
- [Harness specification](experiments/README_RETRAINED_CHUNKED.md) and [implementations](lakebench/harness.py): context construction and identifiers.
- [Reports index](reports/README.md): outcome rescoring, process coverage, harness comparisons, and run provenance.

## Related work and attribution

Related game-agent benchmarks include [FlashAdventure](https://github.com/ahnjaewoo/FlashAdventure), [LongPuzzleBench](https://github.com/bingozhang-verapraxis/LongPuzzleBench), [GameWorld](https://github.com/gameworld-project/gameworld), and [WebGames](https://github.com/convergence-ai/webgames). LakeBench covers one narrative-puzzle family and makes no priority claim.

Independent research project; not affiliated with Rusty Lake. The opening screenshot is shown for illustration; game binaries, private trajectories, browser storage, and credentials are not distributed here. Use an authorized game-access route and keep evaluator criteria and solutions out of the player's view during a blind evaluation.
