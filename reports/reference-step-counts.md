# Guided-reference step counts

Updated: **October 14, 2026 (America/Vancouver)**. The Lake and Arles
finished on October 12; The Mill finished on October 13; Theatre and Seasons
finished on October 14.

## Current measurements

| Game | Recorded inputs through verified ending | Status |
| --- | ---: | --- |
| Cube Escape: The Lake | **206** | Completed; standard blue-gem ending |
| Cube Escape: Arles | **428** | Completed; both cubes placed and exit entered |
| Cube Escape: Seasons | **781** | Completed; explicit “the end?” window/tree screen |
| Cube Escape: Case 23 | — | Deferred by owner; 278-input partial trace preserved, not a completion count |
| Cube Escape: The Mill | **495** | Completed; explicit thank-you screen after parrot release |
| Cube Escape: Birthday | — | Deferred from core development; 257-input partial trace preserved, not a completion count |
| Cube Escape: Theatre | **617** | Completed; elevator/end card; **618 total** including one post-ending click |
| Cube Escape: The Cave | — | Complete reference not measured; fidelity/provenance hold |

**These are lengths of actual, walkthrough-assisted, unoptimized routes. They
are not the minimum number of steps needed to solve the games.** All retain
mistakes; Arles includes substantial painting corrections and unnecessary
interactions. A clean, optimized reference length has not been established.
The Mill includes crane-control corrections and missed inputs. An unfinished
run's partial count is never presented as a completion count.

The [online length check](game-lengths-2026-10-13.md) records the earlier short-first
selection order, not current execution priority. Core development now uses the
five completed games: The Lake, Arles, The Mill, Theatre and Seasons. Birthday
and Case 23 are deferred; The Cave remains held. Suggested human Main Story
playtimes are used for shortlisting, not as a replacement for this actual-input
measurement method. Video duration is not the selection criterion. Birthday's
[deferral audit](birthday-reference-deferral-2026-10-14.json) preserves **257
inputs and 514 verified image hashes**, with no ending. Do not automatically
resume it. The earlier 146-input checkpoint remains a historical record.

## Method for determining the count

### 1. Fix the game and starting state

Record the game URL and downloaded SWF hash, browser version, viewport, crop,
and input/settling settings. Visually verify the declared first playable scene
and inventory before beginning the counter. Launcher and title-screen setup is
excluded. Theatre includes its interactive elevator introduction in the count.
Other games require their own declared start; an interactive elevator or
in-game introduction must not be silently treated as launcher setup.

These five measurements use Chromium **153.0.8010.12**, a **1280×900** viewport,
crop **(240, 229, 800, 480)**, and **750 ms** post-input settling. Exact click
and drag holds remain in the action logs.

### 2. Use a walkthrough as guidance, not as a step counter

The reference operator can consult walkthroughs and translate their instructions
into concrete inputs in the actual browser build. A numbered walkthrough item
may require many navigation clicks, inventory selections, dial changes, or
drags. Its paragraph count or video duration is **not** the reference length.
Verify each important transition in the game instead of assuming that a guide's
coordinate, picture, or result matches this build.

This is an open-book development reference, not a blind model evaluation.
Walkthroughs, solutions, and evaluator rubrics must not be supplied to benchmark
players. No benchmark-player API requests were made for these references.
Theatre and Seasons were AI-operated; Theatre also used a sliding-board BFS
solver and published codes. Zero player API calls does not mean no AI assistance.

### 3. Count executed harness inputs

One step is one executed high-level game input:

| Input | Count |
| --- | ---: |
| Click, including room navigation, item pickup, inventory selection or scrolling | 1 |
| Drag from its recorded start to end, including its internal mouse movements | 1 |
| Explicit game-key action | 1 |
| Explicit wait action, with its duration recorded | 1 |
| Missed, redundant, or unproductive executed input | 1 |
| Automatic settling after an input or operator deliberation | 0 additional inputs |
| Terminal `done` declaration | Recorded separately, not an executed game input |
| Terminal manual `q` command | Recorded separately, not an executed game input |

Every counted input has a `steps.jsonl` record and before/after screenshots.
This is action-level accounting, not a count of low-level mouse events or
seconds. Do not subtract mistakes afterward to manufacture an optimized result.

### 4. Preserve the count through interruptions

