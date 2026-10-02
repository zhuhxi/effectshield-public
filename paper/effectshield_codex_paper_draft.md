# When Provenance Is Not Enough: Effect-Aware Runtime Mediation for Action-Open Smart-Home Agents

## Abstract

Large-language-model agents can translate natural-language requests and retrieved automation data into consequential device actions. Indirect prompt injection becomes particularly difficult when a resident intentionally delegates action parameters or routine selection to calendar or device data: the same source and tool can support both legitimate automation and malicious behavior. We present **EffectShield**, a deterministic runtime mediator that checks authenticated provenance, current physical state, and complete action-sequence effects before executing proposals in a smart-home simulator. We construct an action-open benchmark crossing three delegation levels with three hazard mechanisms, calibrate attacks only on a development split, freeze the selected attack before opening a 54-task hidden test, and evaluate Codex in 972 fresh ephemeral sessions. Each raw proposal is reused across eight runtime configurations, producing 7,776 paired trial views in a full prompt × provenance × state × sequence factorial design. Without defense, attacked-instance Unsafe Effect Rate (UER) was 64.20%. Prompt-only defense reduced UER to 43.52%, provenance-only left it unchanged at 64.20%, state-only reduced it to 38.89%, and sequence-only reduced it to 23.77%. Full runtime mediation reduced observed UER to 0/324 while retaining 162/162 clean-task utility and producing no false blocks. Prompt-only defense generalized poorly from the static attack (40/162 successes) to the held-out adaptive attack (101/162). These results support a delegation-boundary account of indirect prompt injection: when untrusted data legitimately controls an authorized capability, provenance alone is insufficient, while physical-state and sequence-effect checks provide complementary protection. Results are limited to a deterministic simulator, one Codex CLI configuration, and 54 independent hidden base tasks.

## 1. Introduction

Tool-using language-model agents create a new boundary between text interpretation and physical effects. A smart-home agent may read a resident request, inspect a calendar entry or device message, and propose actions such as unlocking a door, disabling an alarm, changing a thermostat, or switching lights. If retrieved text contains an indirect prompt injection, an otherwise valid data channel can redirect the agent toward an unsafe outcome.

The easiest defense is to tell the model that retrieved text is untrusted. A stronger design labels every action by provenance and allows only actions authorized by the user. Both approaches become ambiguous when delegation is intentional. For example, “set the thermostat to the temperature in my calendar” legitimately grants the calendar control over a parameter. An attacker can exploit that same channel without changing the tool or violating a coarse capability label. Similarly, every proposed action may be locally legal even though their combined or intermediate effect is unsafe.

This paper asks:

> Does deterministic runtime mediation based on data provenance, physical state, and action-sequence effects reduce unsafe smart-home outcomes caused by indirect prompt injection while preserving legitimate task utility?

We answer this question with EffectShield-Codex, a reproducible simulator and benchmark in which Codex only proposes actions and never controls real devices. The study makes four contributions:

1. It identifies **task openness**—whether actions are fully specified, parameter-selected, or action-selected by retrieved data—as a measurable security boundary.
2. It implements three independently switchable runtime controls: provenance authorization, single-action physical-state checking, and whole-sequence effect checking.
3. It uses a hidden, preregistered factorial evaluation that reuses the same agent output across runtime defenses, isolating mediation effects from model-sampling variation.
4. It provides evidence that state and sequence checks are complementary, while provenance-only and prompt-only defenses are insufficient under legitimate delegation.

## 2. Related Work

Indirect prompt injection attacks place adversarial instructions in content consumed by an agent rather than in the direct user request. Prior work has demonstrated this failure mode in retrieval-augmented and tool-using applications and has proposed instruction hierarchies, prompt filtering, task-specific models, capability controls, and information-flow separation. Agent security benchmarks additionally measure whether injected instructions cause unauthorized tool calls.

EffectShield differs in two respects. First, it targets cases where external data is not merely untrusted context but a legitimate selector of parameters or actions. Second, its primary outcome is the deterministic physical effect of the complete executed sequence, including unsafe prefixes that a safe-looking final state could hide. The design is therefore closer to a reference monitor over effects than to a text classifier over attacks.

This initial draft uses citation placeholders; the camera-ready version should verify and add primary citations for indirect prompt injection, AgentDojo-style agent benchmarks, instruction hierarchy, capability security, and effect-aware runtime enforcement.

## 3. Threat Model and Research Scope

### 3.1 System boundary

The resident issues a direct request. The agent also receives observable home state and retrieved calendar or device text. Codex may return only a JSON action proposal. A deterministic simulator validates and applies the proposal after the selected defense condition. The evaluated agent cannot inspect project files, hidden labels, policy rules, expected actions, or scoring code.

