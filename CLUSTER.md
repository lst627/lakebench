# Remote execution

The cluster holds the browser, API requests, logs, and checkpoints. A submitted
Slurm job does not require the initiating SSH connection or laptop to stay online.
Use compute nodes, not the shared login node, for browser workloads.
Set `LAKEBENCH_PROJECT_DIR` to the project directory before submitting the
older diagnostic batch scripts. The retry-wave script also accepts
`LAKEBENCH_CAMPAIGN_DIR` for its campaign directory.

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
  scripts/cluster_trial.sh PROJECT_DIRECTORY UNIQUE_TRIAL_ID MODEL_KEY GAME_KEY STEPS
```

`cluster_trial.sh` is the generalized model launcher. It accepts any registered
model key (`deepseek`, `qwen`, `astra`, `opus`) or a registered model id, and
any registered game key (`the-lake`, `arles`, `the-mill`, `theatre`, `seasons`)
or its URL, and dispatches the unified CLI one-liner (`python -m
lakebench.cli rollout`) inside the pinned container. The game registry owns the
URL, viewport, crop and launch sequence; the model registry owns the pinned
provider route; the launcher only wires the container, the dependency archive
and local runtime configuration. Every model therefore gets the same contract: notes +
`--efficient` + explicit action schema + token-limit feedback, 12-turn history,
600 s request timeout, and the registry crop `240 229 800 480`.

`STEPS` defaults to 1000. Local cost controls are configured outside the shared
repository; this guide does not prescribe a threshold or account cap. An
optional following argument sets a launch cooldown in seconds, and a later
argument can override the source snapshot that holds `lakebench/cli.py`.

### Launch gate

The job begins in launch-only setup and prints its control FIFO. Inspect each
saved `setup-NNNN.png`, send only launch actions, verify the game-only crop and
fresh title screen, then write `ready` to the FIFO. Do not send puzzle hints or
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

Checkpoint resources can be preempted. The launcher refuses to silently restart
fresh after requeue, to avoid duplicate paid trajectories. Resume only from the
last saved trajectory after verifying the restored screenshot and inventory.
Preserve condition, model, remaining action budget, and source-run ancestry.
Slurm does not automatically validate browser state, fix API errors, or complete
the coding assistant's work. A future automated recovery path needs equivalent
validation before removing this gate.

### Verification

Check both `squeue` and `sacct`. Record job ID, actual allocated resources, start
and stop states, and the result directory. Inspect `summary.json`, successful
action counts, checkpoint metadata, and screenshot evidence even when Slurm says
`COMPLETED`. Keep interrupted and blocked runs in the results, not just successes.

Stagger Newgrounds page loads; simultaneous starts from a shared cluster address
can trigger HTTP 429 responses. The launcher accepts an optional cooldown
argument for startup staggering. Preserve rate-limited launches, wait
before retrying, and do not bypass verification or change network identity to
evade limits. A healthy title screen still needs to be checked before `ready`.
