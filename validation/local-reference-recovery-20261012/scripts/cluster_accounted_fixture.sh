#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project}
trial=${2:?Pass new fixture trial}
source_tree=${3:?Pass isolated fixture source}
stage=${4:?Pass source or restore}
source=${5:-}
source_job=${6:-}
[[ "$trial" =~ ^c1-accounted-[a-z0-9-]+$ ]] || exit 2
[[ "$stage" == source || "$stage" == restore ]] || exit 2
[[ ${SLURM_RESTART_COUNT:-0} -eq 0 ]] || exit 75
cd "$project"
mkdir "runs/controls/$trial"
control=$(python3 scripts/cluster_control_endpoint.py prepare "${SLURM_JOB_ID:?}" "$trial")
exec 3<>"$control"
command=(bash scripts/cluster_python.sh "$project" "$source_tree/scripts/accounted_slurm_fixture.py"
    --stage "$stage" --project "$project" --output "$project/runs/$trial"
    --ledger "$project/runs/c1-accounted-recovery-fixture-v1/ledger.sqlite")
if [[ "$stage" == source ]]; then
    exec "${command[@]}" <"$control"
fi
exec python3 "$source_tree/scripts/cluster_recovery_bridge.py" --source "$source" --job-id "$source_job" \
    --project "$project" -- "${command[@]}" --source "$source" --source-job "$source_job" <"$control"
