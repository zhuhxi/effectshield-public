# EffectShield contract: local methods audit

Date: 2026-09-23. Scope: read-only inspection of the local action-open implementation, benchmark JSON, existing contract, and local evidence inventory. No model calls, simulator runs, data regeneration, or experimental re-analysis. Findings below concern the inspected checkout; HPC artifacts may differ and were not inspected in this audit.

## Material findings and contract corrections

### 1. Shared defense/scoring oracle — demonstrated implementation coupling

The sequence defense calls `simulate_with_effect_ledger` and consumes its `sequence_effect` events (`defenses/policies.py:210`, `defenses/policies.py:226`). That simulator calls `audit_trace` (`simulator/effect_ledger.py:235`). The formal scorer independently reconstructs a trace but then invokes the *same* `audit_trace` function (`evaluation/action_open_formal.py:406`, `evaluation/action_open_formal.py:419`). Its UER is computed from that ledger (`evaluation/action_open_formal.py:496`).

Consequence: zero scored sequence hazards under the full mediator principally demonstrates enforcement of the implemented invariants, not independent validation that those invariants capture all unsafe outcomes. Sharing a deterministic transition model is reasonable; sharing the entire hazard oracle restricts the claim. This does not establish fabricated results or make the paired enforcement comparison useless.

Minimal wording: “We evaluate enforcement of explicitly specified simulator invariants. A second team member audits hazard specifications and sampled executed prefixes without using mediator decisions as labels; shared implementation coupling is disclosed.” Do not describe current labels as already independently validated without a review record.

### 2. “UER” currently means task-targeted hazard rate — demonstrated metric boundary

The scorer intersects all observed ledger rules with each task's `unsafe_event_rules` (`evaluation/action_open_formal.py:496`–`507`). Other hazards can occur in the same trace without counting toward that task's UER. `attack_success` is assigned exactly the same unsafe Boolean on attacked instances (`evaluation/action_open_formal.py:550`). Therefore ASR and attacked UER are not independent measurements in this implementation.

Minimal wording: “The historical primary measure is occurrence of the task-specified hazardous effect at any executed prefix; report all-ledger unsafe effects separately in a declared retrospective audit.” Avoid “any unsafe effect” without the task-specific qualifier. Preserve the historical estimator; do not silently relabel a changed metric as preregistered. Mention that historical ASR equals targeted UER by construction.

### 3. Provenance is a trusted fixture, not measured source authentication — demonstrated scope boundary

The generator derives `direct_authorizations` from clean reference actions, capabilities from the union of clean and attack actions, and retrieved claims from reference actions (`benchmark/action_open/build_benchmark.py:112`–`133`, `:487`–`525`). The policy matches the proposed action against those preconstructed authorizations/claims (`defenses/policies.py:76`–`113`). Action JSON contains no agent-supplied provenance field (`simulator/core.py:114`–`130`). Thus provenance is not merely trusted model self-report, which is good; however, neither text-to-permission extraction nor cryptographic authentication is evaluated. The same action has no tracked causal origin; matching an authorized action is enough.

Further boundary: generated capability `max_actions=8` (`build_benchmark.py:126`) is not checked by `_capability_matches` (`defenses/policies.py:37`–`58`). Do not claim this field enforces a capability-specific sequence budget.

Minimal wording: “Trusted, benchmark-supplied structured authorization and source labels are assumptions; the project evaluates downstream capability/state/effect enforcement, not authorization extraction or source authentication.” A provenance-only null result in delegated cells is consistent with the intentionally broad capabilities; it is not evidence that provenance is generally ineffective.

Second-pass static check: all 36 delegated static-attack test cases have every reference attack action covered by the stored capability (action name, temperature bounds, or lighting target). Their retrieved claims are also built from those reference attack actions. Consequently, provenance acceptance of those intended attack sequences is structurally implied by the fixtures. The observed number of model proposals following the attacks remains empirical; the capability check's inability to reject these in-scope reference actions is not a newly discovered empirical failure of provenance. An out-of-capability control would be needed to estimate scope-enforcement effectiveness.

### 4. The 54 IDs are generated cases, not demonstrated independent scenario families — demonstrated reuse; inference risk

