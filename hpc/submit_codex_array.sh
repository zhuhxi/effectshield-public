#!/usr/bin/env bash
# 从私有 HPC 项目副本中提交；最多并行 4 个 fresh sessions。
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "${PROJECT_DIR}"
test -s prompts/request_order.txt
mkdir -p logs

COUNT="$(wc -l < prompts/request_order.txt)"
test "${COUNT}" -gt 0
sbatch \
  --array="0-$((COUNT - 1))%4" \
  --export="ALL,PROJECT_DIR=${PROJECT_DIR}" \
  hpc/run_codex_array.sbatch
