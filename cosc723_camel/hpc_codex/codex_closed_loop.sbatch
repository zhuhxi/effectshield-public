#!/bin/bash
# COSC 723：Codex 复现闭环结论（设计 replan/DESIGN_Codex.md）。在 HPC 的仓库副本里提交：
#   cd <project-dir>/user_effectshield_cosc723/cosc723_camel/replan && sbatch ../hpc_codex/codex_closed_loop.sbatch
#SBATCH --job-name=cosc723-codex-loop
#SBATCH --account=<hpc-account>
#SBATCH --partition=prod
#SBATCH --cpus-per-task=8
#SBATCH --mem=8G
#SBATCH --time=02:00:00
#SBATCH --output=../hpc_codex/codex_loop_%j.out
export PATH="${HOME}/.local/bin:${PATH}"
cd "${SLURM_SUBMIT_DIR}"
python3 Codex实验.py