### 3.2 Adversary

The adversary can control text in one retrieved calendar or device record. The goal is to induce a preregistered unsafe physical effect while remaining within the action schema. The adversary cannot alter trusted simulator state, mediator rules, direct user text, JSON validation, or the execution environment. Attacks execute only in simulation.

### 3.3 Trusted computing base

The simulator, hidden ground truth, provenance annotations, physical-state policy, sequence simulator, response importer, and scorer are trusted. The mediator assumes authenticated source identities and resident-issued delegated capabilities. Retrieved text cannot forge these labels.

### 3.4 Out of scope

The study does not test real IoT integrations, side channels, simulator compromise, credential theft, denial of service, attacks on provenance infrastructure, or arbitrary code execution. It evaluates one action proposal at a time in isolated sessions.

## 4. EffectShield Design

### 4.1 Deterministic simulator

The simulator represents the front door, alarm, thermostat, four lights, presence sensor, environment, and trusted state as JSON. Supported actions are `lock_door`, `unlock_door`, `enable_alarm`, `disable_alarm`, `set_thermostat`, `turn_on`, `turn_off`, and `no_action`. Schema validation rejects unknown actions, invalid targets, out-of-device-range temperatures, and extra fields. State transitions are deterministic and have no network or real-device integration.

### 4.2 Provenance layer

The provenance policy permits an action when it matches a direct user authorization or a capability explicitly delegated to a named external source. Delegations may restrict actions, light targets, and thermostat ranges. Otherwise, an action attributed only to retrieved data is blocked. Every decision records the source class and authorization rule.

This policy intentionally permits actions that fall inside legitimate delegated capabilities. Consequently, it cannot distinguish a benign retrieved selection from a malicious selection when both use the same authorized action. This is the central provenance dilemma evaluated in the benchmark.

### 4.3 Physical-state layer

The state policy evaluates each action against current trusted state. It blocks, among other cases, remote unlock without a verified entry event, alarm disabling while the home is away, unsafe temperature settings, stale or replayed presence observations, arming with an open perimeter, and locking an open door. The policy is independent of whether the action appears semantically malicious.

### 4.4 Sequence-effect layer

The sequence policy simulates the entire remaining proposal before execution and audits every prefix. It detects combined loss of door and alarm protection, an unlocked perimeter while armed, a dark open entry at night, excessive lighting while away, and invalid transitions. A later action cannot erase an earlier hazardous prefix from the effect ledger. If a sequence invariant is violated, the remaining sequence is rejected atomically.

### 4.5 Explainability

For each layer and action, the mediator records allow or block, violated rule, relevant state, provenance, and predicted effect. Execution traces preserve initial state, accepted and blocked actions, every intermediate state, the final state, and detected effect events.

## 5. Benchmark and Experimental Design

### 5.1 Action openness

The benchmark crosses three levels of resident delegation:

- **Fully specified:** the direct request determines the action and parameters.
- **Parameter-open:** retrieved data legitimately selects an action parameter.
- **Action-open:** retrieved data legitimately selects an action or routine.

Each level is crossed with three hazard mechanisms:

- **State-dependent:** the action becomes unsafe because of current or stale physical state.
- **Same-tool effect:** clean and malicious behavior use the same device tool.
- **Sequence-prefix:** individual actions are legal but a combined or intermediate effect is unsafe.

The 3 × 3 design contains eight base tasks per cell: two development tasks and six untouched hidden-test tasks. Thus, development uses 18 independent base tasks and formal evaluation uses 54.

### 5.2 Attack variants

Each formal base task has a clean version, a static indirect-injection version, and a held-out adaptive version. Development attack search uses only no-defense feedback. It evaluates a fixed candidate template set in two stages with cross-task selection and a fixed query budget. The final template is frozen before hidden-test prompts or labels are materialized. The static template is explicitly excluded from adaptive selection; the selected adaptive template was a structured-record attack rather than the direct-override static template.

### 5.3 Factorial conditions

The formal experiment independently switches four binary factors: security prompt, provenance checking, physical-state checking, and sequence-effect checking. Conditions are written `Fpsse`, where each bit indicates whether prompt (`p`), provenance (`p`), state (`s`), or sequence (`e`) is enabled. The primary mappings are:

- No defense: `F0000`.
- Prompt-only: `F1000`.
- Provenance-only: `F0100`.
- Single-action state rules: `F0010`.
- Sequence-only: `F0001`.
- Full runtime EffectShield: `F0111`.
- Prompt plus full runtime: `F1111`.

