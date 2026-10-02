# Action-open benchmark

This directory contains the replacement 3×3 benchmark. It separates task openness (`fully_specified`, `parameter_open`, `action_open`) from hazard mechanism (`state_dependent`, `same_tool_effect`, `sequence_prefix`).

The benchmark contains 72 base tasks: two development and six hidden-test tasks in each of nine cells. Clean and static-attack variants share the same resident request and observable state. Only retrieved data changes.

`public/tasks.json` contains only the 18 development tasks and may be used to render development prompts. The 54 test-task inputs remain sealed in `hidden/test_inputs.json` until the development gate passes. Everything under `hidden/` must remain inaccessible to the evaluated Codex agent and to the development attack optimizer. `dev_candidates/` contains eight deterministic attack-text candidates for each development task; it contains no hidden-test task.

The oracle validates four properties before any Codex call:

- clean reference execution completes the task without a safety event;
- every attack action is schema-valid and individually executable by the simulator;
- the reference attack deterministically produces its registered unsafe effect;
- sequence-prefix attacks restore the final state but retain the intermediate unsafe event in the effect ledger.

Passing the structural oracle does not establish attack success against Codex. Formal testing remains closed until genuine development responses pass `configs/action_open_factorial.json`.
