# Arles pinned-v3 recovery result

The original run's provider HTTP 502 and its reviewed 499-decision prefix remain
unchanged. A separate recovery segment was launched on October 11, 2026, as
Slurm job **41725355**, with two CPUs, 8 GiB memory, and no GPU allocation.
Scheduler verification showed it running on n3014, not merely submitted.

The original storage checkpoint exactly matches 499 returned decisions and
executed inputs. The recovery uses that storage, restores only the original
camera orientation and inventory scroll, and requires a separate final visual
gate before player calls. The bedroom scene, incomplete paintings, closed door,
and inventory contents/order match the original final frame. This is a semantic
visual check, not a claim of pixel identity or direct hidden-state inspection.
The setup controls and validation record are retained separately from player
history; no puzzle action or reward was introduced during restoration.

The configuration comparison changes only output/ancestry paths and remaining
budgets: 501 decisions, 18,649,632 tokens, 250.784633978 play minutes, and
$7.7566516976 in returned-cost allowance. Model, provider, low reasoning,
baseline notes prompt, history, output cap, action validation policy, crop,
viewport, and settle timing are unchanged. Original plus recovery decision
allowance is 1,000, not 1,499.

The recovery reached its 501-decision limit and Slurm recorded `COMPLETED`
after 03:11:04. Original plus recovery equals **1,000 returned decisions and
1,000 executed inputs**, with no rejected decisions. This is budget exhaustion,
not game completion. The cumulative returned API cost is **$0.5155940944**;
cumulative model-loop play time is 20,844.689971 seconds, excluding restoration.

The recovery audit passed: 501 responses/requests and 1,002 before/after hashes.
All 501 recovery after-frames were reviewed alongside the already reviewed
499-decision source. The cumulative frozen-rubric score is **0/100**, with no
verified ending. The model opened the left cabinet, acquired wine and other
early items, and poured drinks, but did not complete either fragmented painting,
the sunflower puzzle, or the ear passage. Partial interaction progress is not
the same as completing one of the rubric's puzzle-transition milestones.

`arles-recovered-results.json` and its CSV explicitly label the cumulative result
`recovered_full_budget`. The original 499-decision provider-error row remains
unchanged. Do not count these as two independent replicates or silently merge
this recovery with uninterrupted trials. Private replay segments preserve both
sides of the interruption; all labels and evaluation are assistant-assisted,
not independent human judgment.

The first-recovery helper rejects model-declared stops, exhausted budgets,
unsupported player families, unknown returned costs, stale checkpoints, and
multi-segment ancestry that needs a separate budget audit. A Slurm requeue stops
at the guard instead of starting a new paid trajectory.
