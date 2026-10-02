#!/usr/bin/env bash
# 正式隐藏测试：每个数组 task 对应一个 fresh Codex session。
#SBATCH --job-name=effectshield-ao-formal
#SBATCH --partition=prod
#SBATCH --account=kuin0094
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=logs/action-open-formal-%A_%a.out
#SBATCH --error=logs/action-open-formal-%A_%a.err

set -euo pipefail
export PATH="${HOME}/.local/bin:${PATH}"

PROJECT_DIR="${PROJECT_DIR:?missing PROJECT_DIR}"
cd "${PROJECT_DIR}"
mkdir -p logs

REQUEST_ID="$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" prompts/action_open_formal/request_order.txt)"
test -n "${REQUEST_ID}"

python3 effectshield_cli.py doctor
python3 effectshield_cli.py run_action_open_formal \
  --request-id "${REQUEST_ID}" \
  --confirm-genuine-codex
