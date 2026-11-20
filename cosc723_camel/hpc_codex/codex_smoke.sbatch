#!/bin/bash
#SBATCH --job-name=cosc723-codex-smoke
#SBATCH --account=<hpc-account>
#SBATCH --partition=prod
#SBATCH --cpus-per-task=2
#SBATCH --mem=4G
#SBATCH --time=00:20:00
#SBATCH --output=cosc723_test/smoke_%j.out
export PATH="${HOME}/.local/bin:${PATH}"
cd "${SLURM_SUBMIT_DIR}"
python3 cosc723_test/codex_smoke.py
