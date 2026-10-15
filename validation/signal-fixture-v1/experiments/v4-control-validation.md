# V4 model-free control validation — incomplete

This is preparation evidence, not approval of the protocol, games, rubrics, or spending.
Recorded on October 11, 2026. No paid model requests were made in these controls.

**Current result:** The Lake, Arles, and Seasons each have a reviewed fresh
first-scene image and a passing three-action manual-control audit. This establishes
only starting-state and basic input/observation evidence, not full-game completion,
audio independence, frozen rubrics, or permission to run the proposed matrix.

Case 23 now also passes this narrow start/control check. Run
`20261011T230315Z-63b6dd84` in CPU-only job `41738751` reached the fresh Chapter 1
murder scene with empty visible inventory. Inputs `(680,235)`, `(22,235)`, and
`(350,410)`, each held 500 ms, respectively navigated right, returned left, and
zoomed into the scene object. All three after-frames were reviewed. The job
completed with 2 CPUs/8 GB and no GPUs; its audit checked six image hashes with no
issues, no model responses, and no recorded model cost. The game resource hash is
`960585c173f25a24710c968ad8f06b0e76122544153f6016b2eade879a914277`.
The private export is under
`runs/protocol-v4-preflight/controls/v4-case23-start-validation/20261011T230315Z-63b6dd84/`.
Later chapter, timing, and ending validation remain pending.

The Mill has now passed fresh-start/crop/navigation checks in run
`20261011T235027Z-7698d2a7`, CPU-only job `41740332`. Setup chose the unlocked
living-room area without puzzle interaction. `(680,235)` moved to the
cabinet/metal-door view and `(22,235)` returned to the initial machinery view.
The third input `(360,220)` on the machine face produced no confirmed visible
state change; it is retained but is **not** evidence of working object-puzzle
interaction. All inputs used 500 ms holds and the standard 750 ms settle.
The trace passed the six-image-hash audit with zero model responses. Resource
SHA-256: `5acbfde895e35d5d45585ea92d9bcfb0442c2b25a96344f91642670dd54709ef`.
The private export is under
`runs/protocol-v4-preflight/controls/v4-mill-start-validation/20261011T235027Z-7698d2a7/`.
No full-game, ending, or audio/timing compatibility claim follows from this check.

## The Lake

- CPU job `41734804`, node `n3014`: scheduler `COMPLETED`, exit `0:0`, elapsed `00:18:17`; allocation 2 CPUs, 8 GB, no GPU allocation.
- Run `20261011T204546Z-2413926a`, exported privately under `runs/protocol-v4-preflight/controls/v4-lake-start-validation/`.
- Setup frame `setup-0006.png` visually reviewed before sending `ready`: first cabin room, fishing rod still present, closed furniture, empty visible inventory.
- Three crop-relative manual clicks, each held 500 ms: `(680,235)` navigated right to the window/stool wall; `(22,235)` returned to the initial room; `(248,310)` opened the table close-up. Each acknowledged after-frame was visually reviewed. Inventory stayed empty.
- Observation crop `(240,229,800,480)` includes the scene and inventory. Browser `153.0.8010.12`; fresh browser context; audio observations disabled.
- Loaded SWF SHA-256: `2919f42c4d4c4cf25b2eb2e15880baab9078d2d70f1bfb173b5927cff48abdf7`.
- Local `audit_run` passed: 3 steps/actions, 6 image hashes checked, 0 responses, 0 recorded cost, no issues or warnings.
- Harness status `action_budget` refers to the three-action manual control budget, NOT game completion or a 1,000-decision model trial.

## Arles — original failed input-delivery attempt

- CPU job `41734853`, node `n3012`, run `20261011T205128Z-74e62e05` was still scheduler `RUNNING` at elapsed `00:15:24`, with 2 CPUs and 8 GB, no GPU allocation.
- Initial setup screenshot showed the Newgrounds launcher, not a playable scene. No fresh playable state has been verified for this run.
- The first launch click failed before writing: nonblocking FIFO open returned `ENXIO`. The chained wait and collector were therefore not executed.
- A node-local process inspection confirmed the manual harness was present and its input descriptor pointed to the expected FIFO. Device/inode matched the named FIFO (`37`, `4018080291`).
- One direct attempt through that verified process input descriptor also failed at open with `ENXIO`; no click was written by either attempt. Root cause remains unresolved.
- This is a control-channel failure, not a game failure, model outcome, or terminal scheduler event. Do not restart solely from this observation. Recheck scheduler/process state before recovery.