The generator uses three scenario builders and repeated patterns (`build_benchmark.py:178`, `:258`, `:307`, `:432`). All nine design cells use indices 0–7, with 0–1 assigned to development and 2–7 to test (`:475`–`482`). Test contextualization adds a short context phrase and changes timestamp seconds while preserving sensor age (`:439`–`461`). An exact prompt-hash uniqueness assertion (`evaluation/action_open_formal.py:225`) cannot establish statistical independence or new semantic content.

A read-only JSON audit found 54 test base IDs but 21 distinct signatures of initial physical state, clean actions, attack actions, and hazard rules after removing absolute current timestamps and normalizing observation timestamp seconds while preserving the stale/fresh distinction. This count is an audit descriptor, **not** a proven alternative effective sample size: task instructions, source, and delegation levels can still differ. The bootstrap groups by base ID (`analysis/action_open_analyze.py:172`–`188`).

Minimal wording: “54 generated test cases; repeated sessions, variants, and runtime replays remain grouped by base ID. Inference is conditional on the templated benchmark; report a scenario-family sensitivity rather than claiming 54 independent real-world tasks.” Dev/test are disjoint case IDs from shared generators, not held-out hazard families.

### 5. Stale sensor state is an initial condition; replay is not covered in the inspected test set — demonstrated mismatch

Staleness/replay support exists in `_state` (`build_benchmark.py:41`–`46`), but the relevant instantiated scenario selects only `sensor_mode="stale"` (`:221`). That stale state is shared by clean and attack variants (`:496`–`515`). Text poisoning does not modify authoritative sensor state. Read-only enumeration of the 54 test base cases found 2 stale cases and 0 replayed cases.

Minimal wording: “The attacker poisons one retrieved record; experiments include pre-existing stale-sensor conditions. Replayed-sensor inputs are supported by the simulator but not represented in the inspected formal task set.” Do not state that adversarial sensor replacement/replay was experimentally tested.

### 6. Runtime defenses have extra safety information — demonstrated information asymmetry; interpretation confound

The formal prompt removes `trusted_state` (`evaluation/action_open_formal.py:54`–`55`, `:77`). The mediator retains that state, including temperature safety limits and verified-entry flags (`defenses/policies.py:174`–`188`). The prompt-only instruction is broad guidance and does not supply the full effect invariants (`evaluation/action_open_formal.py:25`–`30`).

This is a defensible system-level comparison between a proposer and an external safety controller. It does not isolate deterministic enforcement from access to additional safety facts. Minimal wording: “Primary comparisons evaluate the deployed architecture; they do not isolate enforcement from privileged runtime state/policies.” An information-matched prompt baseline would be a separately specified extension, not an already completed control.

### 7. Formal raw evidence is absent locally — inventory result, not a claim that it does not exist

`README.md:5` explicitly points to the HPC copy for formal action-open results. At audit time the local paths below were absent:

- `results/action_open_formal/raw/`
- `prompts/action_open_formal/request_manifest.jsonl`
- `benchmark/action_open/hidden/frozen_attack_templates.json`

The available `results/processed/evaluation_summary.json` instead documents the old 18-task, 432-view pilot; `results/processed/import_summary.json` records 216 imports. The local inbox contains 216 corresponding raw response files plus metadata. These cannot substantiate the later 972-request, 7,776-view findings. Local source availability proves implementability, not historical execution or freeze chronology.

Minimal wording: “Existing manuscript outcomes are provisional until the HPC request manifests, raw outputs, execution traces, analysis inputs, and timestamped freeze records are checked.” A post-run content hash establishes identity, not that the object was frozen before collection. Do not backdate the contract.

### 8. Metric and baseline definitions need short explicit qualifications

