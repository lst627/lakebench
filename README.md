# LakeBench

**A screenshot-based benchmark for agents solving Rusty Lake escape-room games.**

[Quickstart](#quickstart) · [Rubrics](RUBRICS.md) · [Development status](HANDOFF.md)

> **Research prototype.** Five guided reference routes are complete. Rule-based
> outcome detectors, full-trajectory process evaluation, and the final controlled
> protocol are not yet complete. There is no finalized leaderboard.

## The benchmark

Agents explore rooms, collect and combine items, apply earlier clues, and try to
reach the actual ending—not merely declare success.

| Component | Current scope |
| --- | --- |
| **Games** | The Lake · Arles · The Mill · Theatre · Seasons |
| **Observations** | Cropped game screenshots plus the declared action-history/notes condition; DOM, external walkthroughs, game source and internal state are not provided to the player |
| **Actions** | Click, drag, allowed keys, and wait; terminal declarations are recorded separately |
| **Evidence** | Recorded actions, before/after frames, configuration, provenance, and available usage/accounting records |

```text
Game screenshot → agent action → game feedback → recorded trajectory → evaluation
```

## Evaluation

| What we measure | Intended judge | Implementation status |
| --- | --- | --- |
| **Outcomes:** completion and milestone progress | Rule-based, validated per-game detectors | Aggregation exists; detectors are pending. Current annotations are provisional, not automatic ground truth. |
| **Process:** six behavioral dimensions | LLM review, with rule-based aggregation | Pilot tooling exists; full-decision review and independent validation remain unfinished. |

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
python -m lakebench run --mode probe
```

Probe mode opens the default game for manual launch/crop verification and makes
**no model API calls**. See the [usage guide](docs/USAGE.md) for manual controls,
recorded-trajectory scoring, prerequisites, and limitations.

**Unscoped paid player execution is currently locked.** The approved C2 pilot
uses a separate approval-bound launcher; see [status](HANDOFF.md).
Adding an API key alone does not unlock execution. External judge calls have a separate
approval/accounting gate; this README authorizes neither.

## Documentation

- **[Rubrics](RUBRICS.md):** the single current definition of what is scored.
- **[Usage](docs/USAGE.md):** setup, action schema, artifacts, recovery cautions, and offline scoring.
- **[Status and next steps](HANDOFF.md):** what is complete, provisional, or blocked.
- **[Reports](reports/README.md):** reviewed development evidence; not a final ranking.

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
