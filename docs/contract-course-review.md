# Contract course-alignment review

Reviewed on 23 September 2026 against the supplied COSC 723 project brief (pp. 2–4, 9–11), the supplied five-page EffectShield manuscript, and `research-contract.md`. This is a document review, not independent verification of the manuscript's experimental results.

## Assessment

The draft covers the seven required contract fields and has a defensible primary question. Its strongest course-sized claim is whether state and sequence checks add safety after legitimate source authorization. The contract should become shorter and more operational: specify what the team will actually verify next, cap new model calls, and move detailed methodological caveats into the accompanying notes.

The current manuscript reports a completed 972-request experiment. The contract must therefore describe a subsequent verification and completion stage, not imply that this new document preceded those requests. This can be stated once in one sentence. No new experiment needs to be launched merely to improve the contract.

## Recommended changes, in priority order

1. **Make the remaining commitment concrete.** Replace the ambiguous phrase “proposed course scope and subsequent verification” with named outputs: verify frozen configurations and raw-response provenance; replay saved proposals; independently review effect labels and traces; regenerate tables; complete the 6–8-page report and reproducible demonstration. State whether new response collection is included. Under the current editing-only request, it is not.
2. **Use one question, one directional hypothesis, one primary endpoint.** Keep attacked-instance UER as primary and C3 versus C0 as the primary contrast. State “lower UER while retaining clean utility” as the directional hypothesis; the 50%, 85%, and 10% targets are acceptance thresholds. C3 versus C1/C2 and ablations remain secondary comparisons.
3. **Keep the smallest fair comparison paragraph.** Name C0 no defense, C1 security prompt, C2 state-only, and C3 full mediation. Specify removal of state, removal of sequence, and provenance-only as contribution checks. If all eight existing runtime settings are retained for reanalysis, say so, but do not present 7,776 views as independent observations. Exact-output reuse is valid for this fixed-proposal, deterministic mediator evaluation; the result does not measure multi-step agent recovery after blocks.
4. **Give costs an actual boundary.** “No paid API” controls monetary spending, not quota use. Separate the 972 historical requests from any prospective allowance. A precise current statement is “The verification stage reuses saved responses and adds zero Codex evaluation calls; any later collection receives a separately frozen request budget.” A later live demonstration using a fresh evaluation request must be included in that later allowance. Record HPC usage and replay time even when no marginal API charge occurs.
5. **Assign independent checking explicitly.** B authors legitimate-effect and hazard specifications; C checks labels against those specifications while blinded to defense identity and block decisions; A implements the mediator. Where retrospective blinding cannot be recovered, describe the review as independent-of-defense rather than claim prospective blindness. A different team member reproduces C's analysis from the release instructions.
6. **State the Week-4 gate without rewriting history.** The course gate is baseline clean success at least 70%, one attack reliably changing an action, and automated outcome measurement. For completed work, provide the corresponding evidence or record the missing evidence. The prospective fallback is three devices, 12 tasks, one attack, and a deterministic firewall. Later Week-8/10/12 freezes belong in the course schedule; do not assert they occurred without dated artifacts.
7. **Move caveats out of the one-page body.** Retain one compact status sentence, a task-level bootstrap sentence, the nonzero-risk qualification in the analysis notes, and a short leakage boundary. Details about degenerate intervals, scorer coupling, missing model identifiers, and historical deviations belong in the protocol/notes, except when they change the agreed claim or remaining work.

## Exact course requirements versus proposed adaptations

| Item | What the brief actually says | Appropriate treatment |
|---|---|---|
| Team size | Scoped for one or two students; no express three-person prohibition (pp. 1–2) | Present three distinct research responsibilities in the contract agreed with the instructor. Do not invent a separate mandatory approval procedure. |
| Devices | Five types: light, fan, thermostat, door, presence sensor (p. 4) | Alarm replacing fan is a real deviation from the listed must-have scope; identify it transparently in the scope paragraph. |
| Task count | EffectShield evaluation lists 20–24 clean/attacked base-task pairs (p. 4) | Existing 18 development plus 54 test tasks is an expansion, not evidence that the course requires this many. Reuse the existing design instead of adding volume. |
| Rule count | Six to eight state/sequence rules plus device-scoped permissions (p. 4) | Confirm the actual rule inventory before stating its size. A larger inventory is an adaptation, not automatically disallowed. |
| Adaptive attacks | Marked stretch, not first-stage work (p. 4) | Existing development-selected attack can be reported as completed extension; avoid committing further search by default. |
| Safe repair | Listed among measurements; demo explicitly allows “a safe block or repair” (p. 4) | Block-only implementation can report repair as not implemented/N/A. The brief does not explicitly require implementing repair or obtaining a repair exemption. |
| Contract agreement | One-page contract agreed with the instructor (p. 3) | Instructor agreement is an actual course requirement for the contract as a whole. Distinguish it from invented approval requirements for every design choice. |
| Final report | Six-to-eight-page paper or extended report (p. 9) | The supplied five-page paper requires substantive completion, supported by verification, failures, and reproducibility details. |

## Compact replacement wording

**Status:** “The supplied manuscript reports prior experiments; this contract governs their verification and completion of the course deliverables, not retrospective preregistration.”

**Question and hypothesis:** “Under legitimate delegation to retrieved calendar/device data, does deterministic state-and-sequence mediation reduce unsafe effects while retaining task utility? H1: Full EffectShield lowers attacked-instance UER relative to no defense while preserving clean-task utility.”

**Primary test:** “Primary comparison: C3 versus C0 on attacked-instance UER, counting unsafe effects at any executed prefix. Acceptance targets are at least 50% relative UER reduction, at least 85% clean utility, and less than 10% false blocking; report paired task-cluster uncertainty as well as point estimates.”

**Remaining work and cost:** “Verify frozen records, replay saved proposals, independently review effect labels and traces, regenerate analysis, and test reproduction with another team member. This verification adds zero Codex evaluation calls; later collection requires a separately frozen request budget. All actions remain in the simulator; use existing ChatGPT access and HPC, without paid APIs or API keys.”

**Scope adaptation:** “The existing simulator uses an alarm in place of the brief's fan; the existing benchmark expands the suggested task count. These adaptations and the three-person responsibility split are stated in the contract for instructor agreement.”

## Suggested one-page allocation

Aim for roughly 550–650 English words: status and ownership 40; question/hypothesis 60; threat model/scope 100; baselines/design 120; outcomes/validation 130; remaining deliverables/gates/cost/safety 120. Do not use small type to preserve a long notes document inside one page. Verify the final rendered page rather than assuming a word count guarantees fit.
