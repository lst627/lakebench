# Seven-slot retry — October 20, 2026

The owner requested **retry** on October 19. A new, explicitly scoped retry wave
was submitted to Cluster at **23:58:46 PDT on October 19**, without replacing the
original protocol, approval, ledger, pools or 25 terminal trajectories.

**Verified at 00:12 PDT on October 20:** Slurm array **42066818** had three workers
running and three tasks queued under its three-worker concurrency limit. One slot
had exhausted its renewed setup attempts before any model API call. The three
active model episodes had returned **39 decisions and executed 39 inputs**; this
is real model execution, not only preparation or a submitted job.

Read the [aggregate](diagnostic32-retry-2026-10-20.json). Active counters and costs
are separate reads, not an atomic or final result. The running/queued jobs can
continue when the local device is off; no new operator-release gate was added.

## Exact scope

| Original assignment | Controller status at snapshot | New setup attempts | Returned decisions / model inputs |
| --- | --- | ---: | ---: |
| lake-deepseek-execution-r1 | queued | 0 | 0 / 0 |
| lake-deepseek-reminder-r1 | setup_attempts_exhausted | 3 | 0 / 0 |
| lake-deepseek-subgoal-r2 | queued | 0 | 0 / 0 |
| lake-qwen-baseline-r1 | running | 3 | 9 / 9 |
| lake-qwen-baseline-r2 | running | 2 | 17 / 17 |
| lake-qwen-execution-r1 | queued | 0 | 0 / 0 |
| lake-qwen-execution-r2 | running | 2 | 13 / 13 |

Only these seven original slots are eligible. Each had zero API attempts before
the wave. Every previously failed prefix remains archived. Each slot can have at
most three additional **zero-request setup attempts** in this owner-requested
wave. Any API request—including an unresolved request with no returned decision—
forbids a fresh restart. Genuine terminals remain terminal. The driver uses an
exclusive assignment claim and refuses existing trial folders or a changed ledger.

The original per-episode **100 returned decisions**, model/provider routes, low
reasoning, efficiency prompt, reference-image context, action interface, settling,
detector thresholds and spending pools are unchanged. This is not seven new
repetitions or an additional funded batch. The original 25 terminal-summary hashes
were rechecked and all match their pre-retry values.

## Setup investigation and validation

The rejected checkpoint examples were inspected privately. They appeared to show
the expected window view and six inventory items; the largest numerical mismatch
was usually the small hook region. That observation is not a justification for
weakening the frozen acceptance check.

Model-free Cluster check **42066501** reproduced the checkpoint twice. Both replays
passed the original 0.20 threshold immediately, at distances **0.08445945945945946**
and **0.10923423423423423**. Twenty passive captures per replay did not change the
scores. Consequently **no passive-settling modification or relaxed matcher was
deployed**. These checks establish two successful current reproductions, not a
permanent fix for intermittent page loading or rendering-sensitive rejections.

The retry uses the existing loading-readiness overlay and accepted build checks,
on the same node as the new setup checks, with two CPUs, 8 GiB and zero GPUs per
worker. Available account and node resources and Slurm's test-only admission were
checked before submission. Setup delays/replays remain separate from model inputs.

The new controller passed **nine offline tests** covering scope, original-budget
binding, changed-code rejection, duplicate claims, live folders, preservation of
failed setup records and refusal to restart after an API request. It is implemented
in `scripts/diagnostic32_retry_wave.py`, with
`scripts/cluster_diagnostic32_retry_wave.sbatch` as its server entry point.

## Accounting and remaining work

At the snapshot, the retry wave had **$0.04226145 settled**. Total pilot spending
was **$2.757071314 settled, $0.60 reserved in flight and $0 unresolved** under the
same $40 implementation guard. Historical campaign liabilities are separate.

DeepSeek/Lake reminder r1 exhausted its three renewed setup attempts with no API
request. Its slot is still uncollected, not a model failure. Do not describe all
seven retries as completed or hide that remaining issue. Monitor the six active/
queued assignments, preserve genuine model outcomes, and review any remaining
setup failures before a further targeted recovery. No new model/judge/game scope
or change to the acceptance thresholds is authorized by this report.

The earlier [collection report](diagnostic32-progress-2026-10-19.md) remains a
dated record of 25 terminal trajectories, not a live statement that all work is
stopped. No model or intervention ranking is established by this partial retry.