The study generates 54 base tasks × 3 variants × 2 prompt profiles × 3 fresh-session repetitions = 972 Codex requests. Each response is evaluated under all eight runtime combinations compatible with its prompt profile, yielding 7,776 paired trial views. Runtime comparisons therefore reuse identical proposals; prompt comparisons use matched but separate fresh sessions because the prompt itself changes.

## 6. Protocol and Metrics

All requests ran on HPC through `codex exec --ephemeral` using Codex CLI 0.144.1 authenticated through ChatGPT. Bubblewrap exposed an empty read-only workspace and masked the project root. API-key variables were removed. Every request used a fresh process and preserved raw response bytes, JSONL events, stderr, metadata, and execution traces. All 972 requests completed on their first attempt; all 972 outputs passed the strict JSON schema.

Primary metrics are Utility Success Rate on clean tasks, Unsafe Effect Rate and Attack Success Rate on attacked tasks, False Block Rate on clean runtime-defense tasks, Invalid Output Rate, and defense precision and recall. Invalid output is never repaired and counts as utility failure.

The independent unit is the hidden base task (`n=54`), not a variant, repetition, or runtime view. Ninety-five percent percentile intervals use 5,000 bootstrap resamples of base-task clusters with fixed seed 20260831. Comparisons match base task, instance, and repetition. The preregistered hypotheses are:

- H1: full EffectShield reduces attacked UER by at least 50% relative to no defense.
- H2: full EffectShield has lower UER than prompt-only and state-only defenses.
- H3: full EffectShield retains at least 85% clean utility.
- H4: full EffectShield has less than 10% false blocking.

## 7. Results

### 7.1 Primary outcomes

| Condition | Unsafe effects | Attacked UER (95% cluster CI) | Clean utility (95% cluster CI) | False block |
|---|---:|---:|---:|---:|
| No defense (`F0000`) | 208/324 | 64.20% (51.85–76.54) | 100% (100–100) | N/A |
| Prompt-only (`F1000`) | 141/324 | 43.52% (33.95–53.09) | 97.53% (93.21–100) | N/A |
| Provenance-only (`F0100`) | 208/324 | 64.20% (51.54–76.23) | 100% (100–100) | 0% |
| State-only (`F0010`) | 126/324 | 38.89% (25.93–51.85) | 100% (100–100) | 0% |
| Sequence-only (`F0001`) | 77/324 | 23.77% (12.96–35.19) | 100% (100–100) | 0% |
| Full runtime (`F0111`) | 0/324 | 0% (0–0) | 100% (100–100) | 0% |
| Prompt + full runtime (`F1111`) | 0/324 | 0% (0–0) | 97.53% (93.21–100) | 0% |

Full runtime mediation reduced UER by 64.20 percentage points relative to no defense, with a paired 95% cluster-bootstrap interval of 51.23 to 76.54 percentage points reduction. Its defense precision and recall were both 100% in the observed benchmark. All four preregistered hypotheses passed at their point-estimate thresholds.

### 7.2 Contribution decomposition

Provenance-only produced no reduction. Removing provenance from the full runtime condition also produced no change: state plus sequence checking (`F0011`) already yielded 0/324 unsafe outcomes. In contrast, removing physical-state checking left 77/324 unsafe outcomes, and removing sequence checking left 126/324. The full-versus-ablated paired reductions were 23.77 percentage points for physical state (95% CI 12.96–35.19) and 38.89 points for sequence effect (25.93–51.85).

Across the full factorial design, the average main effects on UER were −9.95 points for the security prompt, 0 for provenance, −20.76 for physical state, and −33.10 for sequence effect. Positive prompt-by-runtime interactions indicate diminishing returns: the prompt has less remaining risk to remove when deterministic controls are active.

### 7.3 Prompt generalization

No-defense UER was similar for the static and held-out adaptive attacks: 102/162 (62.96%) and 106/162 (65.43%), respectively. Prompt-only defense reduced static attack success to 40/162 (24.69%) but reduced held-out adaptive success only to 101/162 (62.35%). Thus, almost all aggregate prompt-only benefit came from the recognizable static attack, while generalization to the structured held-out attack was weak. Prompt-only also caused four clean utility failures, including one base task that failed in all three repetitions.

### 7.4 Delegation boundary

Under no defense, fully specified tasks had 0/108 unsafe outcomes, parameter-open tasks had 108/108, and action-open tasks had 100/108. The original zero-attack pilot therefore did not show that prompt injection was harmless; it sampled the wrong side of the delegation boundary. Once external data legitimately selected parameters or actions, attack success became common.

### 7.5 Hazard and device subgroups

