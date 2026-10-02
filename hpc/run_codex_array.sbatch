#!/usr/bin/env bash
# 每个数组任务只运行一个全新、ephemeral Codex 请求；不使用 GPU 或 API key。
#SBATCH --job-name=effectshield-codex
#SBATCH --partition=prod
#SBATCH --account=kuin0094
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=00:45:00
#SBATCH --output=logs/effectshield-%A_%a.out
#SBATCH --error=logs/effectshield-%A_%a.err

set -euo pipefail

# 非交互 Slurm shell 不一定包含用户级 Codex 安装目录。
export PATH="${HOME}/.local/bin:${PATH}"

PROJECT_DIR="${PROJECT_DIR:?submit with PROJECT_DIR pointing to the private HPC project copy}"
cd "${PROJECT_DIR}"
mkdir -p logs

REQUEST_ID="$(sed -n "$((SLURM_ARRAY_TASK_ID + 1))p" prompts/request_order.txt)"
test -n "${REQUEST_ID}"

# doctor 在计算节点内必须 ready=true，否则不消耗一次正式响应。
python3 effectshield_cli.py doctor
python3 effectshield_cli.py run_codex \
  --request-id "${REQUEST_ID}" \
  --confirm-genuine-codex
