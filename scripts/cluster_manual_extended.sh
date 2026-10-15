#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project directory}
trial=${2:?Pass validation ID}
url=${3:?Pass game URL}
setup_target=${4:-title}
control_transport=${5:-shared}
steps=${6:-3}
minutes=${7:-15}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
[[ "$control_transport" == shared || "$control_transport" == node-local ]] || exit 2
[[ "$steps" =~ ^[1-9][0-9]{0,3}$ && "$minutes" =~ ^[1-9][0-9]{0,2}$ ]] || exit 2
(( steps <= 1000 && minutes <= 120 )) || exit 2
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo "Requeued manual run: inspect prior artifacts before starting another trajectory." >&2
    exit 75
fi
cd "$project"
mkdir -p runs/controls
mkdir "runs/controls/$trial"
if [[ "$control_transport" == node-local ]]; then
    control=$(python3 scripts/cluster_control_endpoint.py prepare "${SLURM_JOB_ID:?}" "$trial")
else
    control="$project/runs/controls/$trial/input.fifo"
    mkfifo "$control"
fi
exec 3<>"$control"
exec bash scripts/cluster_python.sh "$project" -m lakebench run --mode manual --url "$url" \
    --crop 240 229 800 480 --headless --setup-console --setup-target "$setup_target" --steps "$steps" --minutes "$minutes" \
    --output "runs/$trial" <"$control"
