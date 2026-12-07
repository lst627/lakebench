#!/usr/bin/env bash
#SBATCH --job-name=lake-probe32
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gpus=0
#SBATCH --mem=8G
#SBATCH --time=12:00:00
set -euo pipefail
umask 077
project=${LAKEBENCH_PROJECT_DIR:?Set LAKEBENCH_PROJECT_DIR}
campaign=$project/runs/diagnostic-32-v1-20261018
source=$project/validation/diagnostic32-20261018-r2
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo 'No automatic fresh restart after Slurm requeue.' >&2
    exit 75
fi
python3 "$campaign/diagnostic32_setup_retry.py" "$campaign" "$source" "${1:-original}"