## Runtime protection

- Local and remote `lakebench/config.py` SHA-256 match: `9c7fd48ed80ee9c7c98a15d5adbb4b053cea50afe340ea09859b2a9db30ce3fa`.
- Arles job log reports 86 offline tests passed in 25.519 seconds, including network-denial and actual SDK mock serialization tests.
- Compute-node runtime reported Playwright 1.63.0, OpenAI SDK 3.26.0, httpx2 2.13.1, Pydantic 2.13.5.
- Remote requirements cache provenance is unchanged; matching installed versions do not authorize silently replacing the requirements file or rebuilding its cache.

## Node-local control preparation

The existing Arles run remains on its original shared-filesystem FIFO. A new,
explicit node-local transport is implemented for future v4 validation launches;
it does not migrate or reset that live run. `cluster_control.py --node-local` sends
only to a private `/tmp` endpoint created inside the matching CPU allocation.
It refuses unsafe paths, stale endpoint creation, absent readers, multiline
messages, and non-atomic writes; it never falls back to a second transport.

Eight focused control tests passed both locally and on node `n3012` inside the
existing allocation. The local full suite passed 92 tests in 14.622 seconds
outside the filesystem sandbox; the preceding sandboxed attempt had nine browser
startup errors and is retained separately.

A separate probe `v4-node-local-probe-1` then created the node-local endpoint on
`n3012` under allocation `41734853`, inherited its input into the same
`cluster_python.sh` container runtime, and received exactly `ready` plus newline
from a separate `srun` writer. The receiver printed `CONTAINER_INPUT_VERIFIED`
and both commands exited zero. This verifies container input delivery for the
new transport, not gameplay, full-game validation, or the original FIFO cause.

Future model-free v4 jobs use the node-local transport; older manual jobs and
legacy trial/resume launchers retain their original transport. Do not send a
node-local command to an older shared-FIFO job or resend a command whose delivery
is uncertain. Always collect an acknowledged frame before another gameplay input.

## Remaining gates

### Queued fresh Arles control

Job `41735291` (`v4-arles-start-validation-r2`) is a separately labeled fresh
model-free control using the tested node-local transport. Scheduler verification
at 14:25 Pacific on October 11 showed `PENDING`, reason `Dependency`, with
`afterany:41734853` unfulfilled. The original job remained running at elapsed
`00:35:03`; it was not canceled, restarted, or treated as completed. The dependent
job cannot run concurrently with it.

The queued job requests one node, 2 CPUs, 8 GB, no GPUs, and a one-hour limit on
`ckpt` / `example-account` / `ckpt`. Slurm test-only validation passed before
submission. It first runs the offline suite, then opens a fresh manual Arles
session and waits for visually verified setup. Use `cluster_control.py --node-local`
with this new job and trial ID. It is not a model trial or an equivalent-condition
retry of an earlier paid result. Preserve the original job's terminal artifacts
once it ends; do not create another replacement merely because this job is pending.

The updated retry/accounting source is deployed, but the 106-test full suite has
not yet been verified on Cluster. Scheduler evidence is saved privately in
`runs/protocol-v4-preflight/arles-r2-scheduler.txt`; control job identities are in
`experiments/v4-control-jobs.json`.

### Observed transition after the dependency

The original Arles job `41734853` is now scheduler-terminal: `TIMEOUT`, elapsed
`01:00:27`, reported exit code `0:0`. The scheduler state, not that exit code, is
the stop classification. Its private terminal export is under
`runs/protocol-v4-preflight/controls/v4-arles-start-validation/20261011T205128Z-74e62e05/`.
Only configuration and terminal interruption evidence were exportable: there is
no harness summary or gameplay trace. The earlier launcher screenshot remains in
`runs/protocol-v4-preflight/arles-setup/`. Do not count this as game validation.

