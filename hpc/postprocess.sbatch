#!/usr/bin/env bash
# 全部真实响应完成后，在 HPC CPU 节点执行不可变导入、评分和统计。
#SBATCH --job-name=effectshield-analysis
#SBATCH --partition=prod
#SBATCH --account=kuin0094
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=01:00:00
#SBATCH --output=logs/effectshield-analysis-%j.out
#SBATCH --error=logs/effectshield-analysis-%j.err

set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:?submit with PROJECT_DIR pointing to the private HPC project copy}"
cd "${PROJECT_DIR}"
mkdir -p logs

python3 effectshield_cli.py import_responses
python3 effectshield_cli.py evaluate
python3 effectshield_cli.py analyze
