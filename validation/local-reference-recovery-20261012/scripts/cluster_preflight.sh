#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass the remote project directory}
cd "$project"
mkdir -p .runtime/cache logs
export APPTAINER_CACHEDIR="$project/.runtime/cache"
export APPTAINER_TMPDIR
APPTAINER_TMPDIR=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lakebench-build-${SLURM_JOB_ID:-manual}-XXXXXX")
unset SINGULARITY_TMPDIR SINGULARITY_CACHEDIR
image="$project/.runtime/playwright-1.63.0-noble.sif"
dependency_hash=$(sha256sum requirements.txt | cut -d ' ' -f 1)
dependencies="$project/.runtime/deps-$dependency_hash.tar.gz"
if [[ ! -f "$image" ]]; then
    apptainer pull "$image" docker://mcr.microsoft.com/playwright/python:v1.63.0-noble
fi
runtime=(apptainer exec --cleanenv --contain --bind "$project:$project" --bind "$APPTAINER_TMPDIR:/tmp" --pwd "$project"
    --env PLAYWRIGHT_BROWSERS_PATH=/ms-playwright --env PYTHONPATH=/tmp/python "$image")
"${runtime[@]}" bash -c '
    set -euo pipefail
    mkdir -p /tmp/python
    if test -f "$2"; then
        tar -xzf "$2" -C /tmp/python
    else
        python3 -m pip install --no-cache-dir --no-compile --target /tmp/python -r requirements.txt
        tar -czf "$2.partial" -C /tmp/python .
        mv "$2.partial" "$2"
    fi
    python3 -m pip freeze --path /tmp/python > .runtime/requirements-resolved.txt
    python3 -m unittest discover -s tests -v
    python3 scripts/remote_preflight.py --output "$1"
' _ "runs/cluster-preflight-${SLURM_JOB_ID:-manual}" "$dependencies"
sha256sum "$image"
