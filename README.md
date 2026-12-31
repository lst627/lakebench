# LakeBench

LakeBench is built on five games from [Rusty Lake's *Cube Escape* series](https://www.rustylake.com/) to evaluate long-horizon visual problem solving in screenshot-driven agents. The games ask an agent to explore rooms, track changing state, and combine clues and objects through browser actions. Recorded trajectories support two complementary evaluations: **what the agent achieved** and **how it acted**. The experiments below compare models and the context supplied by three agent harnesses.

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

A harness controls what a fixed model sees at each decision. Three names are available for new runs:

| Harness | Context |
| --- | --- |
| `stateless` | Current screenshot, recent actions, and a persistent text note; each request is rebuilt. |
| `paradigm3` | [Sinking Star's retained conversation](lakebench/vendor/sinking_star/README.md), adapted to LakeBench browser actions and OpenRouter's compaction API. Response items, including encrypted reasoning when provided, carry forward until compaction. |
| `retain_all_history` | LakeBench's earlier retained-conversation implementation: prior turns and screenshots accumulate without a separate rolling action window. |

The [usage guide](docs/USAGE.md) describes the `paradigm3` browser and provider adapters. Historical runs labeled `paradigm3` used the implementation now called `retain_all_history`; their original files remain unchanged. The former `retrained_chunked` arm is retired, with its [dated evidence](reports/astra-arles-three-harnesses-2026-12-14.md) preserved.

## Results

The tables show one recorded episode per cell. Outcome counts use each game's scored-milestone denominator.

The LakeBench rollouts below had a 500-step budget, except the historical stateless Lake and Arles runs, which had a 1,000-step budget.

### Baseline model comparison

All four models used the harness now named `stateless`, with one episode per game. The Lake and Arles had a 1,000-decision ceiling; The Mill, Theatre, and Seasons had a 500-decision ceiling. The [earlier outcome report](reports/outcome-judge/four-model-outcome-2026-11-09.md) and [new-game result record](reports/baseline-stateless-three-game-results.json) document the scores.

| Model | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| DeepSeek V4.1 Flash | 0/15 | 2/14 | 1/15 | 0/8 | 0/7 |
| Qwen3.8-27B | 0/15 | 1/14 | 1/15 | 0/8 | 0/7 |
| GPT-6 Astra | 7/15 | 2/14 | 0/15 | 1/8 | 2/7 |
| Claude Opus 5.5 | 8/15 | 2/14 | 1/15 | 0/8 | 1/7 |

The Lake shows the widest spread in these episodes. These counts do not estimate success rates over new attempts.

Each process bar gives equal weight to the five game-level scores. Qwen's Lake and Arles reviews cover 992/1,000 decisions each; Astra's Seasons review covers 492/500. The other cells have full coverage. [Scores and opportunity counts](reports/baseline-model-process.json).

![Five-game mean of six process dimensions for four stateless baseline models](docs/figures/process-baseline-four-models-five-game-mean.png)

### Harness comparison

Each GPT-6 Astra cell is one recorded trajectory scored with the current deterministic outcome specification.

| Harness | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| `stateless` | 7/15 | 2/14 | 0/15 | 1/8 | 2/7 |
| `retain_all_history` | 15/15 | 5/14 | 5/15 | 1/8 | 3/7 |
| `paradigm3` | 15/15 | 4/14 | 5/15 | 0/8 | 2/7 |

For each process dimension, this plot averages the five game-level **0–4 means**, giving each game equal weight. It uses the same recorded episodes as the outcome table.

![Five-game mean of six process dimensions for GPT-6 Astra with three harnesses](docs/figures/process-astra-three-harnesses-five-game-mean.png)

Both retained-context harnesses scored above `stateless` in all six process averages, although outcome counts did not improve in every game. These single episodes do not isolate a causal harness effect. [Result provenance](reports/astra-harness-results-provenance.md) and [per-game `paradigm3` scores](reports/paradigm3-astra-five-game-results.json) record sources, coverage, and run lengths.

### Skydive exploratory results

We gave Skydive only a general instruction to finish as much of each game as possible without consulting walkthroughs; no additional prompts were given. The saved screenshots are intermittent, so these counts show milestones visible in the captured frames, not full-episode scores.

| Game | Screenshots | Milestones visible |
| --- | ---: | ---: |
| The Lake | 39 | 3 |
| Arles | 286 | 1 |
| The Mill | 92 | 0 |
| Theatre | 130 | 0 |
| Seasons | 141 | 2 |

A zero means no milestone was verified in the available screenshots; play between captures is unknown.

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
- [Harness implementations](lakebench/harness.py) and [upstream attribution](lakebench/vendor/sinking_star/README.md): context construction and identifiers.
- [Reports index](reports/README.md): outcome rescoring, process coverage, harness comparisons, and run provenance.

## Related work and attribution

Related game-agent benchmarks include [FlashAdventure](https://github.com/ahnjaewoo/FlashAdventure), [LongPuzzleBench](https://github.com/bingozhang-verapraxis/LongPuzzleBench), [GameWorld](https://github.com/gameworld-project/gameworld), and [WebGames](https://github.com/convergence-ai/webgames). LakeBench covers one narrative-puzzle family and makes no priority claim.

Independent research project; not affiliated with Rusty Lake. The opening screenshot is shown for illustration; game binaries, private trajectories, browser storage, and credentials are not distributed here. Use an authorized game-access route and keep evaluator criteria and solutions out of the player's view during a blind evaluation.
