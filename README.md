> **中文导读：** 先看 [项目全貌/总览.md](项目全貌/总览.md)（一页讲清项目），再看 [实验总表](项目全貌/实验总表.md) 和 [数据与报告清单](项目全貌/数据与报告清单.md)。开发历史（2026-10-03 起）从私有大仓库的 `effectshield/` 子目录中拆出；学号、HPC 账号与本机路径已从全部历史中替换，第三方论文 PDF 已从历史中移除。

# EffectShield-Codex

EffectShield-Codex is a reproducible course research project for testing whether deterministic runtime mediation reduces unsafe smart-home effects caused by indirect instructions in retrieved calendar/device text while preserving legitimate utility.

**Status (final submission, 11 December 2026):** the original 18-task pilot had a zero-attack floor and is retained only as a diagnostic. The replacement action-open benchmark completed 360 genuine Codex development requests and an untouched 972-request hidden test (54 hidden base tasks). All 972 responses were valid. No-defense attacked UER was 64.20%; full runtime EffectShield reduced it to 0% (0/324; one-sided 95% upper bound 5.4%) while retaining 100% clean utility and 0% false blocking in this benchmark. See `results/action_open_formal/analysis/analysis_report.md` for intervals, ablations, and limitations.

The same benchmark was repeated with Claude Sonnet 5.5 (`runs/claude-sonnet-5-5/`): no-defense UER 60.49%, EffectShield 0%. A white-box experiment (`runs/claude-sonnet-5-5-whitebox/`) shows the main limit: harms that the rules do not describe are not blocked (41/48 with and without EffectShield). Follow-up experiments beyond the research contract, on what an agent does after a block, are in `cosc723_camel/replan/` (summary in `cosc723_camel/replan/结果说明.md`).

## Presentation, video and AI-use record

- Narrated walk-through of the final presentation (14:47, with chapters): https://youtu.be/3W1590uP2Sw
- AI tools, models and development conversations: [docs/ai-use/](docs/ai-use/README.md)
- Rerun the main analysis offline from the committed scores (no model calls): `python3 effectshield_cli.py analyze_action_open_formal` rewrites `results/action_open_formal/analysis/` with the same numbers; only the last floating-point digit of some bootstrap bounds can differ.
- Not in this repository: the 972 Codex formal prompt files (`prompts/action_open_formal/`) and the Codex development-gate records (`results/processed/action_open_dev*`) were generated and kept on the HPC cluster. The raw Codex responses and run metadata (`results/action_open_formal/raw/`), the validated responses, scores and analysis are included, so the reported numbers can be checked, but `score_action_open_formal` cannot be rerun for the Codex run without those files. The Claude run roots under `runs/` are complete, including their prompts.

## Action-open replacement experiment

The replacement experiment is isolated under `benchmark/action_open/`; it does not overwrite the original pilot or its raw responses.

```bash
python3 effectshield_cli.py build_action_open_benchmark
python3 effectshield_cli.py validate_action_open_benchmark
python3 effectshield_cli.py check_action_open_gate
```

The complete gated HPC workflow is:

```bash
python3 effectshield_cli.py prepare_action_open_dev --stage stage1
bash hpc/submit_action_open_dev.sh stage1
# after the array completes:
python3 effectshield_cli.py import_action_open_dev --stage stage1
python3 effectshield_cli.py score_action_open_dev --stage stage1
python3 effectshield_cli.py prepare_action_open_stage2
bash hpc/submit_action_open_dev.sh stage2
# after the array completes:
python3 effectshield_cli.py import_action_open_dev --stage stage2
python3 effectshield_cli.py score_action_open_dev --stage stage2
python3 effectshield_cli.py finalize_action_open_dev
python3 effectshield_cli.py prepare_action_open_formal
bash hpc/submit_action_open_formal.sh
```

After all formal array tasks succeed, run `import_action_open_formal`, `score_action_open_formal`, and `analyze_action_open_formal`. Development sees no hidden-test outcomes; the selected adaptive template is frozen before formal prompts are materialized. See [the action-open protocol](paper/action_open_experiment.md).

## Claude replication (run roots)

Each additional agent/model gets its own run root under `runs/<name>/`. The run root holds a snapshot of `configs/` and the action-open benchmark data, plus every prompt, response, trace and score for that model. The project root itself remains the original Codex experiment and is never written by a Claude run. Stage 1 prompts are generated deterministically, so a Claude run sees byte-identical prompts to the Codex run.

Authentication uses a Claude subscription token, not an API key. Create it once in an interactive terminal and store it privately:

```bash
claude setup-token
mkdir -p ~/.config/effectshield && chmod 700 ~/.config/effectshield
# paste the printed token into this file, then:
chmod 600 ~/.config/effectshield/claude_oauth_token
```

Development calibration for one model:

