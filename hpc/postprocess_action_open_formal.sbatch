#!/usr/bin/env bash
# 仅在正式数组全部成功后，执行不可变导入、评分和聚类统计。
#SBATCH --job-name=effectshield-ao-analysis
#SBATCH --partition=prod
#SBATCH --account=kuin0094
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=00:45:00
#SBATCH --output=logs/action-open-analysis-%j.out
#SBATCH --error=logs/action-open-analysis-%j.err

set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:?missing PROJECT_DIR}"
cd "${PROJECT_DIR}"
mkdir -p logs

# 分析前再次验证代码，并拒绝不完整的正式响应集合。
PYTHONPATH=. python3 -m unittest discover -s tests -v
RESPONSE_COUNT="$(find responses/action_open_formal/inbox -maxdepth 1 \
  -name '*.json' ! -name '*.meta.json' | wc -l)"
test "${RESPONSE_COUNT}" -eq 972

python3 effectshield_cli.py import_action_open_formal
python3 effectshield_cli.py score_action_open_formal
python3 effectshield_cli.py analyze_action_open_formal
