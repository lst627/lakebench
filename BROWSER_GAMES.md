# Historical browser launch checks

This is a candidate-game compatibility record, not the scored LakeBench roster. The current five games are [registered here](lakebench/games.py); Harvey's Box is excluded because its audio and timing requirements have not been validated for the screenshot-only interface.

Launch checks were performed with Chromium and the Newgrounds/Ruffle player on 2026-10-07 (local time). They reached the title menu only; they did not establish that every puzzle or ending works with the emulator or harness.

| Game | Developer upload | Check |
| --- | --- | --- |
| Cube Escape: Arles | https://www.newgrounds.com/portal/view/659187 | Title menu visually verified |
| Cube Escape: Seasons | https://www.newgrounds.com/portal/view/657567 | Title menu visually verified |
| Cube Escape: Harvey's Box | https://www.newgrounds.com/portal/view/660098 | Title menu visually verified; excluded from scored roster |
| Cube Escape: Case 23 | https://www.newgrounds.com/portal/view/661829 | Developer listing verified; launch untested |
| Cube Escape: The Mill | https://www.newgrounds.com/portal/view/663439 | Developer listing verified; launch untested |
| Cube Escape: Birthday | https://www.newgrounds.com/portal/view/671000 | Developer listing verified; launch untested |
| Cube Escape: Theatre | https://www.newgrounds.com/portal/view/673777 | Developer listing verified; launch untested |
| Cube Escape: The Cave | https://www.newgrounds.com/portal/view/691196 | Developer listing verified; launch untested |

Developer catalogue: https://rustylake.newgrounds.com/games/

Before adding any candidate to the benchmark, recheck the crop, launch controls, and audio-dependent puzzles. These checks captured screenshots only and made no model API calls.

Screenshots are in `runs/browser-game-launch-checks/`:
- `arles-final-title.png`
- `seasons-final-title.png`
- `harveys-box-title-check.png`
