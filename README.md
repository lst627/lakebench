# LakeBench

**A screenshot-based benchmark for agents solving Rusty Lake escape-room games.**

[Quickstart](#quickstart) · [Rubrics](RUBRICS.md) · [Development status](HANDOFF.md)

> **Research prototype.** Reference routes are complete for the core games, and
> the six-skill process pipeline runs end to end. Outcome detectors exist for one
> ending so far, and milestone labels are still reviewer annotations. There is no
> finalized leaderboard.

## The benchmark

Agents explore rooms, collect and combine items, apply earlier clues, and try to
reach the actual ending—not merely declare success.

| Component | Current scope |
| --- | --- |
| **Games** | The Lake · Arles · The Mill · Theatre · Seasons (registered in `lakebench/games.py`) |
| **Observations** | Cropped game screenshots plus the declared action-history/notes condition; DOM, external walkthroughs, game source and internal state are not provided to the player |
| **Actions** | Click, drag, allowed keys, and wait; terminal declarations are recorded separately |
| **Evidence** | Recorded actions, before/after frames, configuration, provenance, and available usage/accounting records |

```text
Game screenshot → agent action → game feedback → recorded trajectory → evaluation
```

## Evaluation

| What we measure | Judge | Implementation status |
| --- | --- | --- |
| **Outcomes:** completion and milestone progress | Per-game milestone rubric, scored from recorded frames | Rule-based ending detector implemented for The Lake. Milestone labels remain reviewer annotations and are marked as such. |
| **Process:** six behavioral dimensions | LLM rates each reviewable opportunity 0–4; code aggregates | Runs end to end over full games. The automated judge is blinded to model identity; the correction pass is not, and no independent human adjudication has been done. |

See **[RUBRICS.md](RUBRICS.md)** for the dimensions, formulas, and code locations.
AUC, action counts, cost, and coverage are diagnostics—not extra rubric dimensions.
Assisted reference lengths are calibration evidence, not optimal solutions or
final model budgets: [counts and measurement method](reports/reference-step-counts.md).

## Quickstart

Requires Python 3.11+. From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
PLAYWRIGHT_BROWSERS_PATH="$PWD/.browsers" python -m playwright install chromium
```

Put your OpenRouter key in `.env`:

```text
OPENROUTER_API_KEY=sk-or-v1-...
```

Then check what is available:

```bash
python -m lakebench.cli list
```

### Roll out, grade, diagnose

```bash
# Play a game with a model and record the trajectory.
python -m lakebench.cli rollout --model astra --game arles --steps 1000

# Score the recording. --judge also runs the six-skill process review.
python -m lakebench.cli grade runs/<run-id> --judge

# Summarise the skill profile from those judgements.
python -m lakebench.cli diagnose runs/<run-id>
```

`--model` and `--game` are the keys shown by `list`. Each model is pinned to the
provider route it was evaluated on, because OpenRouter can serve the same model
from different stacks; override with `--provider-only` only if you intend a new
route. `--estimated-cost-budget 20` stops the run when reported spend reaches
that many dollars.

Rollout runs headless and sends registered launch steps to the setup console,
stopping at the first scene before any model call. Add a model or game by adding
one entry in `lakebench/models.py` or `lakebench/games.py`.

`grade --judge` prints the process profile; `diagnose` re-reads it offline.

`python -m lakebench run --mode probe` opens the game for manual launch and crop
verification and makes **no model API calls**.

Spending: an API key is the authorization for your own spend. The tool records
what OpenRouter reports per request and stops at `--estimated-cost-budget` if you
set one. Nothing here is a billing guarantee.

## Documentation

- **[Rubrics](RUBRICS.md):** what is scored, the per-dimension anchors, and the scoring formula.
- **[Usage](docs/USAGE.md):** setup, action schema, artifacts, recovery, and offline scoring.
- **[Status and next steps](HANDOFF.md):** what is complete, provisional, or blocked.
- **[Reports](reports/README.md):** development evidence; not a final ranking.
- **[Models and games](lakebench/models.py):** the pinned model registry; games live in [lakebench/games.py](lakebench/games.py).

## Related work

Close comparators include [FlashAdventure](https://github.com/ahnjaewoo/FlashAdventure),
[LongPuzzleBench](https://github.com/bingozhang-verapraxis/LongPuzzleBench),
[GameWorld](https://github.com/gameworld-project/gameworld), and
[WebGames](https://github.com/convergence-ai/webgames). LakeBench focuses on one
narrative-puzzle family; it does not claim to be the first GUI-game benchmark.

---

Independent research project; not affiliated with Rusty Lake. Game binaries/media,
private trajectories, browser storage, and credentials are not distributed here.
Use an authorized game-access route. Do not expose evaluator criteria or solutions
to a player during a blind evaluation.