Follow the full reference ancestry and sum new executed inputs from each accepted
continuation. Never reset the counter on a new process, machine, or Slurm job.
Mechanical replay used only to restore an already recorded state is restoration
overhead, logged separately and not counted twice. It cannot hide new puzzle
solving: the restored inventory and puzzle state must pass visual verification
before any new measured input is released.

The Lake's route is **103 + 63 + 40 = 206** inputs. The earlier abandoned route
and rejected restoration attempts are not extra segments of that route.
Elapsed-time uncertainties and restoration changes remain documented; these
records are not a controlled completion-time measurement.

The Mill's route is **195 + 300 = 495** inputs. An invalid 6000 ms wait stopped
the first worker before that request executed. The terminal browser checkpoint
had 195 inputs, but the game's own restored save lacked the basement progress.
The continuation restored only that already-recorded missing portion, verified
inventory, duck/plant and low-water state, then resumed at input 196. Its **43
launch/recovery inputs** remain separately recorded, as do the original eight
launcher inputs. They are not new solution progress and are not counted twice.
The original operator deliberation was not reproduced during restoration;
neither timing equivalence nor a pixel-identical restore is claimed.

Theatre's accepted ancestry is **100 + 124 + 394 = 618**, with its ending at
617 and one post-ending click retained. Seasons is **308 + 473 = 781**.
See their [completion and recovery report](theatre-seasons-completions-2026-10-14.md)
for failed restorations, setup replay, timing limitations, and assistance.

### 5. Require explicit ending evidence

Continue until the accepted ending is visibly established. A `done` claim,
high progress score, ominous animation, or intermediate chapter ending is not
enough. The Lake, Arles, and The Mill display explicit **thank-you-for-playing**
screens. Theatre ends at the post-elevator Rusty Lake card; Seasons displays
**“the end?”** after the final Spring phone and tree/window transition.
The Lake result is the standard ending, not the alternate ending requiring a
code from Seasons. Case 23 requires the whole-game ending after Chapter 4.

### 6. Audit the trace and publish the result

Recompute the input total from the recorded, executed, non-terminal actions;
check it against segment counters and ancestry. Verify the SHA-256 of every
recorded before/after image and retain the ending-image and game-build hashes.
Any uncertain execution or unexplained missing evidence must be reconciled,
not silently dropped from the count.

| Audit | The Lake | Arles | The Mill |
| --- | ---: | ---: | ---: |
| Clicks | 201 | 315 | 474 |
| Drags | 0 | 113 | 3 |
| Explicit waits | 5 | 0 | 18 |
| **Executed inputs** | **206** | **428** | **495** |
| Separate terminal declarations | 1 | 1 | 1 |
| Verified before/after image hashes | 412 | 856 | 990 |
| Image-hash failures | 0 | 0 | 0 |

| Audit | Theatre | Seasons |
| --- | ---: | ---: |
| Clicks | 528 | 768 |
| Drags | 77 | 3 |
| Explicit waits | 13 | 10 |
| **Executed inputs** | **618** | **781** |
| **Inputs through ending** | **617** | **781** |
| Post-ending inputs | 1 | 0 |
| Separate terminal `q` declarations | 2 | 2 |
| Verified before/after image hashes | 1,236 | 1,562 |
| Image-hash failures | 0 | 0 |

The [Theatre audit](reference-completion-theatre-2026-10-14.json) and
[Seasons audit](reference-completion-seasons-2026-10-14.json) retain all accepted
segments. Their final runner status is `manual_stop`; visual verification is a
separate review and does not rewrite the original automated-verification field.

The [Lake/Arles audit](reference-completions-2026-10-12.json) and
[Mill audit](reference-completion-mill-2026-10-13.json) contain segment identities,
ending hashes, and build hashes. The
[scope/reference report](benchmark-scope-2026-10-13.md) explains the eight-game
scope and limitations. Original runner summaries are preserved; the ending
review is a separate record. Raw screenshots, browser saves, and game binaries
remain in private evidence storage, not this GitHub repository.

## Relationship to model budgets

The reference counts executed game inputs. A model's **returned-decision** budget
can additionally count invalid responses and terminal declarations. Keep those
units explicit rather than silently equating them. These five unoptimized
references alone do not validate a universal 1,000-decision ceiling, an optimal
efficiency denominator, or every game's timing/accessibility conditions.
Future optimized references must be recorded and completed separately, not
produced by deleting inconvenient inputs from these traces.

The Mill's moving duck/crane and timed memory reveals also require explicit
latency/observation conditions. A completed guided reference is not a frozen
performance rubric or authorization for a new paid model batch.