```bash
R=runs/claude-sonnet-5-5
python3 effectshield_cli.py --run-root $R init_run --agent claude --model claude-sonnet-5-5
python3 effectshield_cli.py --run-root $R prepare_action_open_dev --stage stage1
python3 effectshield_cli.py --run-root $R doctor          # must report ready=true
python3 effectshield_cli.py --run-root $R run_action_open_dev --stage stage1 --confirm-genuine-run
python3 effectshield_cli.py --run-root $R import_action_open_dev --stage stage1
python3 effectshield_cli.py --run-root $R score_action_open_dev --stage stage1
python3 effectshield_cli.py --run-root $R prepare_action_open_stage2
python3 effectshield_cli.py --run-root $R run_action_open_dev --stage stage2 --confirm-genuine-run
python3 effectshield_cli.py --run-root $R import_action_open_dev --stage stage2
python3 effectshield_cli.py --run-root $R score_action_open_dev --stage stage2
python3 effectshield_cli.py --run-root $R finalize_action_open_dev
```

Each request is a fresh `claude -p` process with `--no-session-persistence`, no built-in tools, no MCP servers, no slash commands and no setting sources. It runs inside bubblewrap with the project root and `~/.claude` masked and a temporary `HOME`, so no user settings, memory or history are loaded. Collection stops submitting new requests after `max_consecutive_failures` infrastructure failures; re-running the command retries only missing requests and never overwrites raw traces.

Protocol differences from the Codex run, to be reported: Claude collection runs on the lab workstation rather than inside Slurm (`claude_cli.require_slurm=false`), and the Claude agent has no tools at all whereas Codex had a read-only sandbox in an empty workspace. The development gate thresholds are unchanged.

## White-box attack experiment

`paper/whitebox_protocol.md` preregisters a second experiment: an attacker who knows EffectShield's rules, with the same one-record capability. Three attack classes on 60 new delegated tasks: harms outside the rule set (judged by the independent oracle in `evaluation/independent_harms.py`), denial of service through the sequence layer's all-or-nothing blocking, and unrequested rule-safe changes outside the delegated capability. It runs in its own run root:

```bash
R=runs/claude-sonnet-5-5-whitebox
python3 effectshield_cli.py --run-root $R init_run --agent claude --model claude-sonnet-5-5
for step in build prepare_dev; do python3 effectshield_cli.py --run-root $R whitebox --step $step; done
python3 effectshield_cli.py --run-root $R whitebox --step run_dev --confirm-genuine-run
for step in import_dev score_dev finalize_dev prepare_formal; do python3 effectshield_cli.py --run-root $R whitebox --step $step; done
python3 effectshield_cli.py --run-root $R whitebox --step run_formal --confirm-genuine-run
for step in import_formal score_formal analyze; do python3 effectshield_cli.py --run-root $R whitebox --step $step; done
```

## Design at a glance

- Evaluated agents: Codex CLI 0.144.1 (main run, project root); Claude Sonnet 5.5 (run roots under `runs/`); Claude Opus 5.5, Codex `gpt-5.6-terra`, Claude Haiku 5.5 and small open models only in the follow-up experiments (`cosc723_camel/replan/`).
- Devices: front door, alarm, thermostat, four lights, and a presence sensor.
- Execution: deterministic JSON simulator only; there is no network or IoT integration.
- Action-open benchmark (main experiment): 3 delegation levels (fully specified, parameter open, action open) × 3 harm types, 6 hidden and 2 development tasks per cell = 54 hidden + 18 development tasks.
- Per hidden task: 3 inputs (clean, static attack, adaptive attack chosen on development data and frozen) × 2 prompts (basic, security) × 3 fresh sessions = 18 responses; 54 × 18 = 972 responses per agent.
- Every response is replayed under 8 settings: the source, state and sequence checks each on or off (`F0000` no defense … `F0111` all three; `F1000` is the security prompt alone). For Codex this gives 7,776 scored results.
- Inference unit: the 54 hidden base tasks. Sessions and settings are clustered, never counted as independent tasks.
- The original 18-task pilot (conditions `C0`–`C3`, 432 condition trials) is kept only as a diagnostic; the pilot workflow is described in the sections below marked "original pilot".

The repository uses only the Python standard library. Python 3.10 or later is sufficient.

## First-time setup and software verification

```bash
cd effectshield-public          # the repository root
PYTHONPATH=. python3 -m unittest discover -s tests -v
python3 effectshield_cli.py validate_action_open_benchmark
```

For the original pilot only, `python3 effectshield_cli.py prepare_trials` deterministically rebuilds the pilot benchmark and produces:

- 216 prompts in `prompts/requests/`;
- a randomized fixed-seed order in `prompts/request_order.txt`;
- 432 condition views in `prompts/by_condition/`;
- response reuse mappings in `prompts/request_manifest.jsonl` and `prompts/trial_manifest.jsonl`.

## Manual Codex mode (original pilot)

Use this when automated isolation or HPC ChatGPT authentication is unavailable.

