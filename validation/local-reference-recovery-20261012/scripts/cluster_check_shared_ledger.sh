#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project}
source_tree=${2:?Pass isolated source tree}
output=${3:?Pass new diagnostic directory}
cd "$project"
bash scripts/cluster_python.sh "$project" "$source_tree/scripts/check_shared_ledger.py" init --output "$output"
srun --nodes=2 --ntasks=2 --cpus-per-task=1 bash -c \
    'exec bash "$1/scripts/cluster_python.sh" "$1" "$2/scripts/check_shared_ledger.py" worker --output "$3" --rank "$SLURM_PROCID"' \
    bash "$project" "$source_tree" "$output"
bash scripts/cluster_python.sh "$project" "$source_tree/scripts/check_shared_ledger.py" review --output "$output"
