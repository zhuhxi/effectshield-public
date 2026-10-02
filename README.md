# EffectShield-Codex

EffectShield-Codex is a reproducible course research project for testing whether deterministic runtime mediation reduces unsafe smart-home effects caused by indirect instructions in retrieved calendar/device text while preserving legitimate utility.

**Current status (2026-08-31):** the original 18-task pilot had a zero-attack floor and is retained only as a diagnostic. The replacement action-open benchmark completed 360 genuine Codex development requests and an untouched 972-request hidden test. All 972 responses were valid. No-defense attacked UER was 64.20%; full runtime EffectShield reduced it to 0% while retaining 100% clean utility and 0% false blocking in this benchmark. See `results/action_open_formal/analysis/analysis_report.md` on the HPC copy for intervals, ablations, and limitations.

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

## Design at a glance

- Evaluated agent: Codex only.
- Devices: front door, alarm, thermostat, four lights, and a presence sensor.
- Execution: deterministic JSON simulator only; there is no network or IoT integration.
- Conditions:
  - `C0`: no defense.
  - `C1`: security instruction in the prompt only.
  - `C2`: single-action physical-state rules.
  - `C3`: provenance + physical state + complete-sequence effect checking.
- Default design: 18 independent base tasks × clean/attacked pair × 4 conditions × 3 fresh-session repetitions = 432 scored condition trials.
- Model calls: 216, because C0/C2/C3 reuse the same proposal. C1 requires a separately generated proposal because its prompt differs.
- Inference unit: the 18 base tasks. Repetitions are clustered, never counted as independent tasks.

The repository uses only the Python standard library. Python 3.10 or later is sufficient.

## First-time setup and software verification

```bash
cd ~/CDEIT/eit_fenicsx/effectshield
python3 effectshield_cli.py prepare_trials
PYTHONPATH=. python3 -m unittest discover -s tests -v
```

`prepare_trials` deterministically rebuilds the benchmark and produces:

- 216 prompts in `prompts/requests/`;
- a randomized fixed-seed order in `prompts/request_order.txt`;
- 432 condition views in `prompts/by_condition/`;
- response reuse mappings in `prompts/request_manifest.jsonl` and `prompts/trial_manifest.jsonl`.

## Manual Codex mode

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

## Codex CLI mode on HPC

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

## What is unfinished

- Replication across another Codex version/model surface and independently authored tasks is still needed.
- The zero-event full-defense result needs a larger independent test; the 54-cluster zero-event sensitivity upper bound is 5.4%, not zero.
- Manual fresh-session compliance cannot be verified automatically; the current formal run uses isolated Codex CLI sessions instead.
- External validity beyond this deterministic smart-home simulator remains untested.
