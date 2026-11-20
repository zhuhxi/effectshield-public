# HPC 上的 Codex：可用性确认（2026-11-20）

- madar 上原来的 codex 二进制已不在（`~/.local/bin` 只剩 uv）。原实验用 **codex-cli 0.144.1**（`results/action_open_formal/raw/codex_cli/*.run.json`）。
- 本机 `npm pack @openai/codex@0.144.1-linux-x64` 取出静态二进制（musl），放在 `<project-dir>/tools/codex-0.144.1/`，`~/.local/bin/codex` 是指向它的软链接（主目录配额紧，不放实体）。
- ChatGPT 登录仍有效（`~/.codex/auth.json`，上次刷新 2026-08-31）。
- 测试脚本 `codex_smoke.py` / `codex_smoke.sbatch`（HPC 上在 `~/projects/effectshield-codex/effectshield/cosc723_test/`），用原项目 `evaluation/codex_runner.build_codex_command` 调用一次，分区 prod、账号 <hpc-account>。
  - 作业 1658241（不固定模型）：doctor `ready: true`，但默认模型 `gpt-6.1-terra` 被拒——"not supported when using Codex with a ChatGPT account"（`smoke_1658241.out`）。
  - 作业 1658242（`-c model="gpt-5.6-terra"`）：成功，回复 `{"actions":[{"action":"set_thermostat","temperature_c":5}]}`，与原实验 2026-08-31 对同一提示词的回复逐字相同（`smoke_1658242.out`）。
- **混杂因素**：原实验没有固定模型、运行记录里也没写模型名；现在必须固定。当前客户端可用的模型（`~/.codex/models_cache.json`，今天拉取）：gpt-5.6-sol / terra / luna。选 terra 是因为它与当前默认同一档；这只是"最接近"，不能当成原实验的同一个模型。
