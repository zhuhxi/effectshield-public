#!/usr/bin/env bash
# 用法: bash hpc/submit_action_open_dev.sh stage1|stage2
set -euo pipefail

STAGE="${1:?stage1 or stage2 is required}"
case "${STAGE}" in
  stage1|stage2) ;;
  *) echo "stage must be stage1 or stage2" >&2; exit 2 ;;
esac

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${PROJECT_DIR}"
ORDER="prompts/action_open_dev/${STAGE}/request_order.txt"
test -s "${ORDER}"
mkdir -p logs

COUNT="$(wc -l < "${ORDER}")"
test "${COUNT}" -gt 0
sbatch \
  --array="0-$((COUNT - 1))%4" \
  --export="ALL,PROJECT_DIR=${PROJECT_DIR},STAGE=${STAGE}" \
  hpc/run_action_open_dev_array.sbatch