The dependent job `41735291` then started on `n3012`, with run
`20261011T215308Z-135f5395`. Its preceding 106-test offline suite passed in
41.484 seconds. Node-local input delivery has now been acknowledged in the actual
manual game harness: a normal five-second wait advanced the setup log to frame 1
and revealed the Arles launcher. Fresh playable-state validation is still pending.
This observed transition supersedes the earlier pending/unverified snapshot; no
additional replacement job was submitted.

### Arles replacement control — completed

- Job `41735291` finished `COMPLETED`, elapsed `00:16:37`, exit `0:0`, with 2 CPUs, 8 GB, and no GPU allocation.
- Private run export: `runs/protocol-v4-preflight/controls/v4-arles-start-validation-r2/20261011T215308Z-135f5395/`.
- Setup frame 8 and the exported `initial.png` show the bed/blue-door room with empty visible inventory. Setup involved only launcher/warning/Continue/Play interactions and ordinary waits; no puzzle inputs preceded `ready`.
- Crop-relative controls, all held 500 ms: `(680,235)` moved to the sunflower/cabinet wall; `(22,235)` returned to the bed/door room; `(214,202)` zoomed into the upper-left incomplete painting. Every acknowledged after-frame was visually reviewed; visible inventory remained empty.
- Arles SWF SHA-256: `4fc8d5516cc44550a23e3ab189faa619e4793b4e36f66924c69cfa4c6b6e1ea8`; browser `153.0.8010.12`; fresh context; no audio observations.
- Local integrity audit passed: 3 actions, 6 image hashes, no issues/warnings, 0 model responses and 0 recorded model cost. The three-action stop is a manual-control budget, not game completion.

### Birthday introductory controls

Private evidence: `runs/protocol-v4-preflight/controls/v4-birthday-start-validation/20261012T003315Z-08853976/`.
The existing job was continued after approval review recovered, without a restart.
Setup reached the first interactive elevator screen; no inventory was shown.
Further inputs were measured rather than silently excluded as setup: crop-relative
`(390,235)` opened the gate, `(390,235)` advanced to the 1939 entry, and `(392,230)`
selected that entry. All were 500 ms clicks with 750 ms settle and every acknowledged
after-frame was inspected. The third frame shows the `1939 MY BIRTHDAY` card.

The three-action manual cap ended this check before room navigation/native
inventory inspection. Therefore Birthday is **not yet marked basic-start validated**.
Next check needs enough measured controls to inspect the room; introductory inputs
remain in the recorded action count unless a different starting policy is declared.
The local integrity audit passed (3 actions, 6 image hashes, no issues/warnings,
0 model responses, 0 model cost). SWF SHA-256:
`ddb5bb04c1d5ab6ba1fe911176e8776e299c07bbeea9769fc6ab4ef15b040340`.
Browser 153.0.8010.12, fresh context, 800×480 crop, no audio observations.

### Birthday room follow-up — completed

Job `41749987` completed with exit `0:0`, elapsed `00:13:22`, 2 CPUs, 8 GB,
and no GPUs. This was a separately labeled fresh model-free run with a 12-action
ceiling, stopped deliberately after seven useful checks, not a paid retry.
Evidence: `runs/protocol-v4-preflight/controls/v4-birthday-room-validation/20261012T011357Z-1663a175/`.

The first interactive elevator was again marked ready. Three introductory clicks
and a five-second measured wait reached the parents-and-cake room. All six native
inventory slots were empty. Right `(678,235)` reached the kitchen, left `(22,235)`
returned to the parents, and `(400,352)` opened the cake close-up. Inputs are
crop-relative and clicks held 500 ms. Every acknowledged after-frame was inspected;
inventory stayed empty. No puzzle was solved or item collected.

The integrity audit passed: 7 actions, 14 image hashes, zero model responses/cost,
no issues or warnings. Browser and SWF hash match the first introductory check.
This supersedes the earlier room-navigation gap, not full-game/audio/timing
limitations. Birthday is now basic-start/control validated. Its candidate start
policy includes the interactive introduction in measured actions; do not move
the start to the room silently for model trials.

