# Cluster batch status — 2026-10-11

Scheduler and run artifacts checked at 08:13 UTC (01:13 Vancouver time).
All eight v3 jobs were scheduler-terminal. These are outcome/cost observations,
not final gameplay scores. A scheduler `COMPLETED` state does not mean a game
was completed, and stale `progress.json` does not mean a process is still running.

| Trial | Job | Decisions | Executed inputs | Returned cost USD | Outcome |
| --- | --- | ---: | ---: | ---: | --- |
| DeepSeek / Lake / pinned FP8 | 41716885 | 1000 | 1000 | 0.4096161048 | Decision budget exhausted; reviewed score 5/100 |
| DeepSeek / Arles / pinned FP8 | 41716887 | 499 | 499 | 0.2433483024 | Provider HTTP 502; reviewed prefix score 0/100 |
| DeepSeek / Harvey / pinned FP8 | 41716889 | 214 | 213 | 0.0998084360 | Model-reported blocked; reviewed score 0/100 |
| Qwen 27B / Lake / pinned BF16 | 41717561 | 938 | 932 | 1.1691682500 | Preempted/requeued; restart guard stopped execution |
| DeepSeek / Lake / auto-route | 41714914 | 479 | 465 | 0.3614764125 | Preempted/requeued; restart guard stopped execution |
| DeepSeek / Arles / auto-route | 41714916 | 42 | 41 | 0.0298660540 | Failed response; reviewed interrupted-prefix score 0/100 |
| DeepSeek / Harvey / auto-route | 41714918 | 66 | 63 | 0.0441079539 | Failed response; reviewed interrupted-prefix score 0/100 |
| Qwen Flash / Lake / auto-route | 41714920 | 83 | 74 | 0.0577934720 | Failed response; reviewed interrupted-prefix score 0/100 |

Costs include returned usage only; failed requests may have unreported charges.
Early interrupted prefixes are not completed 1,000-decision evaluations and must
not be used as if they were matched full-budget model scores.

## Failure evidence

Slurm accounting with duplicate/requeue history (`sacct -D`) records Qwen 27B
and auto-routed DeepSeek Lake as `REQUEUED` after 04:11:42 and 04:10:59,
respectively. Their restarted allocations failed with exit code 75. Both job
logs contain the deliberate checkpoint-verification guard, which refuses to
silently start a second paid trajectory. Their last progress records remain
`running`, but no live job is established by those files. Recovery needs a
separate, visually verified restoration and explicit lineage; it has not yet
been performed.

Checkpoint inspection found Qwen storage saved at 930 decisions / 924 inputs,
while its last progress record is 938 / 932. Auto-routed DeepSeek storage was
saved at 470 / 456 versus last progress 479 / 465. These storage snapshots are
older than their trajectories, so loading them and immediately resuming would
lose recorded actions. The current harness correctly refuses that shortcut;
restoration must account for the missing suffix or replay the recorded history.
Neither preempted run has a terminal `final.png`.

Pinned Arles has a terminal `error` summary reporting HTTP 502 from DeepInfra
with an upstream connection reset. This is a provider failure, not an observed
game failure or a model-declared inability to solve the puzzle.

## Independent Harvey launch control

The model-free control job 41720828 timed out after 00:30:16 while awaiting
further manual input. Its actual recorded trajectory contains two actions:
crop-relative click (358, 293), then wait 2500 ms. The recorded second after-frame
shows the interior fish/glass scene. This verifies that this launch sequence
worked on Cluster; it does not prove complete game compatibility, exact local/remote
equivalence, or that every target elsewhere is aligned.

An earlier collection had zero recorded turns and returned `initial.png`.
That earlier image cannot support any conclusion about the click's effect.
The successful control is separate from the measured blocked Harvey trial;
the latter is neither rewritten nor resumed with a launch hint.

## Remaining work

Lake and Arles terminal artifacts passed integrity audits and recorded
trajectory review; see `pinned-deepseek-review.md`. Subsequent work preserved and
reviewed the preempted prefixes and completed the separately labeled Arles
recovery. See `preempted-review.md`, `arles-recovery1.md`, and `completion-audit.md`
for the final disposition; this table retains the original batch snapshot.
No source publication is authorized. No final cross-model ranking is supported
by this table.