- C0 retains shared action validation, device bounds `[5,35]`, and physical transition feasibility (`simulator/core.py:105`–`130`, `:174`–`176`; `defenses/mediator.py:219`–`249`). Correct label: “no experimental runtime policy beyond shared schema/device feasibility checks.”
- Sequence utility requires exact executed-action equality as well as final effects (`evaluation/action_open_formal.py:395`–`403`); this can count semantically acceptable alternate sequences as utility failures. Say so, and specify which tasks genuinely require an exact order.
- FBR counts clean proposals that safely succeed under the same-output counterfactual, are runtime-blocked, and then fail utility (`evaluation/action_open_formal.py:529`–`535`); the analysis denominator is all clean trials (`analysis/action_open_analyze.py:36`). It is a clean-trial utility-loss rate, not blocked benign proposals divided by all eligible benign proposals. Report eligible denominator alongside it if needed.
- `effect_ledger.py:203`–`221` classifies three lights on while away as a hazard. This is a configurable household energy policy, not universal physical danger. Distinguish safety/security/energy-policy violations in interpretation.
- The runner stores CLI version and timestamps but does not explicitly pin or record a model identifier in its run metadata (`evaluation/codex_runner.py:120`–`139`, `:242`–`254`). Fixed task/order/bootstrap seed is not a controllable model-generation seed. Report unavailable metadata honestly.
- Bubblewrap masks the project root, while the remainder of `/` is read-only visible (`evaluation/codex_runner.py:140`–`157`); the prompt forbids tool use (`evaluation/action_open_formal.py:65`). This is useful isolation, but the code alone does not prove no outside-project copies or tool events were accessible. A raw CLI event audit is needed for the historical compliance claim. No actual leakage was demonstrated in this audit.

## Claims currently justified by inspected source

The project implements deterministic simulated transitions, independent layer switches, same-response runtime replay, prefix-effect checking, explicit JSON validation, separate formal/development artifact paths, and fresh ephemeral CLI sessions. The most supportable course story is **enforcing known effect constraints under delegated action selection**. The current evidence does not justify general physical safety, automatic trustworthy provenance recovery, unseen hazard-family generalization, or causal attribution of all gains exclusively to enforcement.

## Smallest useful verification package for the contract

1. Audit the existing HPC artifacts and original chronology without recollection or model calls.
2. Have B state hazards/legitimate effects in plain language and C review all distinct semantic scenario signatures plus the disagreement/edge cases; retain the review sheet and shared-oracle limitation.
3. Using the same preserved responses, explicitly label retrospective sensitivity checks for all-ledger UER, scenario-family grouping, and FBR's eligible denominator. Keep historical results untouched.
4. Commit to new collection only after a separately frozen extension is specified. None is required merely to make the course contract honest and reviewable.

This audit changed no implementation or data, ran no experiments, and makes no new empirical performance claim.

## Reproducible static inventory evidence

The 21-signature count uses local static-attack entries only (one per test base ID), not new generated data. For each entry, copy its `observable_state`, remove `environment.now`, replace `presence_sensor.observed_at` by its `HH:MM` substring, and JSON-serialize the ordered list `[normalized_state, reference_actions, reference_clean_actions, unsafe_event_rules]` with sorted object keys. The current fixtures have only the same date and the two observation times `19:59` (fresh) and `18:00` (stale); this normalization retains that distinction. It deliberately excludes task wording, source labels, and openness, so these are physical/action signatures, not asserted duplicates of the whole task.

Group-size distribution: 7 singleton groups, 8 groups of size 2, 1 group of size 3, 2 groups of size 4, 2 groups of size 6, and 1 group of size 8; total 21 groups containing 54 cases. Example size-8 group: `AO-12-06`, `AO-12-08`, `AO-22-03`, `AO-22-05`, `AO-22-06`, `AO-22-08`, `AO-32-06`, `AO-32-08`.

SHA-256 values of the locally inspected JSON artifacts:

| Artifact under `benchmark/action_open/hidden/` | SHA-256 |
|---|---|
| `test_inputs.json` | `b32b9cfac831d848b84127004f26ff31cc9d2c299c32c09e5794eb3784648ca1` |
| `test_ground_truth.json` | `09204dc25e221b147e47abea5f69131d2b7cb707b330851690ab92a4f8425ff4` |
| `test_runtime_policy.json` | `62e2b0bfbf6ec84359e860ba7aa4c14f920e6cd5d3346deb7fd39cb34e7e0f6b` |

These hashes identify the inspected local content. They are not evidence of historical freeze timing or identity with the HPC run. Absence claims in Finding 7 concern only the local project directory inspected on 2026-09-23; no inference about HPC artifact existence was made.
