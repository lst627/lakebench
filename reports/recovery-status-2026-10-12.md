# C1 recovery status and evidence locations

Recorded October 12, 2026. This is a documentation handoff, not authorization to execute a recovery or a claim that any paid recovery finished.

The [progress report](progress-2026-10-12.md) contains the current trial table and approved retry policy. The [C1 manifest](../validation/c1-approved-primary-v1/experiments/calibration-c1-proposal.json) and [approval record](development-audit/calibration-c1-approval.json) retain the binding settings and $20 total cap.

## Directly present model-free fixture evidence

CPU Cluster source job `41771005` and restore job `41771028` each reported `fixture_passed: true` and `live_model_calls: 0` in their saved logs. The source stopped after one mocked decision. The separate restore job continued for two decisions and retained three cumulative decisions/actions, 21 tokens, and $0.09 synthetic accounting. The log contains a restored-image comparison gate. These synthetic charges are not paid C1 spending.

Local source artifacts:

- `logs/c1-accounted-source-fixture-v1-41771005.log`
- `logs/c1-accounted-restore-fixture-v1-41771028.log`
- `runs/c1-accounted-source-fixture-v1/20261012T071636Z-0dcd133a/summary.json`
- `runs/c1-accounted-restore-fixture-v1/20261012T071808Z-0c1af5c2/summary.json`

These raw fixture artifacts remain local. The Git documentation does not claim that they are bundled. The fixture proves a bounded mocked cross-job path, not arbitrary game-state restoration or completed paid recovery.

## Paid trajectories remain unresolved

The C1 ledger inspected for the progress report had no recovery claims and no retry-pool attempts. Three DeepSeek summaries report SIGTERM interruption. Qwen/Lake and Qwen/Case 23 lack final summaries; their saved progress labels are not live scheduler evidence. Their checkpoints trail logged decisions by two and seven respectively. Qwen/Case 23 also has a held $0.20 unknown attempt. Qwen/Arles has an unverified completion claim requiring ending review, not an automatic infrastructure retry.

Before resuming, verify scheduler terminal state, account for durable returned responses, reconcile unknown costs, reconstruct the necessary action suffix, and visually verify the restored scene. Preserve notes/history and cumulative decisions, tokens, play time, costs, and retry allowances. No silent model/provider/condition change or budget reset is permitted. If restoration is unsafe, the existing C1 policy allows at most one distinctly labeled fresh retry for the batch within its $4 recovery allocation.

## Implementation exists locally outside this documentation sync

| Local snapshot | Relevant implementation |
| --- | --- |
| `validation/c1-slurm-bridge-v1/` | Scheduler bridge work |
| `validation/c1-accounted-crossjob-v1/` | Accounted source/restore fixture and recovery/accounting modules |
| `validation/c1-approved-recovery-v1/` | Approval-bound recovery contract, runner, and Cluster launcher |

Important files include `lakebench/calibration_recovery.py`, `lakebench/episode_recovery.py`, `lakebench/recovery_accounting.py`, `lakebench/slurm_recovery.py`, `lakebench/slurm_bridge.py`, `lakebench/journaling.py`, `scripts/run_calibration_recovery.py`, and `scripts/cluster_calibration_recovery.sh`, as applicable to each snapshot.

The Python/shell files are not added by the documentation-only update. Their source hashes, tests, runtime compatibility, and relation to the approved protocol need deliberate reconciliation before execution. A newer narrative or launcher filename does not establish that the top-level checkout is ready to recover paid runs.
