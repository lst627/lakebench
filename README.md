# LakeBench

LakeBench evaluates long-horizon visual problem solving in screenshot-driven agents. Its five *Cube Escape* games ask an agent to explore rooms, track changing state, combine clues and objects, and reach an ending through browser actions. Recorded trajectories support two complementary evaluations: **what the agent achieved** and **how it acted**. The experiments below compare models and the context supplied by three agent harnesses.

[Benchmark](#benchmark) · [Evaluation](#evaluation) · [Agent harnesses](#agent-harnesses) · [Results](#results) · [Quickstart](#quickstart)

## Benchmark

The player receives a cropped game screenshot and returns a click, drag, allowed key, or wait action. The runner applies it, records before/after frames and feedback, and repeats until an ending, a model stop, or a decision or time limit. The player does not receive the DOM, game state, rubric, or walkthrough. Revisitable scenes and separated puzzle prerequisites make progress depend on exploration and state tracking over many decisions. [Game registration](lakebench/games.py) specifies the current five-game scope.

| Game | Defined milestones | Currently detectable |
| --- | ---: | ---: |
| The Lake | 15 | 15 |
| Arles | 16 | 14 |
| The Mill | 21 | 15 |
| Theatre | 21 | 8 |
| Seasons | 21 | 7 |

The detectable count is the denominator below. It describes **current detector coverage**, not all game achievements or difficulty. The [milestone inventory](MILESTONES.md) lists every criterion and detector status; individual experiments cover different subsets of these five games.

## Evaluation

Both evaluations read saved trajectories and produce separate results. LakeBench does not combine them into one score. The [rubric](RUBRICS.md) gives the full criteria and calculations.

### Outcome evaluation

The deterministic [outcome judge](lakebench/outcome_judge.py) scans hash-verified after-frames for game-specific milestone signals. It uses OCR for printed labels or phrases and pixel predicates for supported visual transitions. Each milestone is credited at most once. A missing detector is reported as **unsupported**, never as unachieved; `reached/detectable` therefore describes observed progress only within current coverage. The Lake also has a separately verified whole-game ending detector. A perfect detectable-milestone count in another game does not itself establish completion. See [MILESTONES.md](MILESTONES.md) for detector status and validation limits.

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

Each reviewable opportunity receives a 0–4 rating. The [canonical rubric](RUBRICS.md#process-calculation) averages ratings within a puzzle, then averages scored puzzles and scales each dimension to 0–100. `no_opportunity`, `unobservable`, and uncovered evidence are not scored as zero or four. The comparison figure below instead plots **event-weighted 0–4 means** over scored opportunities; those descriptive means are not the canonical puzzle-weighted aggregates. Process ratings are provisional LLM judgments, with coverage and opportunity counts needed to interpret them.

## Agent harnesses

A harness controls the context delivered to a fixed model at each decision. These experiments use the same screenshot/action interface, but differ in prior context. Exact identifiers matter for reproduction.

| Display name | Identifier and implementation | Decision-time context |
| --- | --- | --- |
| Stateless | `baseline` in [harness.py](lakebench/harness.py) with `--memory stateless` | Current screenshot, recent action window, and the agent's persistent text note; each request is rebuilt. |
| Retained conversation | `paradigm3` in [harness.py](lakebench/harness.py) with `--memory retained` | Current screenshot plus prior conversation turns and screenshots; the separate rolling action window and notes field are omitted. |
| Chunked retained conversation | `retrained_chunked` in [retrained_chunked.py](experiments/retrained_chunked.py) with `--memory retained` | Paradigm 3 context, with older turns removed in batches (36 to 18) and historical images stripped in batches (more than 7 to 2). The current screenshot remains. |

The chunked implementation preserves the Paradigm 3 prompt and action schema. Recorded trials initially registered it as `m4_retained_chunked`; renaming did not change its context algorithm. See the [harness specification](experiments/README_RETRAINED_CHUNKED.md) and [Arles comparison report](reports/astra-arles-three-harnesses-2026-12-14.md). Some earlier provider responses contained no reusable encrypted reasoning, so “retained” describes conversation context, not a guarantee of reasoning carry-over.

## Results

These are descriptive **single episodes**, not success rates or a leaderboard. Counts use the detectable-milestone denominator above; compare runs within a game, not fractions across games. A recorded ending is stated separately from milestone progress.

### Baseline model comparison

How far did four models get with the same stateless basic player? Each attempted The Lake and Arles once with a **1,000-decision ceiling**; some stopped earlier. The [four-model outcome report](reports/outcome-judge/four-model-outcome-2026-11-09.md) documents the deterministic rescore.

| Model | The Lake (15 detectable) | Arles (14 detectable) |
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
| Stateless | 7/15 | 2/14 | 0/15 | 2/8 | 2/7 |
| Retained conversation (`paradigm3`) | 15/15 | 5/14 | 5/15 | 2/8 | 3/7 |
| Chunked retained (`retrained_chunked`) | 15/15 | 2/14 | 4/15 | 2/8 | 3/7 |

**Comparison limits:** Stateless Lake and Arles had 1,000-decision ceilings; retained Lake ended in 214 of 500; chunked Lake ended in 357 of 1,000. Other retained and chunked episodes targeted 500; some stateless and retained runs stopped earlier. These are unmatched single runs with differing context cost and lengths. The Mill retained run also has a [restored-state caveat](reports/astra-harness-results-provenance.md). Chunking bounded context cost but did **not** meet the predeclared Arles baseline-substitution gate. See the [Arles comparison](reports/astra-arles-three-harnesses-2026-12-14.md) and [result provenance](reports/astra-harness-results-provenance.md).

### Behavioral analysis across harnesses

Which behaviors changed in the four non-Lake games? The figure compares **0–4 event-weighted means** for scored opportunities in Arles, The Mill, Theatre, and Seasons, from one GPT-6 Astra run per harness and game. It includes neither The Lake nor GPT-6.3 Astra.

![Six process dimensions for stateless, Paradigm 3, and retrained_chunked GPT-6 Astra across Arles, The Mill, Theatre, and Seasons](docs/figures/process-three-astra-harnesses.png)

In these judged opportunities, chunked context often scored above stateless on state tracking and clue integration, especially in Seasons, while Theatre remained mixed. This does not establish that judged behavior caused an outcome difference: opportunities and coverage vary by episode, and the outcome table shows limited progress in several games despite high process means. The [stateless](reports/stateless-astra-process-2026-12-12.md) and [chunked](reports/retrained-chunked-astra-process-2026-12-16.md) process reports record coverage and counts; [result provenance](reports/astra-harness-results-provenance.md) records the retained comparison and Lake details.

### Model comparison under a fixed harness

What changes when the Astra model version changes while both use `retrained_chunked` and low reasoning effort? These are separate episodes with a **500-decision comparison ceiling**; a verified ending can stop an episode earlier. The table reports only the deterministic outcome of each episode through that ceiling.

| Model using `retrained_chunked` | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6 Astra | 15/15 | 2/14 | 4/15 | 2/8 | 3/7 |
| GPT-6.3 Astra | 15/15 | 4/14 | 2/15 | 2/8 | 3/7 |

GPT-6.3 Astra reached The Lake's verified ending in 217 decisions. Its Mill, Arles, Theatre, and Seasons comparison episodes ran to 500 decisions without a verified ending. A separate 331-decision Arles prefix and the later 1,000-decision exploratory runs are excluded. [Result provenance](reports/astra-harness-results-provenance.md) retains the run details. Single episodes cannot establish a repeatable model-version effect.

The six **process** dimensions are event-weighted means on a 0–4 scale over judged opportunities. The column labels abbreviate interface control (IC), state tracking (State), clue integration (Clues), exploration planning (Explore), error recovery (Recover), and verification/stopping (Verify). A process profile is shown only when the judge covers every packet of that episode within the 500-decision ceiling.

| Game | Model | IC | State | Clues | Explore | Recover | Verify |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| The Lake | GPT-6 Astra | 3.73 | 3.57 | 3.76 | 3.47 | 3.00 | 3.38 |
| The Lake | GPT-6.3 Astra | 4.00 | 3.96 | 3.82 | 3.88 | 3.50 | 3.88 |
| Arles | GPT-6 Astra | 3.59 | 3.38 | 3.09 | 3.25 | 3.21 | 3.26 |
| Arles | GPT-6.3 Astra | 3.59 | 3.43 | 2.97 | 3.30 | 3.29 | 3.22 |
| The Mill | GPT-6 Astra | 3.59 | 3.34 | 3.16 | 3.42 | 3.26 | 3.41 |
| The Mill | GPT-6.3 Astra | 3.45 | 3.11 | 3.07 | 3.13 | 3.00 | 3.16 |
| Theatre | GPT-6 Astra | 3.51 | 3.37 | 3.18 | 3.30 | 2.88 | 3.06 |
| Theatre | GPT-6.3 Astra | 3.36 | 3.18 | 2.49 | 3.15 | 2.73 | 3.25 |
| Seasons | GPT-6 Astra | 3.89 | 3.73 | 3.79 | 3.56 | 3.54 | 3.82 |
| Seasons | GPT-6.3 Astra | 3.81 | 3.65 | 3.60 | 3.59 | 3.25 | 3.50 |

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
python -m lakebench.cli diagnose runs/<run-id>
```

The rollout and `grade --judge` make paid API calls; the deterministic outcome command and diagnosis of saved verdicts do not. The [usage guide](docs/USAGE.md) covers action schemas, setup checks, artifacts, recovery, alternative harnesses, and cost controls.

## Limitations

LakeBench is a research prototype covering one narrative-puzzle family. Current detectors cover only part of Arles, The Mill, Theatre, and Seasons; only The Lake has a verified whole-game ending detector. OCR and visual predicates depend on the recorded build and can require correction. Process judging is contextual and LLM-based, with incomplete or unassessable evidence possible. The model and harness comparisons are single, unmatched episodes with unequal decision budgets, not repeatability or causal estimates. Detailed detector status and experimental caveats remain in the linked rubric and reports.

## Documentation

- [Usage guide](docs/USAGE.md): installation, rollout, scoring, artifacts, and recovery.
- [Rubrics](RUBRICS.md) and [milestone inventory](MILESTONES.md): outcome definitions, process anchors, and detector coverage.
- [Harness specification](experiments/README_RETRAINED_CHUNKED.md) and [implementations](lakebench/harness.py): context construction and identifiers.
- [Reports index](reports/README.md): outcome rescoring, process coverage, harness comparisons, and run provenance.

## Related work and attribution

Related game-agent benchmarks include [FlashAdventure](https://github.com/ahnjaewoo/FlashAdventure), [LongPuzzleBench](https://github.com/bingozhang-verapraxis/LongPuzzleBench), [GameWorld](https://github.com/gameworld-project/gameworld), and [WebGames](https://github.com/convergence-ai/webgames). LakeBench covers one narrative-puzzle family and makes no priority claim.

Independent research project; not affiliated with Rusty Lake. Game binaries/media, private trajectories, browser storage, and credentials are not distributed here. Use an authorized game-access route and keep evaluator criteria and solutions out of the player's view during a blind evaluation.
