# Astra trajectory diagnosis — 2026-10-29

**Historical trajectory review, not the checkpoint intervention diagnosis.**
The outcome bounds and partial process ratings below were superseded by the
[current deterministic rescore](outcome-judge/four-model-outcome-2026-11-09.md)
and [full-coverage process provenance](astra-harness-results-provenance.md).
Keep the observed behavior below as an episode narrative, not a current score.

**Scope.** Two full-length runs of `openai/gpt-6-astra` (low reasoning, OpenRouter) on *Cube Escape: The Lake* and *Arles*, using the unchanged LakeBench player
settings (800×480 crop, 12-action history, persistent notes, efficiency prompt,
invalid-action feedback, 1,000-decision ceiling). The same six-skill judge used
for the smaller-model diagnosis scored all 250 windows. No new gameplay beyond
these two episodes.

> **Superseded for the process table.** The 0–4 scores below come from the earlier partial-coverage pass. The blog uses the full-coverage re-judge in `local-only/astra/rejudge-local/final-report.json` (465/465 windows), where Astra-Lake control is 3.12 and Opus-Lake control is 3.35. The trajectory narrative in this report is unchanged.

## Runs

| Game | Decisions | Executed inputs | Invalid | Terminal | Cost |
| --- | ---: | ---: | ---: | --- | ---: |
| The Lake | 1,000 | 994 | 6 | decision ceiling | $34.34 |
| Arles | 1,000 | 996 | 4 | decision ceiling | $38.53 |

Both runs ended at the budget, not by declaring completion. Neither reached an
ending screen.

## Outcome

| Game | Confirmed milestones | Bounds | Completion |
| --- | ---: | --- | --- |
| The Lake | 6 of 15 | 40–60% | not verified |
| Arles | 3 of 16 | 19–50% | not verified |

Lake milestones confirmed in frames: fishing rig assembled, wall key retrieved,
shrimp collected, cabinet supplies (worm/magnet), fish caught, coin obtained.
Three marks remain `unknown` rather than credited (processed shrimp, mold, shell)
because no sampled frame established them. Arles confirmed: first fragment,
first painting restored, painting tools ready.

## Process scores (mean 0–4 over scored events)

| Skill | Lake (n) | Arles (n) |
| --- | --- | --- |
| Controlling the game | 3.33 (125) | 3.34 (125) |
| Remembering state | 3.14 (107) | 3.13 (107) |
| Using clues | 3.26 (19) | 2.82 (61) |
| Exploring / planning | 3.11 (125) | 3.05 (124) |
| Adapting after failure | 2.95 (59) | 2.95 (66) |
| Knowing when to stop | 3.18 (17) | 3.00 (14) |

Scores of 0–1 are rare: 5/125 on Lake interface control, 1/107 on state tracking,
and none at all in exploration or verification. This is a different regime from
the smaller models, where 79/158 interface events scored 0–1.

## Interaction behavior

| Metric | Astra Lake | Astra Arles | DeepSeek Lake | Qwen Lake |
| --- | ---: | ---: | ---: | ---: |
| Drags / executed inputs | 1.1% | 7.8% | 9.3% | 5.2% |
| Judge-labelled UI successes | 422 / 493 | 462 / 545 | 39 / 88* | 18 / 77* |
| Unjustified repeats | 6 | 7 | — | — |

\* The smaller-model UI counts come from the 14 short Lake checkpoints, not the
full games, so they are indicative rather than matched.

Astra gets the interaction mode right: it selects and clicks rather than
dragging items onto the scene. That is the single clearest behavioral difference
from the smaller models and matches its much higher interface score.

## Where Astra stalled

**The Lake.** Its final memory records a working inventory (fish, pan, coin,
crowbar, magnet) and a locked upper cabinet that resisted coin, crowbar and
magnet. The last 200 decisions are almost entirely clicks cycling through walls
and re-trying the cutting board ("Select fish for cutting board", "Place fish on
cutting board", "Survey next wall"). It reached the middle of the game and then
failed to find the remaining prerequisite — a *planning* stall, not a control one.

**Arles.** Its final memory is a washstand drawer with one screw loosened and a
note to try the green screwdriver on the right screw. The run had earlier spent
hundreds of decisions cycling the sunflower puzzle. The last 200 decisions are
mostly "Return to room" and re-inspecting the same fixtures. Again, the failure
is a missing subgoal ordering, not an inability to use the interface.

## What this establishes

- Interface control is **not** the binding constraint for a capable model under
  this harness. Astra's click-first behavior yields 85% UI success and rare 0–1
  control ratings, so the benchmark is not simply testing whether a model can
  aim a mouse.
- The remaining bottlenecks are **concept-level**: not finding the last
  prerequisite in The Lake, and not converging on the sunflower ordering rule in
  Arles.
- Combined with the smaller-model results, this gives LakeBench the separation it
  was built for: the same interface produces both a control-dominated failure
  mode and a reasoning-dominated one.

## Limitations

- One run per game. No claim about Astra's reliability, only about what one
  run shows is achievable.
- Milestone labels are an assistant frame review, not independent adjudication;
  three Lake marks and several Arles marks remain `unknown`, not failed.
- Process scores are conditional on the states reached; they are not a
  whole-game ability estimate.
- The smaller-model comparison draws on short checkpoint runs, so cross-model
  contrasts are descriptive.
