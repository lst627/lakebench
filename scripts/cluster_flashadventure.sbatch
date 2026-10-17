#!/usr/bin/env bash
#SBATCH --job-name=lake-fa-c3
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gpus=0
#SBATCH --mem=8G
#SBATCH --time=12:00:00
#SBATCH --requeue
set -euo pipefail
umask 077
project=${1:?Pass the remote project}
snapshot=${2:?Pass the isolated comparator snapshot}
campaign=${3:?Pass the private comparator campaign}
model=${4:?Pass the approved model ID}
game=${5:?Pass the approved game ID}
cell=${6:?Pass the immutable cell label}
control="$campaign/controls/$cell"
mkdir -p "$control"
if [[ ! -p "$control/input.fifo" ]]; then mkfifo -m 600 "$control/input.fifo"; fi
exec 3<> "$control/input.fifo"
scratch=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lakebench-comparator-$SLURM_JOB_ID-XXXXXX")
trap 'rm -rf "$scratch"' EXIT
dependency_hash=$(sha256sum "$snapshot/requirements.txt" | cut -d ' ' -f 1)
mkdir -p "$scratch/python"
tar -xzf "$project/.runtime/deps-$dependency_hash.tar.gz" -C "$scratch/python"
(cd "$snapshot" && sha256sum --check --quiet .snapshot-sha256.txt)
printf 'Comparator cell %s, Slurm job %s, node %s; waiting for verified launch before model calls\n' "$cell" "$SLURM_JOB_ID" "$(hostname)"
apptainer exec --cleanenv --contain --bind "$project:$project" --bind "$scratch:/tmp" --pwd "$snapshot" \
    --env PLAYWRIGHT_BROWSERS_PATH=/ms-playwright --env PYTHONPATH="/tmp/python" \
    --env LAKEBENCH_SLURM_JOB_ID="$SLURM_JOB_ID" \
    "$project/.runtime/playwright-1.63.0-noble.sif" python3 -B -u scripts/launch_flashadventure.py \
    --protocol "$snapshot/experiments/flashadventure-c3-pilot-1000.json" \
    --approval "$campaign/approval.json" --ledger "$campaign/ledger.sqlite" \
    --model "$model" --game "$game" --output "$campaign/trials/$cell" \
    --env-file "$campaign/api.env" <&3
