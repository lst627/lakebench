# Remote execution

Use the local device first for short calibration while it is awake. Reserve
Cluster for long or unattended workers; it is not a prerequisite for every model
test. See `experiments/compute-strategy.md` for host selection and shared-budget
handoff rules. Do not duplicate active trials or grant each host a separate cap.

**Ordinary paid clients remain locked.** The owner approved the $20 C1 batch;
its smoke is restricted to the separately approval-bound launcher and one
campaign ledger. See `experiments/calibration-c1-status.json`. The frozen proposal
is `experiments/calibration-c1-proposal.json`. The trial/resume shell examples below describe legacy pilot tooling,
not a production C1 launcher. C1 requires its bound contract and approved batch
settings, and automated Slurm crash recovery is still unvalidated.

For a first recovery from a harness-recorded error with an exact saved-state
checkpoint, `scripts/cluster_resume.sh PROJECT NEW_TRIAL SOURCE_RUN` invokes
`lakebench.resume` inside the same CPU container. It audits the source and
subtracts prior decisions, tokens, play time, and returned cost instead of
resetting budgets. It preserves player settings and requires both launch and
restored-state visual gates. Only send `continue` through `cluster_control.py`
after comparing the restored scene with the source final frame. Keep recovery
controls, validation, ancestry, and results separate from the original trial.
This helper does not approve stale-checkpoint or multi-segment recoveries.

The cluster holds the browser, API requests, logs, and checkpoints. A submitted
Slurm job does not require the initiating SSH connection or laptop to stay online.
Use compute nodes, not the shared login node, for browser workloads.

## Bootstrap and preflight

`scripts/cluster_preflight.sh PROJECT_DIRECTORY` runs inside an allocated CPU job.
It pulls the version-pinned Playwright Python container through Apptainer,
installs the pinned Python requirements into a private project runtime, runs
fixture tests, and captures network/browser preflight artifacts. It makes no paid
model calls. Container setup is not proof that a game's puzzles or ending work.

Typical resource request: one node, one task, two CPUs, 8 GB, 45 minutes. Select
account/partition/QOS from the user's current allocations; do not copy account
names blindly. Use `sbatch --test-only` before submitting. The container needs
outbound registry/PyPI access; trials need Newgrounds and OpenRouter HTTPS access.
Bootstrap and trial scripts bind a node-local temporary directory into the
container: the default contained `/tmp` on the tested cluster is too small for
Python wheels and browser profiles. Dependencies are installed with `pip --target`
on node-local scratch and cached as one requirements-hash-keyed archive in
`.runtime/`. Each job unpacks that archive locally. This avoids both shared-storage
small-file overhead and the unavailable `ensurepip` module in the base image.

## Trials

Store only `OPENROUTER_API_KEY` in `PROJECT_DIRECTORY/.secrets/openrouter.env` with
mode 600, inside a mode-700 directory. Never copy a mixed credentials file, put a
key in command arguments, or include it in a publication artifact.

```bash
sbatch --partition=YOUR_PARTITION --account=YOUR_ACCOUNT --qos=YOUR_QOS \
  --nodes=1 --ntasks=1 --cpus-per-task=2 --mem=8G --time=08:00:00 --requeue \
  --job-name=lakebench-trial --output=logs/trial-%j.log \
  scripts/cluster_trial.sh PROJECT_DIRECTORY UNIQUE_TRIAL_ID MODEL_ID GAME_URL low
```

The legacy pilot launcher permits only DeepSeek/Qwen. It runs the original
prompt condition, not `--efficient`, and must not be used for C1.
Its optional seventh argument selects `stop` (default) or `feedback`; v2 trials
use `feedback` and a 1,000-decision budget as defined in `PROTOCOL_V2.md`.
Historical pilots used `default` where reasoning-effort control was unavailable;
that is not permission to substitute reasoning settings in a bound protocol.
Material changes require separate approval before paid execution. This legacy
launcher has a 1,000-action
maximum and an $8 returned-usage stopping threshold; one in-flight request may
overshoot, and missing cost stops further requests. This is not an account cap.

### Launch gate

The job begins in launch-only setup and prints its control FIFO. Inspect each
saved `setup-NNNN.png`, send only launch actions, verify the game-only crop and
the declared fresh starting state, then write `ready` to the FIFO. For C1 this
is the first interactive game scene with no puzzle progress, not merely the
title. Interactive introductions count after that gate. Do not send puzzle hints or
solve browser verification. Once started, the model loop requires no local chat
commands. An unattended setup gate still needs operator verification: submitting
a waiting job is not the same as starting gameplay.

Named pipes are node-local even when their paths are on shared storage. Use the
controller on the login node to dispatch the write through the existing allocation:

```bash
python3 scripts/cluster_control.py JOB_ID TRIAL_ID '{"kind":"wait","milliseconds":3000}'
python3 scripts/cluster_control.py JOB_ID TRIAL_ID ready
```

The controller uses an overlapping Slurm step on the job's node and a nonblocking
FIFO write. If control delivery times out, inspect the setup log before retrying;
do not assume that an observation timeout means the action was not delivered.

### Interruptions

The harness now records `SIGTERM` and stops at a safe decision boundary. A call
already in flight may finish and its returned decision is recorded before the
next dispatch is prevented. Terminal input waits can unwind immediately; active
browser operations are not asynchronously interrupted. Cleanup attempts to save
the final frame, browser checkpoint and summary, then restores the prior signal
handler. Run the harness on the process main thread for signal handling.

