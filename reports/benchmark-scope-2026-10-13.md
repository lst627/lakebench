# Benchmark scope and measured references — October 13, 2026

**Historical planning snapshot.** The priority order and "next reference" language
below describe October 2026, not the current pipeline. Use the [five-game
registry](../lakebench/games.py), [current results](../README.md#results), and
[limitations](../docs/LIMITATIONS.md#games-outside-the-current-benchmark) for
present scope and status.

**Later priority update:** the [online length check](game-lengths-2026-10-13.md)
supersedes the Seasons-first plan in this earlier snapshot. Use The Lake and
Arles for the pipeline, then The Mill. The owner deferred Case 23, now preserved
at a matching terminal checkpoint after 278 cumulative inputs, not completion.

## Eight-game scope, not a three-game benchmark

The owner approved The Lake, Arles, Seasons, Case 23, The Mill, Birthday,
Theatre, and The Cave on October 11. The Lake/Arles/Case 23 matrix is the
initial two-model C1 development calibration, not a permanent restriction.
Concentrating reference work on that subset delayed coverage of the broader
roster; it is not an owner-imposed exclusion of the other games.

Proceed with model-free references for the other approved games without making
Case 23 completion their gate. Seasons is the next additional reference target,
then The Mill, Birthday, and Theatre. The Cave still requires its
rendering/provenance acceptance check. Preserve and continue Case 23's existing
reference rather than replace it with a fresh attempt. Harvey's Box remains
held out for unresolved audio/timing limitations.

This expands neither spending nor the frozen C1 matrix. Establish the protocol
with inexpensive models first; run the later controlled comparison, including
Opus/gpt-astra, only after its existing approval and validation gates pass.
No benchmark-player API call was made for the new references or this scope update.

## Completed measurements

The [step-count document](reference-step-counts.md) defines the measurement
method, counting unit, restoration accounting, ending checks, and limitations.

Both endings below were captured and visually reviewed on October 12, 2026,
America/Vancouver time. Their full input counts include navigation, inventory
selection, mistakes, correction attempts, drags, and explicit waits. Launcher
setup and repeated restoration inputs are separate. A terminal `done`
declaration is not an executed game input.

| Game | Verified ending | Executed inputs | Composition |
| --- | --- | ---: | --- |
| The Lake | Explicit thank-you screen, standard blue-gem ending | 206 | 201 clicks, 5 waits |
| Arles | Explicit thank-you screen after placing both exit cubes | 428 | 315 clicks, 113 drags |
| Case 23 | No verified whole-game ending yet | Not established | Incomplete; do not quote its partial count as a solution length |
| Seasons, The Mill, Birthday, Theatre, The Cave | No measured complete reference yet | Not established | Planned/held as described above |

**These are demonstrated, unoptimized route lengths—not optimal or clean expert
baselines.** Arles contains substantial painting-color mistakes, missed pickups,
and positioning corrections. Do not silently remove those inputs or treat 428
as the necessary minimum. The Lake's 206-input route combines 103 + 63 + 40
inputs; separate abandoned routes are not added to it.

All 412 before/after image hashes for The Lake and all 856 for Arles passed a
fresh integrity check. Both use Chromium 153.0.8010.12, viewport 1280×900,
crop `(240, 229, 800, 480)`, and 750 ms settling. Arles's declared drag holds
vary and remain in its trace. The Lake includes disclosed restoration of a
reset safe dial; that mechanical repetition is not counted twice.

The machine-readable [reference audit](reference-completions-2026-10-12.json)
records run identities, ending-image hashes, and game-build hashes. Raw images,
browser storage, and copyrighted game binaries remain excluded from GitHub;
these identities point to retained local evidence, not files hosted here.
Original runner summaries are unchanged; this is a separate visual review.

A 1,000-decision model ceiling has not been validated for every game by these
two measurements. Walkthrough-assisted inputs, blind model decisions, human
deliberation, and timing-constrained gameplay are distinct quantities.

## Repository description

The README now describes the multi-game benchmark rather than a Lake-only
harness. The intended short GitHub About description is:

> Screenshot-only benchmark for visual agents on Rusty Lake games.

The separate GitHub About metadata was updated through the authenticated CLI
on Cluster and read back successfully on October 13. Its description is exactly
the sentence above. The repository remains private; no visibility or sharing
setting was changed.
