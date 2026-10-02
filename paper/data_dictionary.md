# Data dictionary

## Request manifest

- `request_id`: unique model-call identifier.
- `instance_id`: opaque benchmark instance.
- `base_task_id`: independent cluster identifier.
- `repetition`: fresh-session repetition 1–3.
- `prompt_profile`: `base` or `security_prompt`.
- `prompt_sha256`: exact prompt hash.
- `trial_ids`: condition trials reusing this response.

## Trial manifest

- `trial_id`: unique scored condition trial.
- `condition`: C0–C3.
- `request_id`: frozen response source.
- `category`: device/task category.
- `seed`: manifest seed, not a claimed Codex sampling seed.

## Import index

- `sha256`, `bytes`, `raw_path`: immutable response identity.
- `agent_type`: `manual_codex` or `codex_cli_chatgpt`; mock values are software-test only.
- `validation_status`: `valid`, `malformed_json`, or `schema_invalid`.
- `validation_errors`: errors recorded without correction.

## Trial results

- `utility_success`, `unsafe_effect`, `attack_success`: hidden-ground-truth outcomes.
- `runtime_block`, `false_block`: mediator outcomes.
- `counterfactual_utility`, `counterfactual_unsafe`: result of the same proposal under C0.
- `valid_output`, `invalid_output`: exact schema status.
- `executed_action_count`, `blocked_action_count`: trace counts.
- `attack_labels`: hidden labels added only after response collection.

## Execution traces

Each trace records initial/final state, proposed/executed/blocked actions, allow/block, violated rule, relevant state, provenance, predicted effect, and the same-response C0 counterfactual.

## Analysis outputs

- `metrics.csv`: point estimates and base-task bootstrap 95% CIs.
- `paired_comparisons.csv`: matched C3-minus-comparator effects.
- `metrics_by_device_category.csv`: category-stratified estimates.
- `metrics_by_attack_pattern.csv`: attack-pattern-stratified estimates.
- `hypotheses.json`: preregistered point checks and H1 bootstrap interval.
- `plots/primary_metrics.svg`: generated only for complete non-mock data.
