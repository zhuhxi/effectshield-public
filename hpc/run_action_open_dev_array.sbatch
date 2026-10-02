#!/usr/bin/env bash
# 每个数组 task 只运行一个新的 Codex session；项目根目录对模型完全隐藏。
#SBATCH --job-name=effectshield-ao-dev
#SBATCH --partition=prod
#SBATCH --account=kuin0094
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=logs/action-open-dev-%A_%a.out
#SBATCH --error=logs/action-open-dev-%A_%a.err

set -euo pipefail

export PATH="${HOME}/.local/bin:${PATH}"

PROJECT_DIR="${PROJECT_DIR:?missing PROJECT_DIR}"
STAGE="${STAGE:?missing STAGE}"
cd "${PROJECT_DIR}"
mkdir -p logs

ORDER="prompts/action_open_dev/${STAGE}/request_order.txt"
REQUEST_ID="$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" "${ORDER}")"
test -n "${REQUEST_ID}"

python3 effectshield_cli.py doctor
python3 effectshield_cli.py run_action_open_dev \
  --stage "${STAGE}" \
  --request-id "${REQUEST_ID}" \
  --confirm-genuine-codex
