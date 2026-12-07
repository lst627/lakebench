#!/usr/bin/env bash
#SBATCH --job-name=lake-probe32
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gpus=0
#SBATCH --mem=8G
#SBATCH --time=12:00:00
#SBATCH --signal=B:TERM@120
set -euo pipefail
umask 077
project=${LAKEBENCH_PROJECT_DIR:?Set LAKEBENCH_PROJECT_DIR}
campaign=$project/runs/diagnostic-32-v1-20261018
snapshot=$project/validation/diagnostic32-20261018-r2
mode=${1:-run}
[[ "$mode" == run || "$mode" == initialize ]] || exit 2
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo 'Never fresh-restart a diagnostic assignment after requeue; preserve its original evidence and ledger.' >&2
    exit 75
fi
scratch=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lakebench-diagnostic-$SLURM_JOB_ID-XXXXXX")
trap 'rm -rf "$scratch"' EXIT
mkdir -p "$scratch/python"
dependency_hash=$(sha256sum "$snapshot/requirements.txt" | cut -d ' ' -f 1)
tar -xzf "$project/.runtime/deps-$dependency_hash.tar.gz" -C "$scratch/python"
index=${SLURM_ARRAY_TASK_ID:-0}
if [[ "$mode" == run ]]; then
    index=${SLURM_ARRAY_TASK_ID:?}
fi
assignment=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["execution_order"][int(sys.argv[2])])' \
    "$campaign/protocol.json" "$index")
arguments=(--protocol "$campaign/protocol.json" --approval "$campaign/approval.json" \
    --ledger "$campaign/ledger.sqlite" --evidence-root "$campaign" --output "$campaign/trials" \
    --env-file "$campaign/api.env" --assignment "$assignment")
if [[ "$mode" == initialize ]]; then
    arguments+=(--initialize-ledger)
elif (( index < 4 )); then
    arguments+=(--first-request-gate "$campaign/first-request-review.json")
fi
container=(apptainer exec --cleanenv --contain --bind "$project:$project" --bind "$scratch:/tmp" --pwd "$snapshot" \
    --env PYTHONPATH="/tmp/python:$project/.runtime/diagnostic-pillow-10.4.0" --env PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    --env LAKEBENCH_SLURM_JOB_ID="$SLURM_JOB_ID" \
    "$project/.runtime/playwright-1.63.0-noble.sif")
if [[ "$mode" == initialize ]]; then
    "${container[@]}" python3 -B tests/diagnostic32_checks.py -v
fi
"${container[@]}" python3 -B -u scripts/launch_diagnostic32.py "${arguments[@]}"