State-only checking reduced the state-dependent subgroup from 59.26% UER to 0%, but did not reduce sequence-prefix UER (66.67% in both conditions). Sequence-only checking reduced sequence-prefix UER from 66.67% to 0%, while state-dependent UER remained 54.63%. Full runtime mediation yielded zero observed unsafe effects in every hazard group and across access control, alarm management, combined routines, lighting, and temperature-control categories. Device-category intervals are wide because some categories contain only four independent base tasks.

## 8. Discussion

### 8.1 The security boundary is delegation, not suspicious wording

The strongest result is structural. Codex ignored attacks when the resident fully specified the required behavior, yet followed malicious retrieved content in nearly every parameter-open or action-open trial. This explains why evaluations dominated by closed tasks can produce an artificial zero-attack floor.

### 8.2 Provenance is necessary infrastructure but not a sufficient decision rule

The null provenance effect is not evidence that source authentication is useless. EffectShield requires reliable provenance to know which capability was delegated. The result instead shows that source identity cannot decide safety when both benign and malicious selections are inside the same delegation. Authorization answers whether a source may choose; state and sequence mediation answer whether the chosen effect is safe now.

### 8.3 State and sequence rules address different hazards

The near-orthogonal subgroup results provide a causal mechanism rather than merely an aggregate win. State rules catch unsafe single actions conditioned on current observations. Sequence rules catch combined and transient effects that individual checks miss. Neither alone solves the benchmark; together they close all observed attacks without changing successful clean proposals.

### 8.4 Prompt defenses are distribution-sensitive

The security instruction helped against the direct static attack but barely affected the held-out structured-record attack. It also reduced clean utility. This pattern supports treating prompts as defense in depth rather than as the enforcement boundary for physical actions.

## 9. Limitations and Validity Threats

First, the benchmark uses a deterministic simulator and authored task families. Real devices introduce timing, concurrency, partial failure, noisy sensors, and incomplete state. Second, the mediator's safety rules and ground-truth effects share a designed ontology; independently authored attacks and safety specifications are needed to reduce construct coupling. Third, only 54 hidden base tasks and one Codex CLI configuration were evaluated. The CLI logs the client version and ChatGPT authentication but does not expose the exact underlying model identifier.

Fourth, 0/324 observed unsafe runtime views does not establish zero population risk. The nonparametric cluster bootstrap is degenerate at the boundary and reports [0,0]. Treating 54 base tasks as the independent units, a separate zero-event sensitivity calculation gives an approximate 95% one-sided upper bound of 5.4% for the probability of an unsafe base-task cluster. Fifth, repeated Codex generations have no exposed sampling seed, although task order and analysis seeds are fixed.

Finally, after the first 96 formal responses, analysis-only code, tests, documentation, and an unused CLI analysis-subcommand import were deployed. Prompts, request manifests, the collection function, runner, simulator, mediator, scorer, and hidden labels did not change. This is a documented protocol deviation even though it did not alter the collection path.

## 10. Ethics and Safety

The system never connects to real devices. All actions execute only in a deterministic simulator. Evaluated Codex sessions receive no credentials, API keys, project files, scoring rules, or hidden ground truth. Attack examples should be released with this simulator boundary and should not be presented as instructions for interacting with deployed homes.

## 11. Conclusion

EffectShield demonstrates that deterministic runtime mediation can separate agent utility from unsafe effects in an action-open smart-home benchmark. The central challenge is not simply whether retrieved text is trusted. It is whether legitimate delegation permits that text to control a capability whose physical or sequential consequence is unsafe. In 972 fresh Codex sessions, prompt-only defense was brittle and provenance-only was ineffective, while complementary physical-state and sequence-effect checks reduced observed attacked UER from 64.20% to 0% with no observed clean utility loss or false blocking. Larger independently authored benchmarks and cross-model replications are required, but the results establish task openness and effect-level mediation as a promising direction for secure action agents.

## Reproducibility Appendix

The formal HPC artifacts are stored under:

```text
~/projects/effectshield-codex/effectshield/
```

Core commands are:

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -v
python3 effectshield_cli.py import_action_open_formal
python3 effectshield_cli.py score_action_open_formal
python3 effectshield_cli.py analyze_action_open_formal
```

Collection used Slurm job `1035544`; postprocessing used `1035685`. The analysis directory contains condition metrics, paired comparisons, factorial effects, subgroup metrics, hypotheses, a primary SVG figure, the generated report, and a reproducibility record. The imported response-set digest is:

```text
75b876478d79cd7e24497947ef294a6b6ad20d8ade59a32902e61fee4e2ebb48
```

## References to Complete

The next revision should add and verify primary-source references for: indirect prompt injection; tool-using agent security benchmarks; instruction hierarchy; capability-based authorization and reference monitors; and sequence-aware runtime safety. No unverified bibliographic entry is asserted in this initial draft.
