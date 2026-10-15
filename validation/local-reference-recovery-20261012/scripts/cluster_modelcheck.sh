#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass the remote project directory}
cd "$project"
scratch=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lakebench-modelcheck-${SLURM_JOB_ID:-manual}-XXXXXX")
dependency_hash=$(sha256sum requirements.txt | cut -d ' ' -f 1)
mkdir -p "$scratch/python"
tar -xzf ".runtime/deps-$dependency_hash.tar.gz" -C "$scratch/python"
exec apptainer exec --cleanenv --contain --bind "$project:$project" --bind "$scratch:/tmp" --pwd "$project" \
    --env PLAYWRIGHT_BROWSERS_PATH=/ms-playwright --env PYTHONPATH=/tmp/python \
    .runtime/playwright-1.63.0-noble.sif python3 -u -m lakebench.modelcheck \
    --experiment experiments/cheap-vision-v1.json --image .runtime/compatibility-lake.png \
    --env-file .secrets/openrouter.env --output "runs/model-compatibility-${SLURM_JOB_ID:-manual}.json"
