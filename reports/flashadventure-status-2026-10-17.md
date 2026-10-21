# FlashAdventure collection status — October 17, 2026

Verified **17:57–17:58 PDT** against the live user queue, Slurm accounting,
terminal artifacts and original ledger. **No FlashAdventure workers remain
active.** No run was resumed or restarted during this check.

| Model | Game | Returned decisions | Executed inputs | Episode terminal | Cluster end time, PDT |
| --- | --- | ---: | ---: | --- | --- |
| DeepSeek V4.1 Flash | Computer Office Escape | 1,000 | 983 | Decision budget | Oct 16, 23:37:38 |
| Qwen3.8-27B | Computer Office Escape | 1,000 | 1,000 | Decision budget | Oct 16, 23:18:11 |
| DeepSeek V4.1 Flash | Geometric Room Escape | 959 | 908 | `model_no_action` | Oct 17, 05:45:02 |
| Qwen3.8-27B | Geometric Room Escape | 1,000 | 997 | Decision budget | Oct 17, 03:22:09 |

All four Slurm jobs ended COMPLETED with exit code 0:0. Their summary/checkpoint
decision and input counters agree with the saved action and response logs. Final
images and browser saves exist. This establishes terminal collection evidence,
**not game completion**. No player issued an explicit `done` action. The earlier
Office audit checked all 4,000 image hashes; full Geometric image-hash checking
and semantic outcome/process adjudication remain pending.

## DeepSeek's Geometric terminal

The last returned response, `0958-returned-response.json`, has API status
**`completed`**, no error and no incomplete flag. Its output contains only a
reasoning item, with no assistant action/message. It used 10,708 output tokens
against a 16,384 allowance. This was not a Slurm cutoff or output-token exhaustion.
Following the owner's stopping instruction, **do not continue, pad or create a
diagnostic extension**. Preserve the remaining 41 unused decisions and the genuine
early terminal. API `completed` does not establish a game win.

## Accounting and next work

The original four pools have **$6.162473926 settled, $0 in flight and $0.60
unresolved**. The unresolved amount is three earlier $0.20 connection-error
reservations: two on DeepSeek Geometric and one on Qwen Office. Preserve them
until billing evidence resolves them; they are not confirmed charges or new funds.
Each episode remains below its approved $100 maximum.

Next, integrity-check the newly terminal Geometric evidence and evaluate saved
outcomes/processes under the matched protocol. Three trajectories reached 1,000
decisions; the 959-decision terminal remains part of an explicitly declared
all-episode success comparison, not a padded full-length trace. No game-win or
cross-benchmark difficulty ranking is established by this status check. No new
paid judging or gameplay is authorized by this report.

See the [aggregate audit](flashadventure-status-2026-10-17.json),
[launch protocol](../experiments/flashadventure-c3-pilot-1000.json), and
[earlier daily report](daily-progress-2026-10-17.md) for preserved provenance.
