---
name: lakebench-reference-discipline
description: Collect and restore LakeBench guided game references, validate action budgets and rubrics, and reconcile benchmark progress across local files, Cluster, and GitHub. Use before LakeBench reference attempts, evaluation launches, or recovery; not for unrelated coding work.
---

# LakeBench reference discipline

The deliverable is a completed, recorded reference with a verified ending and an honest input count—not more setup, tests, restarts, or progress reports. This skill grants no additional spending or publication authority. Read [the incident record](references/oct-12-lessons.md) before the next reference/recovery attempt; treat its state snapshot as historical, not current.

## Mistakes to avoid

| Previous mistake | Required correction |
| --- | --- |
| Built extensive infrastructure while the prerequisite reference remained unfinished. | Work on the next missing completion prerequisite. Defer optional hardening and packaging unless needed to execute or preserve that work. |
| Used a 1,000-decision exploration cap without a measured solution baseline. | Label existing runs exploratory. Complete the reference, justify an exploration allowance, and freeze the final protocol before final comparisons. |
| Changed puzzle order and started fresh without proving the old state unrecoverable. | Resolve the exact interaction with the walkthrough and current screenshot first. Prefer the existing state. Any fresh attempt needs an explicit reason and separate lineage; never erase the earlier attempt. |
| Reused coordinates and inventory assumptions from another run. | Verify acquisitions and the current inventory before dependent inputs. Batch only a verified, stable sequence; a successful click elsewhere is not proof this pickup occurred. |
| Replayed 103 inputs before discovering that setup had stopped at the Play menu. | Verify the fresh playable scene before replay. Check the first small prefix—five inputs caught this failure—before committing to the full sequence. |
| Treated a saved file, matching counter, or synthetic fixture as proof of recoverability. | Verify live/terminal process state, checkpoint/log agreement, the actual game save, and the restored game scene. Fixture evidence has only fixture scope. |
| Used an interruptible interactive process and overstated what could continue while the device was off. | Use a durable worker and control channel when continuity is needed. Distinguish autonomous workers from an operator-controlled reference that will wait when its controller disconnects. |
| Invented a 20-minute finishing window and made a self-imposed development cap an approval blocker. | Do not invent ETAs. Separate user/Slurm/spending/evaluation limits from assistant planning limits. Extend an assistant-created, model-free development allowance transparently when appropriate; preserve elapsed time and counts instead of resetting them or manufacturing a permission barrier. |
| Counted activity as accomplishment and let local snapshots stand in for current remote progress. | Report completed artifacts and verified observations. Reconcile remote commits and job evidence before saying what is current; label unavailable sources stale. |

## Before launching or resuming

Write a short execution note answering:

- **Purpose:** measured reference, exploratory calibration, final comparison, or restoration? Do not blend these categories.
- **Success evidence:** which ending/build is accepted, and which recorded image will establish completion? A model's `done` is not evidence.
- **Existing work:** exact run identity, last acknowledged input, pending writes, checkpoint count, live PID/job/session, and newer GitHub work. A timeout is not termination.
- **Starting point:** prefer the furthest verified usable state. For a fresh reference, verify the standardized first playable scene and empty inventory; exclude launch setup from the reference action count.
- **Next puzzle transition:** cite the walkthrough step and observed target. State uncertainty before spending time on another guessed interaction.
- **Limits and authority:** identify who imposed each limit and what it controls. Preserve approved paid-run limits and obtain approval for material paid-condition changes. Do not mistake an internal planning timer for a user requirement.
- **Counting:** retain navigation, inventory selections, misses, drags, and explicit waits. Record terminal declarations separately when the manual harness does not count them as executed inputs.

## Preserve and restore rather than repeat

1. Reconcile uncertain commands before resending. Never duplicate a live trial merely because its observer disappeared.
2. Prefer a matching terminal browser checkpoint over replaying the whole route. Verify it against the segment log and accumulated ancestry; a game-save entry alone does not prove the last screen is recoverable.
3. If replay is needed, verify the initial scene, an early prefix, relevant intermediate milestones, and the final state. Reject divergence before releasing new measured inputs.
4. Restore input counts, explicit waits, settings, and accounting. Distinguish mechanical restoration inputs from newly measured reference inputs. Keep failed restoration attempts as audit records, not model-result rows.
5. Omitting operator deliberation during **model-free reference restoration** is a disclosed timing change, not equivalent real-time replay. Preserve actual input holds, explicit wait actions and settle time; prohibit this shortcut for paid/timed evaluation recovery unless separately validated and approved.
6. Do not modify original traces or silently rewrite a failure into success. An interruption may leave unknown elapsed time or execution; retain that uncertainty rather than fabricate precision.

## Finish and measure

For each required game, produce a verified ending, the accepted ending identity, build/runtime provenance, complete action logs and replay, actual cumulative inputs, waits/misses, restoration history, and disclosed timing limitations. A demonstrated route length is **not** an optimum. Only a completed route can establish that route's solution length; an incomplete 106- or 166-input trace cannot.

Use walkthroughs to draft observable milestones, then verify their criteria in the exact build. Freeze/version the rubric before final comparisons. Keep verified completion separate from landmark coverage and decision-normalized progress AUC. Equal landmark weights do not measure equal difficulty. Unknown evidence is not failure; do not expose evaluator clues to blind players.

## Daily remote reconciliation and publishing

When the user has authorized daily GitHub updates, fetch the specified repository before comparing progress or uploading anything. Inspect recent commits, repository instructions, code, docs and relevant PR/issue evidence available through authenticated access. Preserve remote-only advances; do not overwrite them with an older local snapshot.

Upload only reviewed, relevant code and documentation within the user's authorization. Exclude credentials, cookies/browser storage, game binaries/media, raw inference/reasoning logs, private audit exports and runtime caches. Review the diff, run relevant checks, re-fetch before pushing, use normal conflict-safe Git operations, and verify the remote commit afterward. No force-push, remote deletion, license/visibility change, or unauthorized evaluation launch is implied. An unchanged day needs no empty commit. If access fails, report that boundary instead of claiming a successful sync.
