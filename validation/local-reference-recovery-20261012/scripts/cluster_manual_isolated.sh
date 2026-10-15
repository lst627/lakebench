#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass project directory}
trial=${2:?Pass reference ID}
url=${3:?Pass game URL}
source_tree=${4:?Pass isolated source tree}
steps=${5:-300}
minutes=${6:-120}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || exit 2
[[ "$steps" =~ ^[1-9][0-9]{0,3}$ && "$minutes" =~ ^[1-9][0-9]{0,2}$ ]] || exit 2
(( steps <= 1000 && minutes <= 120 )) || exit 2
test -f "$source_tree/scripts/isolated_harness.py"
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo 'Requeued reference: inspect evidence before resuming; never restart fresh silently.' >&2
    exit 75
fi
cd "$project"
mkdir -p runs/controls
mkdir "runs/controls/$trial"
control=$(python3 scripts/cluster_control_endpoint.py prepare "${SLURM_JOB_ID:?}" "$trial")
exec 3<>"$control"
exec bash scripts/cluster_python.sh "$project" "$source_tree/scripts/isolated_harness.py" run \
    --mode manual --url "$url" --crop 240 229 800 480 --width 1280 --height 900 --settle-ms 750 \
    --headless --setup-console --setup-target first-scene --steps "$steps" --minutes "$minutes" \
    --output "runs/$trial" <"$control"
