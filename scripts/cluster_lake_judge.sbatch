#!/usr/bin/env bash
#SBATCH --job-name=lake-c2-score
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --gpus=0
#SBATCH --mem=4G
#SBATCH --time=08:00:00
#SBATCH --requeue
set -euo pipefail
umask 077
project=${1:?Pass the existing remote project}
snapshot=${2:?Pass the isolated implementation snapshot}
bundle=${3:?Pass the private evidence bundle}
previous_job=${4:-}
previous_approval=${5:-approval.json}
runner="$snapshot/scripts/cluster_judge.sh"
printf 'Lake C2 judging on %s; job %s; no gameplay and no GPU requested\n' "$(hostname)" "$SLURM_JOB_ID"
(cd "$snapshot" && sha256sum --check --quiet .snapshot-sha256.txt)
bash "$runner" "$project" "$snapshot" -m unittest discover -s tests -p test_judge.py
approval="$bundle/approval.json"
revision=()
if [[ -n "$previous_job" ]]; then
    [[ "$previous_job" =~ ^[0-9]+$ ]]
    active_jobs=$(squeue -h -u "$USER" -o '%i')
    if grep -Fxq "$previous_job" <<< "$active_jobs"; then exit 1; fi
    state=$(sacct -n -X -j "$previous_job" -P --format=State | head -n 1 | tr -d '[:space:]')
    case "$state" in FAILED|COMPLETED|CANCELLED|TIMEOUT|PREEMPTED) ;; *) exit 1 ;; esac
    python3 -c 'import datetime,json,sys; from pathlib import Path; Path(sys.argv[3]).write_text(json.dumps({"job_id":sys.argv[1],"state":sys.argv[2],"active_rows":[],"checked_at_utc":datetime.datetime.now(datetime.timezone.utc).isoformat()},indent=2)+"\n")' \
        "$previous_job" "$state" "$bundle/revision-terminal.json"
    revision=(--previous-approval "$bundle/$previous_approval")
    approval="$bundle/approval-$SLURM_JOB_ID.json"
fi
bash "$runner" "$project" "$snapshot" scripts/bind_lake_judge_approval.py \
    --bundle "$bundle" --owner-approval "$bundle/owner-authorization.json" --output "$approval" "${revision[@]}"
bash "$runner" "$project" "$snapshot" scripts/run_lake_judge_batch.py \
    --bundle "$bundle" --approval "$approval" --env-file "$bundle/api.env"
