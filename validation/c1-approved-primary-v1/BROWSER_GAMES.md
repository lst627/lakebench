# Rusty Lake browser candidates

## Approved game scope — 2026-10-11

The owner approved the eight-game planned roster: **The Lake, Arles, Seasons,
Case 23, The Mill, Birthday, Theatre, and The Cave**. Approval covers game
selection, not spending or completed compatibility checks. The authoritative
approval record is `experiments/approved-game-roster.json`.

The Lake, Arles, Seasons, Case 23, and The Mill have fresh-start/navigation evidence;
Birthday, Theatre, and The Cave still need those checks and game-specific rubrics.
All eight still require full-route/ending and sensory/timing review. Harvey's Box
remains held out under its existing audio/timing limitation, not silently added.

Case 23's Chapter 1 start, right/left navigation, and scene-object zoom were
visually checked in the browser build. This does not validate later chapters,
timing behavior, or its ending. Evidence: `runs/protocol-v4-preflight/case23-control-audit.json`.

The Mill starts through its unlocked living-room selector. Its initial machinery
view and right/left navigation were checked with empty inventory. Object-puzzle
interaction and later areas remain unverified. Evidence:
`runs/protocol-v4-preflight/mill-control-audit.json`.

## Matched Arles input control — 2026-10-11

Three identical model-free title clicks produced the same outcomes locally and
on CPU-only Cluster: the first two stayed on the title and the third entered the
intro. Browser version, viewport/crop, action objects, and game SWF hash match.
This is narrow evidence against a Cluster-specific cause for those title-click
failures, not proof of full-game equivalence or a coordinate-offset diagnosis.
See `reports/local-cluster-control.md` for exact inputs, artifacts, and limitations.

## Model-free Cluster control — 2026-10-11

A separate Harvey's Box control recorded a crop-relative click at (358, 293)
followed by a 2500 ms wait. The second recorded after-frame shows the interior
fish/glass scene. This confirms a working launch sequence on Cluster without any
model calls. It does not establish full-game compatibility or a matched
local-versus-remote comparison. The measured model-blocked trial is preserved
unchanged; this control is not a recovery of that trial. See
`reports/batch-status-2026-10-11.md` for the scheduler and artifact distinction.

## Cluster validation update — 2026-10-10

The Lake, Arles, and Harvey's Box reached visually verified fresh title screens
in the CPU-only Cluster Playwright/Ruffle environment. Arles additionally has a
recorded in-game sequence: navigation, opening a table view, and collection of an
absinthe spoon, painting fragments, and a sugar cube. This verifies basic mouse
control and inventory interaction, not every puzzle or ending.

Harvey's Box also reached its interior in a recorded model run, with navigation
among the fish/glass, fruit, and paper views and collection of a paper fragment.
This verifies basic controls only.

Harvey's Box includes music and a timed final interaction. The current track
provides screenshots only and leaves game time running during model calls; do not
generalize its failures to full audiovisual or latency-free play. Its complete
browser ending has not been verified by this pilot.

Some simultaneous page loads returned HTTP 429. Launches are now staggered and
visually checked; rate-limited attempts are retained as infrastructure failures
before any gameplay calls. An HTTP success or title screenshot alone is not proof
of full-game compatibility. Current model trials and final scoring remain separate
from these access checks.

## Earlier discovery

Launch checks performed with Chromium and the Newgrounds/Ruffle player on 2026-10-07 (local time). These checks reached the title menu only; they do not establish that every puzzle or ending is compatible with the emulator or the screenshot-only harness.

| Game | Developer upload | Check |
| --- | --- | --- |
| Cube Escape: Arles | https://www.newgrounds.com/portal/view/659187 | Title menu visually verified |
| Cube Escape: Seasons | https://www.newgrounds.com/portal/view/657567 | Title menu visually verified |
| Cube Escape: Harvey's Box | https://www.newgrounds.com/portal/view/660098 | Title menu visually verified |
| Cube Escape: Case 23 | https://www.newgrounds.com/portal/view/661829 | Developer listing verified; launch untested |
| Cube Escape: The Mill | https://www.newgrounds.com/portal/view/663439 | Developer listing verified; launch untested |
| Cube Escape: Birthday | https://www.newgrounds.com/portal/view/671000 | Developer listing verified; launch untested |
| Cube Escape: Theatre | https://www.newgrounds.com/portal/view/673777 | Developer listing verified; launch untested |
| Cube Escape: The Cave | https://www.newgrounds.com/portal/view/691196 | Developer listing verified; launch untested |

Developer catalogue: https://rustylake.newgrounds.com/games/

Use the existing harness with the appropriate `--url`. Recheck the crop at the fixed viewport, launch controls, and any audio-dependent puzzles before a scored model run. Current observations include screenshots only, with no audio. No model API calls were made for these launch checks.

Screenshots are in `runs/browser-game-launch-checks/`:
- `arles-final-title.png`
- `seasons-final-title.png`
- `harveys-box-title-check.png`
