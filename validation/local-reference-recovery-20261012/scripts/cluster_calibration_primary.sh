#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project directory}
trial=${2:?Pass unique trial ID}
source_tree=${3:?Pass isolated approved source}
approval=${4:?Pass owner approval record}
review=${5:?Pass reviewed smoke record}
model=${6:?Pass approved model ID}
game=${7:?Pass approved game ID}
launch_delay=${8:-0}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
[[ "$launch_delay" =~ ^[0-9]{1,3}$ ]] && (( 10#$launch_delay <= 600 )) || exit 2
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo 'Requeued calibration: review existing trajectory and remaining budgets before recovery.' >&2
    exit 75
fi
cd "$project"
test -r .secrets/openrouter.env
test -r "$approval"
test -r "$review"
test -f runs/calibration-c1/ledger.sqlite
printf 'Launch cooldown: %s seconds\n' "$launch_delay"
sleep "$launch_delay"
mkdir -p runs/controls
mkdir "runs/controls/$trial"
control=$(python3 scripts/cluster_control_endpoint.py prepare "${SLURM_JOB_ID:?}" "$trial")
exec 3<>"$control"
exec bash scripts/cluster_python.sh "$project" "$source_tree/scripts/run_calibration_smoke.py" \
    --phase primary --model "$model" --game "$game" --smoke-review "$review" \
    --protocol "$source_tree/experiments/calibration-c1-proposal.json" --approval "$approval" \
    --ledger "$project/runs/calibration-c1/ledger.sqlite" --output "$project/runs/$trial" \
    --env-file "$project/.secrets/openrouter.env" <"$control"
