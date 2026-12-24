# Remote execution

Run browser workloads on compute nodes, not the shared login node. A submitted
Slurm job continues after the initiating SSH session disconnects. This guide
covers the current `scripts/cluster_trial.sh` launcher; older diagnostic batch
scripts use separate campaign configuration.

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
  --nodes=1 --ntasks=1 --cpus-per-task=2 --mem=8G --time=08:00:00 \
  --job-name=lakebench-trial --output=logs/trial-%j.log \
  scripts/cluster_trial.sh PROJECT_DIRECTORY UNIQUE_TRIAL_ID MODEL_KEY GAME_KEY STEPS CAP_USD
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

`STEPS` defaults to 1000 and `CAP_USD` defaults to 8 if omitted. The cap is a
per-run estimated-spend stop, not a project-wide authorization or a substitute
for receipt reconciliation. An optional seventh argument sets a 0–600-second
launch cooldown; an optional eighth argument selects a source snapshot that
contains `lakebench/cli.py`.

### Launch gate

The generalized launcher runs registered launch actions and finishes setup
automatically before any model request. The declared target is the first playable
scene with empty inventory, not the title screen. Arles, The Mill, and Seasons
have a first-scene visual check; The Lake and Theatre have no programmatic
first-scene check in this path. Inspect their saved setup screenshots and treat
an incorrect start as invalid. The launcher does not wait for an operator's
FIFO command. `scripts/cluster_control.py` serves older interactive campaigns
and should not be used to control `cluster_trial.sh`.

### Interruptions

Checkpoint resources can be preempted. The launcher refuses to silently restart
fresh after requeue, to avoid duplicate paid trajectories. The accounted resume
path described in [the usage guide](docs/USAGE.md#private-evidence-and-recovery)
audits source evidence and remaining budgets, then requires verified replay and
operator confirmation before another model call; this Slurm launcher does not
invoke it automatically. Preserve the original run and request ledger.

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
