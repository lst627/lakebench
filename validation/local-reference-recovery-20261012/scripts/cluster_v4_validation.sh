#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project directory}
trial=${2:?Pass model-free validation ID}
url=${3:?Pass game URL}
test -n "${SLURM_JOB_ID:-}"
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo "Requeued validation: inspect prior artifacts before any new run." >&2
    exit 75
fi
cd "$project"
bash scripts/cluster_python.sh "$project" -c '
import hashlib,json
from importlib.metadata import version
from pathlib import Path
expected={"playwright":"1.63.0","openai":"3.26.0","httpx2":"2.13.1","pydantic":"2.13.5"}
actual={name:version(name) for name in expected}
assert actual==expected,(actual,expected)
print(json.dumps({"runtime_versions":actual,"config_sha256":hashlib.sha256(Path("lakebench/config.py").read_bytes()).hexdigest(),"mode":"offline validation only"}),flush=True)
'
bash scripts/cluster_python.sh "$project" -m unittest discover -s tests -v
exec bash scripts/cluster_manual.sh "$project" "$trial" "$url" first-scene node-local
