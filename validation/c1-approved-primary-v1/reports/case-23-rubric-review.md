# Case 23 rubric and timing review

Status: evaluator-only draft, not frozen, not a scored model result.

## Evidence boundaries

The official walkthrough landing page links an embedded video. The video could
not be opened through the research tool; no video action count or full-route
verification is claimed. The four AppUnwrapper pages listed in the rubric
provide the written reference. Only their authored walkthrough sections were
used, not reader comments. They describe mobile play, not proof of this SWF's
behavior. Existing local controls establish only the fresh Chapter 1 scene.

## Landmark crosswalk

References below are numbered guide paragraphs, not primitive action counts.

| Chapter/page | Proposed landmark IDs | Guide paragraphs |
| --- | --- | --- |
| 1 | murder_first_paper; murder_bug_key; murder_artist_folder; murder_crossword; investigation_reached | 2 or 6 or 10; 8; 14; 18; 20 plus next-chapter scene |
| 2 | investigation_coffee; investigation_crow; investigation_black_cube; investigation_white_cube; chapel_reached | 7; 6; 9; 12; 14 plus next-chapter scene |
| 3 | chapel_black_cube; chapel_shell; chapel_scissors; chapel_candle; cabin_reached | 3; 4; 6; 7; 10 plus next-chapter scene |
| 4 | cabin_first_gear; cabin_pipes; cabin_gears; cabin_elevator_access; ending | 1–3; 2; 3; 4; 4 and closing completion statement |

The 20 equal-weight landmarks allocate 25 points to each chapter. This is a
proposed reporting convention, not a finding that chapters have equal difficulty.
Alternative routes can skip landmarks; verified completion remains independent.
An inventory item alone cannot prove an unobserved puzzle solution. Correct
assemblies need a reviewed image or a subsequent causal response, not guesses
from coordinates. No solution codes or action sequences belong in player input.

## Timing acceptance check before controlled comparison

The fourth written page explicitly warns of a failure ending when play is too
slow. Thus 1,000 decisions alone cannot establish that the allowed play window
is adequate. Do not invent an exact timer duration from the guide.

Record a model-free reference through the same browser build and input layer.
At the timed chapter, record active elapsed time and compare repeated starts
with declared inserted waits. Verify when the timer starts, what a timeout
looks like, and whether the visible settings menu actually pauses the timer.
Retain the observations, browser/build hash, and successful ending frames.

If inference latency consumes that window, decide explicitly whether the final
benchmark measures real-time agent performance or action-efficient reasoning
under a validated pause mechanism. A pause or changed timing policy is a material
protocol change requiring approval; do not silently apply it or remove Case 23.
Until tested, do not attribute a timing failure to reasoning ability alone.

Native in-game retries retain cumulative decision/time/cost budgets and do not
earn duplicate landmark credit. They are distinct from operator/Slurm recovery.
An unsafe fresh process restart remains a separately labeled attempt, never a
continuation manufactured by combining unrelated game states.

## Remaining checks

- Complete the same-interface model-free route and inspect every milestone.
- Establish audio/timing limitations and fresh-start reproducibility.
- Measure reference decisions; walkthrough paragraphs are not an optimal count.
- Review weights and ending criteria before freezing; never supply this file to players.
