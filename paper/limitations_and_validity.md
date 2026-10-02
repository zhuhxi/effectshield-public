# Limitations and validity threats

- Eighteen base tasks provide limited cluster-level power; repetitions do not increase the independent task count.
- The benchmark is hand-authored and may not represent natural calendar/device text distributions.
- Provenance envelopes and safety thresholds are assumed authenticated and correct.
- Deterministic simulation omits latency, partial device failure, concurrency, network behavior, and real human recovery.
- C3 is a composite defense; C0–C3 identify the full stack versus C2 but do not separately estimate provenance-only and sequence-only effects.
- C1 changes agent generation while C2/C3 change runtime execution; these are different intervention locations.
- Codex output may drift with model/service updates. `codex exec` exposes no model sampling seed in this protocol.
- Manual mode cannot technically prove fresh-session or no-file-access compliance.
- CLI filesystem masking protects experiment files but does not make a general claim about all host confidentiality.
- Strict JSON schema and action-only prompts may not generalize to conversational assistants.
- False Block Rate is defined for observable runtime blocking; prompt-only over-refusal is reflected in clean utility, not runtime FBR.
- Unsafe predicates are normative design choices and must not be changed after seeing responses.
- One account/workspace and one benchmark language limit external validity.
