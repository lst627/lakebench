#!/usr/bin/env bash
# Generalized Cluster model launcher for any registered model
# (deepseek | qwen | astra | opus) on any registered game, through the unified
# CLI one-liner (python -m lakebench.cli rollout). The game registry owns the
# URL, viewport, crop and launch sequence; the model registry owns the pinned
# provider route. This script only wires the pinned container, the dependency
# archive and the spend cap, so every model gets the same observation/action
# contract.
#
# Usage:
#   cluster_trial.sh PROJECT TRIAL MODEL GAME [STEPS] [CAP_USD] [LAUNCH_DELAY] [SNAPSHOT]
#     MODEL   registry key (deepseek|qwen|astra|opus) or a registered model id
#     GAME    registry key (the-lake|arles|the-mill|theatre|seasons) or its URL
#     SNAPSHOT approved source tree containing lakebench/cli.py
#              (default $LAKEBENCH_SNAPSHOT, else PROJECT)
#
# This replaces the earlier DeepSeek/Qwen-only pilot launcher. Its contract is
# now the registry contract (notes + efficient + explicit action schema +
# token-limit feedback), not the older pilot flag set.
set -euo pipefail
umask 077
project=${1:?Pass the remote project directory}
trial=${2:?Pass a unique trial identifier}
model=${3:?Pass a model key (deepseek|qwen|astra|opus) or registered model id}
game=${4:?Pass a game key or its Newgrounds URL}
steps=${5:-1000}
cap=${6:-8}
launch_delay=${7:-0}
snapshot=${8:-${LAKEBENCH_SNAPSHOT:-$project}}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || { echo "Invalid trial identifier" >&2; exit 2; }
[[ "$launch_delay" =~ ^[0-9]{1,3}$ ]] && (( 10#$launch_delay <= 600 )) || { echo "Launch delay must be 0-600 seconds" >&2; exit 2; }
[[ "$steps" =~ ^[1-9][0-9]{0,3}$ ]] || { echo "Invalid steps (1-1000)" >&2; exit 2; }
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo "Preempted/requeued: stopping for checkpoint verification instead of silently starting a second paid trajectory." >&2
    exit 75
fi
# Slurm may accept a submission even when sbatch times out. Claim the named
# trial atomically on shared storage before any launch or model request. A
# second accepted job must stop; an uncertain first job requires an audit
# before an operator chooses a new trial identifier.
mkdir -p "$project/runs/.launch-intents"
intent="$project/runs/.launch-intents/$trial"
if [[ -e "$project/runs/$trial" ]] || ! mkdir "$intent" 2>/dev/null; then
    echo "Trial $trial already claimed or has output; inspect its Slurm job and run before retrying." >&2
    exit 75
fi
printf '%s\n' "${SLURM_JOB_ID:-manual}" > "$intent/job-id"
cd "$snapshot"
test -r "$project/.secrets/openrouter.env"
test -f "$project/.runtime/playwright-1.63.0-noble.sif"
printf 'Launch cooldown: %s seconds\n' "$launch_delay"
sleep "$launch_delay"
scratch=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lakebench-trial-${SLURM_JOB_ID:-manual}-XXXXXX")
dependency_hash=$(sha256sum requirements.txt | cut -d ' ' -f 1)
mkdir -p "$scratch/python"
tar -xzf "$project/.runtime/deps-$dependency_hash.tar.gz" -C "$scratch/python"
container=(apptainer exec --cleanenv --contain
    --bind "$project:$project" --bind "$snapshot:$snapshot" --bind "$scratch:/tmp" --pwd "$snapshot"
    --env PYTHONPATH=/tmp/python --env PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
    "$project/.runtime/playwright-1.63.0-noble.sif")
resolved=$("${container[@]}" python3 - "$model" "$game" <<'PY'
import sys
from lakebench import games, models
m, g = sys.argv[1], sys.argv[2]
key = m if m in models.MODELS else next((k for k, v in models.MODELS.items() if v.model_id == m), None)
if key is None:
    sys.exit("Unknown model %r; use %s" % (m, ", ".join(sorted(models.MODELS))))
gkey = g if g in games.GAMES else next((k for k, v in games.GAMES.items() if v.url == g), None)
if gkey is None:
    sys.exit("Unknown game %r; use %s" % (g, ", ".join(sorted(games.GAMES))))
print(key, gkey)
PY
)
read -r model_key game_key <<<"$resolved"
printf 'Trial %s | model %s | game %s | steps %s | cap $%s\n' "$trial" "$model_key" "$game_key" "$steps" "$cap"
exec "${container[@]}" python3 -u -m lakebench.cli rollout \
    --model "$model_key" --game "$game_key" --steps "$steps" \
    --estimated-cost-budget "$cap" \
    --env-file "$project/.secrets/openrouter.env" \
    --output "$project/runs/$trial"
