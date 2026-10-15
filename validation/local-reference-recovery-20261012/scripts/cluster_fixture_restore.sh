#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass remote project}
trial=${2:?Pass unique fixture trial}
source=${3:?Pass signal-interrupted fixture run}
source_tree=${4:?Pass isolated source tree}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo 'Requeued fixture: inspect existing evidence before another trajectory.' >&2
    exit 75
fi
cd "$project"
mkdir -p runs/controls
mkdir "runs/controls/$trial"
control=$(python3 scripts/cluster_control_endpoint.py prepare "${SLURM_JOB_ID:?}" "$trial")
exec 3<>"$control"
exec bash scripts/cluster_python.sh "$project" "$source_tree/scripts/restore_signal_fixture.py" \
    --source "$source" --output "$project/runs/$trial" <"$control"
