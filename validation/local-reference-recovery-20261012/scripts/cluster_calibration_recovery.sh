#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project}
trial=${2:?Pass new recovery trial ID}
source_tree=${3:?Pass reviewed recovery source tree}
source=${4:?Pass exact stopped run}
source_job=${5:?Pass original job ID}
protocol=${6:?Pass original immutable protocol path}
approval=${7:?Pass original approval}
review=${8:?Pass original smoke review}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ && "$source_job" =~ ^[0-9]+$ ]] || exit 2
[[ ${SLURM_RESTART_COUNT:-0} -eq 0 ]] || exit 75
cd "$project"
test -r .secrets/openrouter.env
test -f runs/calibration-c1/ledger.sqlite
test -r "$protocol"
test -r "$approval"
test -r "$review"
mkdir "runs/controls/$trial"
control=$(python3 scripts/cluster_control_endpoint.py prepare "${SLURM_JOB_ID:?}" "$trial")
exec 3<>"$control"
exec python3 "$source_tree/scripts/cluster_recovery_bridge.py" --source "$source" --job-id "$source_job" \
    --project "$project" -- bash scripts/cluster_python.sh "$project" "$source_tree/scripts/run_calibration_recovery.py" \
    --protocol "$protocol" --approval "$approval" --smoke-review "$review" \
    --source "$source" --source-job "$source_job" --project "$project" \
    --ledger "$project/runs/calibration-c1/ledger.sqlite" --output "$project/runs/$trial" \
    --env-file "$project/.secrets/openrouter.env" <"$control"
