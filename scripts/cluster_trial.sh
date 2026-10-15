#!/usr/bin/env bash
set -euo pipefail
umask 077
project=${1:?Pass the remote project directory}
trial=${2:?Pass a unique trial identifier}
model=${3:?Pass a DeepSeek or Qwen model ID}
url=${4:?Pass the game URL}
effort=${5:-default}
launch_delay=${6:-0}
invalid_policy=${7:-stop}
output_tokens=${LAKEBENCH_MAX_OUTPUT_TOKENS:-4096}
explicit_schema=${LAKEBENCH_EXPLICIT_SCHEMA:-0}
token_limit_feedback=${LAKEBENCH_TOKEN_LIMIT_FEEDBACK:-0}
provider_only=${LAKEBENCH_PROVIDER_ONLY:-}
[[ "$trial" =~ ^[a-z0-9][a-z0-9-]*$ ]] || { echo "Invalid trial identifier" >&2; exit 2; }
[[ "$launch_delay" =~ ^[0-9]{1,3}$ ]] && (( 10#$launch_delay <= 600 )) || { echo "Launch delay must be 0–600 seconds" >&2; exit 2; }
[[ "$invalid_policy" == stop || "$invalid_policy" == feedback ]] || { echo "Invalid action policy" >&2; exit 2; }
[[ "$output_tokens" =~ ^[0-9]{1,5}$ ]] && (( 10#$output_tokens >= 1 && 10#$output_tokens <= 65536 )) || { echo "Invalid output-token cap" >&2; exit 2; }
[[ "$explicit_schema" == 0 || "$explicit_schema" == 1 ]] || { echo "Invalid explicit-schema flag" >&2; exit 2; }
[[ "$token_limit_feedback" == 0 || "$token_limit_feedback" == 1 ]] || { echo "Invalid token-limit feedback flag" >&2; exit 2; }
case "$model" in
    deepseek/*|qwen/*) ;;
    *) echo "This experimental batch permits only DeepSeek and Qwen models" >&2; exit 2 ;;
esac
if [[ ${SLURM_RESTART_COUNT:-0} -gt 0 ]]; then
    echo "Preempted/requeued: stopping for checkpoint verification instead of silently starting a second paid trajectory." >&2
    exit 75
fi
cd "$project"
test -r .secrets/openrouter.env
test -f .runtime/playwright-1.63.0-noble.sif
printf 'Launch cooldown: %s seconds\n' "$launch_delay"
sleep "$launch_delay"
mkdir -p runs/controls
mkdir "runs/controls/$trial"
control="$project/runs/controls/$trial/input.fifo"
mkfifo "$control"
printf '%s\n' "Trial: $trial" "Control: $control" "Model: $model" "URL: $url"
extra=()
if [[ "$effort" != default ]]; then
    extra+=(--effort "$effort")
fi
if [[ "$explicit_schema" == 1 ]]; then
    extra+=(--explicit-action-schema)
fi
if [[ "$token_limit_feedback" == 1 ]]; then
    extra+=(--token-limit-feedback)
fi
if [[ -n "$provider_only" ]]; then
    extra+=(--provider-only "$provider_only")
fi
exec 3<>"$control"
scratch=$(mktemp -d "${SLURM_TMPDIR:-/tmp}/lakebench-trial-${SLURM_JOB_ID:-manual}-XXXXXX")
dependency_hash=$(sha256sum requirements.txt | cut -d ' ' -f 1)
mkdir -p "$scratch/python"
tar -xzf ".runtime/deps-$dependency_hash.tar.gz" -C "$scratch/python"
exec apptainer exec --cleanenv --contain --bind "$project:$project" --bind "$scratch:/tmp" --pwd "$project" \
    --env PLAYWRIGHT_BROWSERS_PATH=/ms-playwright --env PYTHONPATH=/tmp/python \
    .runtime/playwright-1.63.0-noble.sif python3 -u -m lakebench run \
    --mode model --model "$model" --url "$url" --env-file .secrets/openrouter.env \
    --condition notes --steps 1000 --minutes 420 --token-budget 20000000 \
    --invalid-action-policy "$invalid_policy" \
    --max-output-tokens "$output_tokens" --api-timeout 600 --history 12 --settle-ms 750 \
    --crop 240 229 800 480 --headless --setup-console --estimated-cost-budget 8 \
    --output "runs/$trial" "${extra[@]}" <"$control"