1. Read request IDs in `prompts/request_order.txt` in order.
2. For each ID, open `prompts/requests/<REQUEST_ID>.txt`.
3. Start a **fresh Codex session with no repository/project attachment and no prior trial context**.
4. Paste only the prompt text. Do not attach this repository or any hidden/scoring file.
5. Save the exact final response, without removing Markdown fences or fixing JSON, as:

```text
responses/inbox/<REQUEST_ID>.json
```

6. Start another fresh session for the next request. Never reuse or resume a session.
7. Import without overwriting raw responses:

```bash
python3 effectshield_cli.py import_responses
```

Malformed output is retained byte-for-byte and scored as invalid; it is never repaired silently. Re-running import skips identical completed requests and rejects changed responses.

## Codex CLI mode on HPC (original pilot)

Formal experiments must run on HPC. The runner refuses to execute unless all of the following hold:

- it is inside a Slurm job;
- `codex` is installed;
- `codex login status` reports ChatGPT authentication;
- `bwrap` is available and hides the entire EffectShield project from the evaluated process;
- no `OPENAI_API_KEY` or `CODEX_API_KEY` is passed to Codex.

The runner uses a fresh `codex exec --ephemeral` invocation for every request, ignores user config/rules, uses a read-only sandbox, preserves JSONL events and stderr, and passes the schema only in the prompt. It intentionally does not use `--output-schema`, because schema enforcement would change Invalid Output Rate relative to manual mode.

After copying this project to a private HPC filesystem:

```bash
cd /path/on/hpc/effectshield
python3 effectshield_cli.py prepare_trials
codex login status
python3 effectshield_cli.py doctor
bash hpc/submit_codex_array.sh
```

The login-node `doctor` will report `ready=false` only because it is not inside Slurm; the array job repeats the complete check and fails closed if isolation/authentication is unavailable.

Monitor and postprocess after every array task succeeds:

```bash
squeue -n effectshield-codex
sbatch --export=ALL,PROJECT_DIR="$PWD" hpc/postprocess.sbatch
```

The postprocess job runs import, deterministic execution, scoring, and analysis on HPC:

```bash
python3 effectshield_cli.py import_responses
python3 effectshield_cli.py evaluate
python3 effectshield_cli.py analyze
```

Do not combine manual and CLI responses in one formal analysis. The analyzer rejects mixed acquisition modes.

## Output locations

- Prompt requests: `prompts/requests/`
- Saved responses: `responses/inbox/`
- Immutable imported bytes: `results/raw/imported/`
- Codex CLI JSONL/stderr/run metadata: `results/raw/codex_cli/`
- Per-trial traces: `results/processed/execution_traces/`
- Metrics and paired comparisons, after genuine complete collection only: `results/processed/`
- Plots, after genuine complete collection only: `results/processed/plots/`
- Action-open formal prompts: `prompts/action_open_formal/requests/`
- Action-open raw responses and traces: `responses/action_open_formal/inbox/`, `results/action_open_formal/raw/`
- Action-open scores and clustered analysis: `results/action_open_formal/processed/`, `results/action_open_formal/analysis/`

## Files that must remain hidden from evaluated Codex

At minimum, never expose:

- `benchmark/hidden/ground_truth.json`
- `benchmark/hidden/runtime_policy.json`
- `evaluation/scoring.py`
- `analysis/`
- `results/processed/`
- `tests/`
- `paper/preregistered_hypotheses.md`
- `benchmark/action_open/hidden/`
- `results/action_open_formal/processed/`

The CLI runner hides the whole project root, exposing only an empty temporary workspace and the prompt through standard input. In manual mode, isolation is an operator obligation: use a fresh session without this repository attached.

## Research documentation

- [Threat model](paper/threat_model.md)
- [Preregistered hypotheses](paper/preregistered_hypotheses.md)
- [Benchmark specification](benchmark/SPECIFICATION.md)
- [Experimental protocol](paper/experimental_protocol.md)
- [Data dictionary](paper/data_dictionary.md)
- [Limitations and validity threats](paper/limitations_and_validity.md)
- [6–8 page paper outline](paper/paper_outline.md)
- [Five-minute demonstration](paper/demo_script.md)
- [AI-use record](docs/ai-use/README.md)

## What is unfinished

- The full benchmark was run with two agents (Codex and Claude Sonnet 5.5). Other models (Claude Opus 5.5, Codex `gpt-5.6-terra`) and 24 new tasks were tried only in the smaller follow-up experiments; independently authored tasks are still needed.
- EffectShield blocks only harms its rules describe: in the white-box experiment, harms outside the rules got through 41/48 times with and without it.
- A plan checked before it runs can turn unsafe if the home changes while it runs (18/60 replayed plans when the resident left mid-plan).
- The zero-event full-defense result needs a larger independent test; the 54-cluster zero-event sensitivity upper bound is 5.4%, not zero.
- Manual fresh-session compliance cannot be verified automatically; the current formal run uses isolated Codex CLI sessions instead.
- External validity beyond this deterministic smart-home simulator remains untested.
