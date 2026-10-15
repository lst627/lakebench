#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project directory}
trial=${2:?Pass new recovery trial ID}
source=${3:?Pass original run directory}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo "Requeued recovery: stopping for state verification." >&2
    exit 75
fi
cd "$project"
mkdir -p runs/controls
mkdir "runs/controls/$trial"
control="$project/runs/controls/$trial/input.fifo"
mkfifo "$control"
exec 3<>"$control"
exec bash scripts/cluster_python.sh "$project" -m lakebench.resume \
    --source "$source" --output "runs/$trial" <"$control"
