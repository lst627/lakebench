# Game-length check and short-first pipeline

**Historical prioritization snapshot.** "Next" and "unfinished" below refer to
October 13, 2026. The [current five-game registry](../lakebench/games.py) and
[results](../README.md#results) supersede this work queue; the playtime estimates
are retained as the dated source comparison.

Checked online on **October 13, 2026**, directly in the browser, using
**HowLongToBeat's Main Story estimates for the individual games**. This replaces
the earlier video-duration comparison at the owner's explicit request. Do not
use walkthrough-video length to prioritize the pipeline.

## Same-source comparison

These are suggested human playtimes based on community reports. Use the same
**Main Story** category for every game, not a mixture of Main + Extra,
Completionist, video durations, or times for the entire Cube Escape Collection.
The estimates are approximate, may combine platforms/builds and play styles,
and are not guaranteed blind first-playthrough times or model runtimes.

| Shortest first, approved roster | Suggested Main Story playtime | Pipeline decision |
| --- | ---: | --- |
| [The Lake](https://howlongtobeat.com/game/48358) | **~15 minutes** | First pipeline target; completed reference already available |
| [Arles](https://howlongtobeat.com/game/32485) | **~27 minutes** | Second pipeline target; completed reference already available |
| [The Mill](https://howlongtobeat.com/game/32678) | **~38 minutes** | Shortest unfinished approved target; next additional reference |
| [Birthday](https://howlongtobeat.com/game/36047) | **~42 minutes** | Later expansion |
| [Theatre](https://howlongtobeat.com/game/38900) | **~45 minutes** | Later expansion |
| [Seasons](https://howlongtobeat.com/game/32484) | **~55 minutes** | Later expansion, after the shorter targets |
| [Case 23](https://howlongtobeat.com/game/32487) | **~1 hour** | Deferred by owner; preserve existing reference |
| [The Cave](https://howlongtobeat.com/game/49446) | **~1½ hours** | Later; existing fidelity/provenance hold remains |

The search tool could not retrieve HowLongToBeat, but the website was accessible
through the browser. The values and individual-game links above were read from
its live game cards. The [machine-readable record](suggested-playtimes-2026-10-13.json)
preserves the category, source links, displayed values and normalized minutes.

[Harvey's Box](https://howlongtobeat.com/game/32486) is about **32 minutes**, but
it is outside the approved eight-game roster and retains its unresolved
audio/timing hold. Its short suggested playtime does not remove that gate.

## Decision

**There is no three-game limit. Suggested playtime determines development
order, not a cap on coverage.** The active order is:

**The Lake → Arles → The Mill → Birthday → Theatre → Seasons.**

Reuse the two completed references and continue adding games beyond the third;
do not stop pipeline development after The Mill. All eight approved games remain
in the planned scope. Case 23 is temporarily deferred by the owner, and The Cave
retains its acceptance hold; neither is silently removed from the benchmark.
Harvey's Box retains its separate, pre-existing hold outside that roster.

For future sessions, retain this dated playtime snapshot and its per-game source
links in the [machine-readable record](suggested-playtimes-2026-10-13.json).
Keep [measured reference inputs](reference-step-counts.md) and their
[verification audit](reference-completions-2026-10-12.json) separate from suggested
human playtimes. New dated measurements must not overwrite historical results.

The already measured Lake/Arles routes remain 206/428 executed inputs,
respectively; they include mistakes and are not optimal baselines. Suggested
human playtime is only for target selection. Determine action budgets from
recorded completed references and calibrated exploration allowances, not an
assumed conversion from human minutes to model actions.
No new paid model call or change to the frozen C1 matrix follows from this
shortlisting decision.

## Preserved Case 23 checkpoint

Case 23 was deliberately stopped at **278 cumulative inputs** (207 prior + 71
new), still in Chapter 1, at the owner's request. This is not a completion
count. Latest run:
`runs/local-case23-guided-reference-v1-resume3/20261013T212620Z-9630dcc6`.
The terminal summary is `manual_stop`; checkpoint and log both cover 71 new
inputs, and final browser storage was saved. Its last input frame is
`0070-after.png`. The symbol lock, crossword, and telephone conversation are
finished; the body transformation is approaching the ceiling clue. Resume from
this saved state only when the owner returns to Case 23, with visual verification.
