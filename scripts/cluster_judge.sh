#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass the existing remote project}
snapshot=${2:?Pass the isolated judge implementation}
shift 2
scratch=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lakebench-judge-${SLURM_JOB_ID:-metadata}-XXXXXX")
trap 'rm -rf "$scratch"' EXIT
dependency_hash=$(sha256sum "$snapshot/requirements.txt" | cut -d ' ' -f 1)
mkdir -p "$scratch/python"
tar -xzf "$project/.runtime/deps-$dependency_hash.tar.gz" -C "$scratch/python"
apptainer exec --cleanenv --contain --bind "$project:$project" --bind "$scratch:/tmp" --pwd "$snapshot" \
    --env PYTHONPATH="$snapshot:/tmp/python" \
    "$project/.runtime/playwright-1.63.0-noble.sif" python3 -B -u "$@"
