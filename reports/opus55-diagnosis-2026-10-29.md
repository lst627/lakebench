# Claude Opus 5.5 trajectory diagnosis — 2026-10-29

**Historical trajectory review, not the checkpoint intervention diagnosis.**
The outcome bounds and earlier process ratings below were superseded by the
[current deterministic rescore](outcome-judge/four-model-outcome-2026-11-09.md).
Keep the observed behavior below as an episode narrative, not a current score.

**Scope.** Two full-length runs of `anthropic/claude-opus-5.5` (low reasoning, Anthropic routing via OpenRouter) on *Cube Escape: The Lake* and *Arles*, using the unchanged
LakeBench player settings. The same six-skill judge scored the windows.

> **Superseded for the process table.** The 0–4 scores below come from the earlier partial-coverage pass. The blog uses the full-coverage re-judge in `local-only/astra/rejudge-local/final-report.json` (465/465 windows), where Astra-Lake control is 3.12 and Opus-Lake control is 3.35. The trajectory narrative in this report is unchanged.

## Runs

| Game | Decisions | Executed | Invalid | Terminal | Cost |
| --- | ---: | ---: | ---: | --- | ---: |
| The Lake | 718 | 710 | 7 | model-declared `blocked` | $13.43 |
| Arles | 1,000 | 957 | 43 | decision ceiling | $19.67 |

## Outcome

| Game | Confirmed milestones | Bounds |
| --- | ---: | --- |
| The Lake | 6 of 15 | 40–67% |
| Arles | 4 of 16 | 25–50% |

The Lake reached fishing rig, wall key, shrimp, cabinet supplies, fish, coin — then
stopped at a four-digit safe whose code lives in a *different game*
(*Cube Escape: Seasons*). It reported `blocked` rather than claiming completion,
which is the correct behavior for an out-of-game requirement.

Arles restored one portrait and had painting tools ready but never solved the
sunflower arrangement.

## Process scores (mean 0–4)

| Skill | Lake | Arles |
| --- | ---: | ---: |
| Controlling the game | **3.48** | 2.57 |
| Remembering state | 3.21 | 2.77 |
| Using clues | 2.90 | 2.84 |
| Exploring / planning | 3.12 | 2.70 |
| Adapting after failure | 2.96 | **2.23** |
| Knowing when to stop | **3.33** | 2.90 |

## The Lake and Arles diverge

On The Lake, Opus is the strongest model measured: highest interface control
(3.48, with only 2 of 90 events at 0–1), highest verification (3.33), and the
lowest drag rate of any run (0.4% — 699 clicks, 3 drags). It behaves like a model
that fully understands the interface.

On Arles the same model degrades sharply: 43 invalid actions, 52 identical clicks
at one coordinate, interface control 2.57 with 28/125 events at 0–1, and error
recovery 2.23 with 29/104 at 0–1 and 109 unjustified repeats. This is a
**control-collapse under a hard puzzle**, not a reasoning stall — the opposite of
Astra, whose Arles failure was clean but reached fewer items.

## Cross-model position

| | Lake milestones | Lake interface | Lake recovery | Drag share (Lake) |
| --- | ---: | ---: | ---: | ---: |
| DeepSeek/Qwen (checkpoints) | 0/15 | 1.56 / 1.97 | 1.25 / 1.53 | 9.3% / 5.2% |
| Astra | 6/15 | 3.33 | 2.95 | 1.1% |
| **Opus 5.5** | **6/15** | **3.48** | 2.96 | **0.4%** |

Opus ties Astra on Lake milestones with marginally better control, and it is the
only run that stopped for a *legitimate* out-of-game reason instead of exhausting
the budget.

## Coverage

All 215 of 215 judge packets validated, full coverage of 718 Lake and 1,000
Arles decisions. One Arles window (decisions 881–888) was first rejected by the
provider with HTTP 400 `INVALID_ARGUMENT`; it was rerun successfully under a
separate reviewer identity and ledger, and the charged reservation for the failed
attempt was reconciled at its full $0.20 rather than assumed free.

## Limitations

- One run per game. Arles' control collapse may be episode-specific.
- Milestone labels are assistant frame review, not independent adjudication;
  several Lake and Arles marks remain `unknown` rather than failed.
- Opus consumed fewer decisions on Lake (718) than Astra (1,000), so equal
  milestone counts are not equal efficiency.
