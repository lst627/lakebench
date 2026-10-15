#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project directory}
trial=${2:?Pass validation ID}
url=${3:?Pass game URL}
setup_target=${4:-title}
control_transport=${5:-shared}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
[[ "$control_transport" == shared || "$control_transport" == node-local ]] || exit 2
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
    --crop 240 229 800 480 --headless --setup-console --setup-target "$setup_target" --steps 3 --minutes 15 \
    --output "runs/$trial" <"$control"