### Theatre basic controls — completed

Job `41751317` completed with exit `0:0`, elapsed `00:15:19`, 2 CPUs, 8 GB,
and no GPUs. Private evidence:
`runs/protocol-v4-preflight/controls/v4-theatre-start-validation/20261012T013057Z-9322c77c/`.
The first interactive elevator was marked ready. Three measured introductory
clicks opened its gate and selected 1971; a measured five-second wait reached the
WC/spotlight room. All six native inventory slots were empty. Right `(678,235)`
reached the stage, left `(22,235)` returned to the original room, and `(226,145)`
opened the framed keyboard picture. No puzzle was solved or item collected.
All clicks were crop-relative and held 500 ms; every after-frame was reviewed.

The manual run ended deliberately after 7 of its 12 allowed actions. Integrity
audit: 14 image hashes, no issues/warnings, zero model responses and cost.
Fresh context, browser 153.0.8010.12, 800×480 crop, 750 ms settle, no audio.
SWF SHA-256: `02af46d0052860af0db01bba01201449ecf495e7ec5f8c52423f37e7a79eed04`.
This verifies basic start and inputs, not later plays, audio independence or the
ending. The interactive introduction remains included in measured actions.

### The Cave basic controls — completed, observation acceptance held

Job `41754178` completed with exit `0:0`, elapsed `00:17:21`, 2 CPUs, 8 GB,
and no GPUs. Evidence:
`runs/protocol-v4-preflight/controls/v4-cave-start-validation/20261012T014948Z-e5882631/`.
The dog/lectern/cabinet room was the first observed interactive game scene, with
six empty native inventory slots. Measured right `(678,235)` reached the diver
and machine, left `(22,235)` returned, and `(481,371)` opened a cabinet close-up.
Clicks were held 500 ms with 750 ms settle; every after-frame was inspected.
No item was collected or puzzle solved. The run was deliberately stopped after
3 of its 12 allowed manual actions. Integrity audit passed: 6 image hashes,
zero model responses/cost and no issues/warnings.

**Do not equate these controls with an accepted evaluation environment.** The
title and settings buttons had blank labels even after an additional wait.
The language information screen rendered some text but did not resolve those
labels. The bottom settings button reached the cave room; there is no claim
that all text or puzzle clues render correctly. Preserved setup evidence:
`runs/protocol-v4-preflight/cave-setup/blank-title-labels.png` and
`runs/protocol-v4-preflight/cave-setup/blank-settings-labels.png`.
The cause is unestablished; do not label it a confirmed Ruffle/font/game bug.

The recorded SWF response returned HTTP 200 but body hashing raised `Error`.
No exact loaded-build hash is established. A later independent download must
not be misrepresented as the hash of this already-executed run. Rendering
diagnostics and a repeat with verified provenance are required before accepting
The Cave for controlled trials. It remains in the approved roster, not silently
dropped, and this model-free finding is not a model score.

### Combined evidence

All three successful controls use viewport 1280×900, crop `(240,229,800,480)`,
750 ms settle, and the `first-scene` setup target. Initial-frame hashes, runtime
and SWF provenance, configurations, and audits are in
`runs/protocol-v4-preflight/start-control-evidence.json`; the compact audit summary
is `runs/protocol-v4-preflight/control-audits-20261011-v4.json`.

The original failure and both job logs are preserved alongside this evidence.
`runs/protocol-v4-preflight/arles-r2-terminal-status.txt` records final scheduler
states/resources. The successful replacement demonstrates the node-local channel
working in this game harness; it does not retrospectively diagnose the exact
kernel/filesystem cause of the original FIFO failure. The 500 ms control holds
also do not prove every possible player-selected input duration works identically.

These controls do not establish full-game completion, walkthrough action counts,
audio independence, valid progress scoring, or paid API compatibility. Seasons
has a separate earlier three-control export; its proposed substitution for Harvey's
Box and its draft rubric remain unapproved. Finish Arles control recovery, review
all game/rubric evidence, integrate and test accounting/retries, and present the
complete protocol for explicit approval before any paid request.
