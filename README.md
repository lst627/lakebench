# LakeBench

**A screenshot-based benchmark for agents solving Rusty Lake escape-room games.**

[Main results](#main-results) · [Quickstart](#quickstart) · [Rubrics](RUBRICS.md) · [Development status](HANDOFF.md)

> **Research prototype.** Reference routes are complete for the core games, and
> the six-skill process pipeline runs end to end. Outcome detectors exist for one
> ending so far, and milestone labels are still reviewer annotations. There is no
> finalized leaderboard.

## Main results

Four models, two games, one attempt each, at a 1,000-action ceiling with identical
prompt and screenshots. Milestones confirmed by the deterministic outcome judge
(`lakebench/outcome_judge.py`, rule-based, over hash-verified frames)—**no model
completed either game**:

| Model | The Lake (15) | Arles (16) |
| --- | ---: | ---: |
| DeepSeek V4.1 Flash | 0 | 2 |
| Qwen3.8-27B | 0 | 1 |
| GPT-6 Astra | **7** | 2 |
| Claude Opus 5.5 | **8** | 2 |

All 15 Lake milestones have a detector; two Arles milestones print text that is not
unique to the object and are reported unsupported, so the Arles ceiling is 14.
Outcome counts alone hide *why* a run failed: Astra and Opus both reached the middle
of The Lake, but Astra stalled on planning while Opus stopped at 718/1,000 before a
safe whose code is in another game. Six 0–4 process scores are per game; see the
[reports index](reports/README.md).

**Caveats.** One run per model and game—what is achievable, not how often. Process
scores come from the LLM judge and are provisional; outcome counts are
deterministic but not independently adjudicated, and this is not a leaderboard.

## The benchmark

Agents explore rooms, combine items, apply earlier clues, and try to reach the
actual ending—not merely declare success:
`screenshot → action → feedback → recorded trajectory → evaluation`.

| Component | Current scope |
| --- | --- |
| **Games** | The Lake · Arles are registered; The Mill · Theatre · Seasons have reviewed references but are unregistered |
| **Observations** | Cropped screenshots plus declared history/notes; no DOM, walkthroughs, or game state |
| **Actions** | Click, drag, allowed keys, and wait; terminal declarations recorded apart |
| **Evidence** | Recorded actions, before/after frames, config, provenance, usage records |

## Evaluation

Two things are scored separately. **Outcomes** (completion and milestones) come
from a deterministic outcome judge (`lakebench/outcome_judge.py`, specs
`outcome-judge-<game>.json`) over hash-verified frames. **Process** rates six
behavioral dimensions 0–4 per reviewable opportunity; an LLM judges and code
aggregates. See **[RUBRICS.md](RUBRICS.md)** and **[MILESTONES.md](MILESTONES.md)**
for formulas and per-milestone detectors. AUC, action counts, cost, and coverage
are diagnostics, not extra rubric dimensions.

## Quickstart

Requires Python 3.11+. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" python -m playwright install chromium
```

Put your key in `.env` (`OPENROUTER_API_KEY=sk-or-v1-...`), then:

```bash
python -m lakebench.cli list
python -m lakebench.cli rollout --model astra --game arles --steps 1000
python -m lakebench.cli grade runs/<run-id> --judge
python -m lakebench.cli diagnose runs/<run-id>
python -m lakebench run --mode probe   # manual launch + crop check, no API calls
```

`--model` and `--game` are the keys from `list`. Models are pinned to their
evaluated provider route; override with `--provider-only` only for a new route.
Rollout runs headless and stops at the first scene before any model call. Add a
model or game with one entry in `lakebench/models.py` or `games.py`. An API key
authorizes your own spend; the tool records OpenRouter's reported cost and stops
at `--estimated-cost-budget`.

## Documentation

- **[Rubrics](RUBRICS.md):** what is scored, per-dimension anchors, scoring formula.
- **[Usage](docs/USAGE.md):** setup, action schema, artifacts, recovery, scoring.
- **[Status](HANDOFF.md):** what is complete, provisional, or blocked.
- **[Reports](reports/README.md):** development evidence; not a final ranking.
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
