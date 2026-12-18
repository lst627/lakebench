# LakeBench

**A screenshot-based benchmark for agents solving Rusty Lake escape-room games.**

[Main results](#main-results) · [Quickstart](#quickstart) · [Rubrics](RUBRICS.md)

> **Research prototype.** Five games are registered. Rollouts record trajectories;
> outcome judging is deterministic, process judging uses an LLM, and diagnosis
> summarizes the six-skill profile. Reported results are provisional.

## Main results

Four basic-player models each attempted The Lake and Arles once, at a
1,000-decision ceiling. The per-milestone outcome judge reported:

| Model | The Lake (15) | Arles (14) |
| --- | ---: | ---: |
| DeepSeek V4.1 Flash | 0 | 2 |
| Qwen3.8-27B | 0 | 1 |
| GPT-6 Astra | **7** | 2 |
| Claude Opus 5.5 | **8** | 2 |

All 15 Lake milestones and 14 of 16 Arles milestones are scored; two Arles
milestones are unsupported because their printed text is not unique. The later
retained-conversation GPT-6 Astra run and four-game comparison are summarized below.

**Caveats.** One run per model and game—what is achievable, not how often. Process
scores come from the LLM judge and are provisional; outcome counts are
deterministic but not independently adjudicated, and this is not a leaderboard.

### Paradigm 3: retained conversation

GPT-6 Astra with the `paradigm3` retained-conversation harness completed The Lake
in 214 decisions: **15/15 supported milestones**, with the ending verified at
decision 212. Its six process dimensions received full coverage (27/27 packets);
ratings ranged from 75/100 (error recovery, one opportunity) to 100/100 (interface
control and state tracking). The stateless baseline reached 7/15 in 1,000
decisions. This is one run per condition, and the process scores are provisional.

The comparison against stateless Astra is below. Scores use each game's
supported milestones; denominators differ, so do not compare fractions across
games. The Lake result is from the separate 500-decision Paradigm 3 run, while its
stateless baseline is the 1,000-decision basic-player run above.

| Astra harness | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| Stateless baseline | 7/15 | 2/14 | 0/15 | 2/8 | 2/7 |
| Paradigm 3 retained | 15/15 | 5/14 | 5/15 | 2/8 | 3/7 |
| retrained_chunked | 15/15 | 2/14 | 4/15 | 2/8 | 3/7 |

The four non-Lake retrained_chunked runs have a 500-decision ceiling. Its Lake
run had a 1,000-decision ceiling but reached the ending in 357 decisions and
356 executed actions. The current deterministic outcome judge finds 15/15
supported milestones, including the ending in saved frame `0355-after.png`.
The earlier 12/15 count used the previous Lake milestone specification and is
superseded by its v1.0.2 rescore.

### Same harness, two Astra models

Both models below used `retrained_chunked` with low reasoning effort. Cells
show reached/supported milestones from the deterministic outcome judge. An em
dash means no completed, scored run is available.

| Model | The Lake | Arles | The Mill | Theatre | Seasons |
| --- | ---: | ---: | ---: | ---: | ---: |
| GPT-6 Astra | 15/15 | 2/14 | 4/15 | 2/8 | 3/7 |
| GPT-6.3 Astra | 15/15 | — | 2/15 | — | — |

The GPT-6.3 Astra Lake run ended after 217 decisions; its Mill run reached
the 500-decision ceiling. The Arles run stopped after 331 decisions following
a provider refusal. Its 3/14 prefix score is excluded from this comparison.
Theatre and Seasons have not yet completed valid starts on Klone.

The bars compare the six process dimension means (0–4, event-weighted) across
the three Astra harnesses for Arles, The Mill, Theatre, and Seasons.

![Bar plots of stateless, Paradigm 3, and retrained_chunked Astra process scores for Arles, The Mill, Theatre, and Seasons](docs/figures/process-three-astra-harnesses.png)

For the retrained_chunked Lake run, the process judge scored all 45/45 packets.
Its six means were **3.73** interface control, **3.57** state tracking,
**3.76** clue integration, **3.47** exploration planning, **3.00** error recovery,
and **3.38** verification and stopping.

The [retrained_chunked process report](reports/retrained-chunked-astra-process-2026-12-16.md)
and [stateless process report](reports/stateless-astra-process-2026-12-12.md)
record packet coverage, scored opportunities, provenance, and judge spending.

These are descriptive single-run results, not evidence of a repeatable causal
effect. Process means describe judged opportunities, not whole-game competence.
The [reports index](reports/README.md) links the reports available in this checkout.

## The benchmark

Agents explore rooms, combine items, apply earlier clues, and try to reach the
actual ending—not merely declare success:
`screenshot → action → feedback → recorded trajectory → evaluation`.

| Component | Current scope |
| --- | --- |
| **Games** | The Lake · Arles · The Mill · Theatre · Seasons |
| **Observations** | Cropped screenshots plus declared history/notes; no DOM, walkthroughs, or game state |
| **Actions** | Click, drag, allowed keys, and wait; terminal declarations recorded apart |
| **Evidence** | Recorded actions, before/after frames, config, provenance, usage records |

## Evaluation

Outcomes and process are separate. `lakebench.outcome_judge` deterministically
scores per-game milestones from hash-verified frames. `lakebench.cli grade RUN
--judge` runs the paid LLM process judge and records its verdicts; `lakebench.cli
diagnose RUN` reads those verdicts and summarizes six behavioral dimensions
(0–4 per reviewable opportunity). `grade RUN` also runs the registered whole-game
ending detector for The Lake; it does not currently provide an ending detector for
the other games. These commands do not produce a combined score. See
**[RUBRICS.md](RUBRICS.md)** and **[MILESTONES.md](MILESTONES.md)** for definitions
and detector coverage.

## Quickstart

Requires Python 3.11+. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pip install rapidocr_onnxruntime  # required by the outcome judge
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" python -m playwright install chromium
```

Put your key in `.env` (`OPENROUTER_API_KEY=sk-or-v1-...`), then:

```bash
python -m lakebench.cli list
python -m lakebench.cli rollout --model astra --game arles --steps 1000
python -m lakebench.outcome_judge --game arles --run runs/<run-id> --output outcome.json
python -m lakebench.cli grade runs/<run-id> --judge
python -m lakebench.cli diagnose runs/<run-id>
```

`--model` and `--game` are keys from `list`. The registries pin the provider route,
viewport, crop, and game launch sequence. Rollout runs headless and applies the
registered launch steps before the model acts. The first-scene visual gate currently
checks Arles and The Mill; inspect the setup screenshot for the other games. The
outcome command scans every recorded decision by default. `grade --judge` makes paid
judge calls; outcome judging and diagnosis do not. Cost controls used during
development are configured locally and are not part of the benchmark protocol.
For checkpoint experiments, see the [diagnosis protocol](reports/diagnostic32-protocol-2026-10-18.md);
that experiment is separate from full-game runs.

## Documentation

- **[Rubrics](RUBRICS.md):** what is scored, per-dimension anchors, scoring formula.
- **[Usage](docs/USAGE.md):** setup, action schema, artifacts, recovery, scoring.
- **[Reports](reports/README.md):** scored results and supporting evidence; not a final ranking.
- **[Models and games](lakebench/models.py):** the pinned registry; games in [games.py](lakebench/games.py).

## Related work

Close comparators include [FlashAdventure](https://github.com/ahnjaewoo/FlashAdventure),
[LongPuzzleBench](https://github.com/bingozhang-verapraxis/LongPuzzleBench),
[GameWorld](https://github.com/gameworld-project/gameworld), and
[WebGames](https://github.com/convergence-ai/webgames). LakeBench covers one
narrative-puzzle family and does not claim to be first.

---

Independent research project; not affiliated with Rusty Lake. Game binaries/media,
private trajectories, browser storage, and credentials are not distributed here.
Use an authorized game-access route and keep evaluator criteria and solutions out
of the player's view during a blind evaluation.
