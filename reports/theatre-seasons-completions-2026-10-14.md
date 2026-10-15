# Theatre and Seasons completed references

Both recorded references reached their original-release endings on October 14,
2026. Every executed input remains counted, including failed interactions,
inventory selections, navigation, corrections, and explicit waits.

| Measurement | Theatre | Seasons |
| --- | ---: | ---: |
| Inputs through verified ending | **617** | **781** |
| Total recorded inputs | **618** | **781** |
| Post-ending inputs | 1 | 0 |
| Clicks | 528 | 768 |
| Drags | 77 | 3 |
| Explicit waits | 13 | 10 |
| Before/after image hashes verified | 1,236 | 1,562 |
| Hash failures | 0 | 0 |
| Benchmark-player API calls | 0 | 0 |

These are AI-operated, walkthrough-assisted, unoptimized routes. They are not
minimum solution lengths or blind model results. No benchmark-player API calls
does **not** mean the references were free of model assistance. In addition to
the AI operator, Theatre used a BFS solver on manually transcribed sliding
boards and published puzzle codes. Neither result freezes a scoring rubric or
authorizes a paid comparison.

## Ending evidence and ancestry

Theatre: **100 + 124 + 394 = 618** recorded inputs. The accepted ending is the
Rusty Lake end card after the final elevator ascent, at cumulative input **617**
(`ref-theatre-resume3-20261014/20261014T072449Z-ae7f54f5/0392-after.png`).
Input 618 clicked Continue and returned to the title. That recorded click is
retained separately from the count through the ending.

Seasons: **308 + 473 = 781** inputs. Summer completed at 320, Fall at 397, and
Winter's initial chapter at 486. The final return sequence planted the seed,
freed Harvey, changed the Summer pipe, lit the candles, prepared all four
mixtures, and activated the Spring phone. The ending is the explicit **“the
end?”** screen showing the woman in the window beside the tree, at input 781
(`ref-seasons-resume2-20261014/20261014T185210Z-600d3e44/0472-after.png`).
All container-placement corrections remain counted.

Those paths identify private evidence, not media included in this repository.
The [Theatre audit](reference-completion-theatre-2026-10-14.json) and
[Seasons audit](reference-completion-seasons-2026-10-14.json) preserve segment
counts, checkpoint agreement, ending hashes, build hashes, input types, and
limitations. Every logged before/after screenshot hash matched. The final
manual workers were stopped with `q`; their original summaries remain
`manual_stop` with null automated completion verification. Visual ending review
is recorded separately. Neither browser job remains active.

## Recovery and assistance limitations

Launcher setup and restoration of already-recorded progress were recorded
separately and excluded from new input counts. Failed restorations are retained
outside the accepted ancestry. Original traces were not rewritten.

Theatre's first accepted continuation loaded at original input 76; setup replayed
77–100 before new measurements. The next save restored before Mr Owl's dialogue;
setup recovered the already-recorded Lady scene, including a navigation correction
after a timing mismatch. Inventory positions compacted. An invalid 12,000 ms wait
ended the middle segment without executing that request; it is not counted.

Seasons restored the completed Summer puzzle state to the fireplace room. Setup
returned to the recorded dresser close-up and reopened the top drawer before
new input 309. The missing Summer photo was behind the dresser; prior unsuccessful
drawer searches remain in the original 308 inputs.

Restoration omitted historical deliberation and used 1,000 ms setup settling
instead of the recorded 750 ms. No timing-equivalent replay is claimed. Summed
recorded session time is approximately 4.27 hours for Theatre and 3.72 hours
for Seasons, including operator deliberation/idle time but excluding restoration
and gaps between sessions. These are not controlled completion-time measurements.

Theatre used published cabinet codes and the memory-door code before revealing
all four white-cube clue panels. All four white cubes were placed, but their clue
panels were bypassed; the black-cube portrait advanced the final act. This is an
open-book shortcut, not verified coverage of every optional clue interaction.

Both games used Chromium 153.0.8010.12, viewport 1280×900, crop
(240, 229, 800, 480), and 750 ms settling. The exact SWF hash was identical
across each game's accepted segments. No audio observations were recorded.
See the [counting method](reference-step-counts.md).

## Sources consulted

- [Detailed Cube Escape walkthrough](https://steamcommunity.com/sharedfiles/filedetails/?id=3039174546)
- [Theatre guide](https://steamcommunity.com/sharedfiles/filedetails/?id=2793231556)
- [Seasons guide](https://steamcommunity.com/sharedfiles/filedetails/?id=2789358629)
- [Original Seasons discussion](https://www.escapegames24.com/2015/05/cube-escape-seasons-walkthrough.html)
- [Original Theatre discussion](https://www.escapegames24.com/2016/04/cube-escape-theatre.html)

The requested AppUnwrapper page returned an access challenge, so accessible
sources were used. Collection walkthrough details were checked against the
original Newgrounds builds; guide descriptions alone were not completion evidence.