This is best-effort finalization, not Slurm crash takeover. A forced kill,
unresponsive in-flight request, failed checkpoint or simultaneously killed
browser can still leave incomplete evidence. Never treat a signal marker alone
as proof of safe restoration. A genuine model stop completed during termination
is kept as a model stop, not relabeled as an infrastructure failure.

An isolated Cluster fixture exercised scheduled batch `SIGTERM` after one manual
action. It saved a final screenshot, checkpoint and `interrupted` summary with
the signal recorded, and passed a local integrity audit with zero model calls.
See `experiments/slurm-signal-fixture-plan.json`. This does not establish
all-process preemption survival, forced-kill recovery, or cross-process resume
authorization; those remain separate validation requirements.

A subsequent CPU job restored that manual fixture through recorded-action
replay. The operator inspected the restored frame before sending `continue`;
its hash exactly matched the source final frame. The new job received only the
remaining 11 actions and about 99.55 seconds of play time, then opened the door
once and stopped. Cumulative use was 2 of 12 actions and 156.71 of 180 play
seconds, with no model calls. See `experiments/slurm-fixture-restore-plan.json`.
Play-time accounting excludes queue/startup and the operator restoration gate;
the job records separately preserve allocated wall time. This demonstrates a
manual deterministic fixture across jobs, not accounted model-call takeover,
hard-kill recovery, or arbitrary Rusty Lake state equivalence.

Checkpoint resources can be preempted. The launcher refuses to silently restart
fresh after requeue, to avoid duplicate paid trajectories. Resume only from the
last saved trajectory after verifying the restored screenshot and inventory.
Preserve condition, model, remaining action budget, and source-run ancestry.
Slurm does not automatically validate browser state, fix API errors, or complete
the coding assistant's work. A future automated recovery path needs equivalent
validation before removing this gate.

### Verification

Accounted requests now write `NNNN-returned-response.json` before settling usage
or executing game input. The file records the parsed SDK response, request ID
and canonical request hash; file and directory sync are attempted before return.
It is sealed with the recovery artifacts and included only in private evidence
exports, never the source-only package or player context. A Cluster shared-storage
fixture verified that a journal and simulated settlement survived one worker
`SIGKILL` before normalized response logging. The exported journal hash was
checked locally. This is not node/power-loss durability or proof of eventual
game-input execution; see `experiments/journal-crash-fixture-plan.json`.

A write failure preserves the returned response in the ordinary error path,
counts it once, executes no input, and does not retry that response. Recovery
also checks for settlements lacking corresponding normalized response records,
including zero-cost responses. Those require reconciliation before continuation;
only the explicit local zero-cost nondispatch marker is exempt. Neither paid
usage nor a consumed response can silently vanish from a recovered budget.
Journal-based reconstruction after hard kills is not yet implemented.

Check both `squeue` and `sacct`. Record job ID, actual allocated resources, start
and stop states, and the result directory. Inspect `summary.json`, successful
action counts, checkpoint metadata, and screenshot evidence even when Slurm says
`COMPLETED`. Keep genuine reviewed model stops in results. Operationally invalid
prefixes and recovery details belong in the development audit, not the main
model-results table; resume/retry within the approved conditions and limits.

`scripts/cluster_status.py` requires successful, well-formed live and accounting
queries before setting `scheduler_terminal: true`. Each query has a 30-second
timeout. Failed, timed-out, duplicate or malformed observations cannot establish
termination. A live job overrides an older terminal accounting record. A queue
query is scoped to the user so already-completed IDs do not themselves cause
an invalid-job-ID query failure. Only manifest-selected jobs are reported.
Observation warnings are not job failures and never authorize a replacement.

Stagger Newgrounds page loads; simultaneous starts from a shared cluster address
can trigger HTTP 429 responses. The launcher accepts an optional sixth argument
of 0–600 seconds for a startup cooldown. Preserve rate-limited launches, wait
before retrying, and do not bypass verification or change network identity to
evade limits. The declared fresh starting state still needs visual verification
before `ready`.
# Exporting scheduler-interrupted prefixes

If Slurm terminates a trial before the harness writes `summary.json`, preserve
its existing `progress.json` instead of inventing a terminal harness summary.
On Cluster, run `python3 scripts/cluster_export.py --job-manifest runs/JOBS.json TRIAL`
to stream the private evidence archive. The manifest must bind the exact trial
to its job ID. The exporter requires successful live and accounting queries,
no live allocation for that job, and an unambiguous terminal accounting state.
Both queries are bounded to 30 seconds; a malformed queue response is rejected.
It adds `interruption.json` to the archive without rewriting the remote run.

`lakebench.audit` validates this observation before auditing the recorded prefix.
Older checkpoints are disclosed as warnings, not silently promoted to current
state. Forward/inconsistent checkpoint counts remain errors. Image, response,
usage, prompt, and action-count checks still apply. Audit exports label these
records `scheduler_interrupted` and `infrastructure_interrupted_prefix`; the
default model-results export excludes them. Stale
`running` text in progress is never used as scheduler liveness evidence.
Successful prefix integrity is not proof of complete gameplay or safe recovery.
