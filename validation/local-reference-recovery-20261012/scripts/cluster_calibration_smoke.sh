#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project directory}
trial=${2:?Pass unique smoke trial}
source_tree=${3:?Pass isolated approved source}
approval=${4:?Pass owner approval record}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo 'Requeued smoke: verify prior evidence and budgets before any recovery.' >&2
    exit 75
fi
cd "$project"
test -r .secrets/openrouter.env
test -r "$approval"
mkdir -p runs/controls
mkdir "runs/controls/$trial"
control=$(python3 scripts/cluster_control_endpoint.py prepare "${SLURM_JOB_ID:?}" "$trial")
exec 3<>"$control"
exec bash scripts/cluster_python.sh "$project" "$source_tree/scripts/run_calibration_smoke.py" \
    --protocol "$source_tree/experiments/calibration-c1-proposal.json" --approval "$approval" \
    --ledger "$project/runs/calibration-c1/ledger.sqlite" --output "$project/runs/$trial" \
    --env-file "$project/.secrets/openrouter.env" <"$control"
