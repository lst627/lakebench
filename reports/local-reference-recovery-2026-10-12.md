# Local reference and recovery update — October 12, 2026

**Historical status snapshot.** Later completed references and scored results
are listed in the [current README](../README.md#results). The earlier remote
progress note mentioned below is not included in this source checkout.

This update reconciled local work with upstream commit
`c32faa38f80303ce02a89b6fcec9910371691b83`. It did not replace the earlier
remote progress snapshot, claim Slurm liveness, or authorize additional model
calls. **At the time, no completed guided reference or final controlled comparison
had been established.**

## Remote-only progress retained

The upstream run/accounting snapshots, generated at 23:08 UTC on October 12, are newer than the last local scheduler observations. They record three DeepSeek SIGTERM-interrupted prefixes, missing final summaries for Qwen/Lake and Qwen/Case 23, and an unresolved held request. These are recovery/accounting work, not additional model-result rows. Saved `running` labels are not live process evidence.

The upstream accounting snapshot records **$3.632705123 settled and $0.20 held** against the shared **$20 C1 cap**, with zero recovery claims and zero retry-pool attempts at that snapshot. This is not a fresh ledger query or an invoice total. Preserve the held liability; do not reconstruct an execution ledger from the published JSON.

## Locally reviewed C1 outcome

The local review resolves the earlier unverified Qwen/Arles completion claim:

- 167 returned decisions, 166 executed inputs, zero rejected actions.
- Reported usage of $0.190407225 matches all 167 cell settlements, with no held amount in that cell's terminal snapshot.
- The claimed ending was transient introductory text after returning from a menu. The after-image and final image show an unfinished interactive room. **Completion is false**, and this genuine model stop is not an infrastructure retry candidate.
- The unchanged Arles `2.0.0-draft` rubric gives **2/20 listed milestones (10% coverage)**: hat at decision 11 and first painting fragment at 47. The 1,000-decision AUC is 9.72%, carrying attained progress through unused decisions. These are exploratory landmark scores, not fractions of game difficulty or final-comparison results.

See [reviewed JSON](calibration-c1-reviewed-v1.json), [CSV](calibration-c1-reviewed-v1.csv), and the whitelisted annotations/audit summaries under `evaluations/`. Raw screenshots, browser state and inference journals remain outside this source update. The remote source summary is preserved; the review is a separate interpretation, not a rewritten original record.

## Guided Lake reference: incomplete at 166 inputs

The first local route stopped at 106 inputs after an unresolved attempt to return to the hook following the body/apple interaction. Its state was not proved unrecoverable. A separately labeled body-last route subsequently reached 103 inputs before its interactive process disappeared.

A first restoration failed visual verification. A later startup checkpoint exposed a concrete mismatch: automatic setup had stopped at the **Play menu**, not the playable room. Explicitly entering the room, checking the first five replayed inputs, and then verifying the input-103 state allowed continuation. This is real-game evidence for that route, not a general proof of all-game recovery.

The continuation added 63 inputs before its manual time allowance ended:

- **166 cumulative inputs; 332 validated before/after screenshot hashes.**
- The mirrored safe is open and its blue gem is visible but not yet collected.
- No ending is verified. **166 is not a completed solution length.**
- The final checkpoint matches the continuation's 63 inputs and contains a game save. Saved-state restoration still needs visual verification.
- Zero model calls and zero model API cost for these reference attempts.

Omitting operator deliberation during restoration was restricted to model-free reference replay. Explicit wait actions, input holds and settle times were preserved. This supports an action-count reference only; it is not equivalent real-time replay. The interrupted prefix also leaves uncertainty in exact elapsed time, which must remain disclosed.

The self-imposed development cap should not have been turned into an artificial owner-approval blocker. That lesson does **not** permit changing user-imposed spending limits or approved model-evaluation conditions. Any development-time extension must preserve the trace, accumulated count and elapsed-time record and must be described as such.

## Code and lessons included in this update

The [isolated development snapshot](../validation/local-reference-recovery-20261012/) contains current harness, audit, approval-bound recovery, scheduler-bridge and manual-reference replay code with its tests. It passed **204 offline tests** in the sync checkout. Its [source manifest](../validation/local-reference-recovery-20261012/SOURCE_SNAPSHOT.json) records file hashes. The copied C1 manifest retains SHA-256 `392084b21bb460eba6e774401ad0a23aac7e13d0247385d77071860b421ea38e`.

The repository's top-level historical implementation and existing frozen validation snapshots are unchanged. The new snapshot is **not** silently promoted to the runtime of any ongoing or approved trial. It includes an explicit `httpx2` dependency and an older unapproved protocol draft used by contract tests; that draft is not spending authority.

The reusable [LakeBench reference discipline skill](../.agents/skills/lakebench-reference-discipline/SKILL.md) summarizes the actual mistakes and pre-run/restoration rules. It is also installed in the operator's personal skill library. No game attempt was launched to write or publish this update.

## Next concrete work

1. Restore the existing 166-input reference from its matching save, verify the scene, and finish the same route while retaining its count and history. Do not default to another fresh attempt.
2. Establish complete guided references and browser-verified rubric evidence for the other required games. Record accepted endings and audio/timing/access limits.
3. Use measured complete reference lengths to justify model action allowances and freeze the final protocol/rubrics. Keep current C1 scores exploratory.
4. Reconcile the unresolved C1 prefixes against live scheduler state, durable responses and the authoritative ledger; do not convert operational stops into model failures.
5. Present the final model/game/settings matrix and spending cap for approval before fresh controlled comparisons, including Opus and gpt-astra.

## Daily GitHub reconciliation

The user has authorized daily inspection of `lst627/lakebench` and publication of reviewed code/docs progress to that repository. Fetch and reconcile remote work before uploading; preserve remote-only advances and frozen records. Test relevant changes, inspect the staged diff, exclude credentials/game assets/raw private artifacts, and verify the remote commit after a normal push. No force-push, visibility/license changes, new paid trials, or altered evaluation conditions are authorized by this sync request. An unchanged day needs no empty commit. A reporting schedule does not guarantee execution while the local device is off.
