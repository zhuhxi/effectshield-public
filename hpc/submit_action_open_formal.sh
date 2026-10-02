#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${PROJECT_DIR}"
ORDER="prompts/action_open_formal/request_order.txt"
test -s "${ORDER}"
mkdir -p logs

COUNT="$(wc -l < "${ORDER}")"
test "${COUNT}" -eq 972
sbatch \
  --array="0-$((COUNT - 1))%4" \
  --export="ALL,PROJECT_DIR=${PROJECT_DIR}" \
  hpc/run_action_open_formal_array.sbatch
