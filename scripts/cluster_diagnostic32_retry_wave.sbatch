#!/usr/bin/env bash
#SBATCH --job-name=lake-seven-retry
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --gpus=0
#SBATCH --mem=8G
#SBATCH --time=12:00:00
set -euo pipefail
umask 077
[[ ${SLURM_RESTART_COUNT:-0} -eq 0 ]] || exit 75
campaign=$LAKEBENCH_PROJECT_DIR/runs/diagnostic-32-v1-20261018
python3 "$campaign/diagnostic32_retry_wave.py" "$campaign" "$campaign/seven-slot-retry-20261019.json"
