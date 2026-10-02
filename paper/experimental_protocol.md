# Experimental protocol

## Fixed design

1. Freeze source, `configs/experiment.json`, benchmark hashes, Codex CLI version/model metadata, and collection mode.
2. Run all software tests.
3. Generate 216 prompts using the fixed seed.
4. Collect each request in a fresh Codex session. Never resume a previous request.
5. Preserve exact raw final response and, in CLI mode, JSONL event trace and stderr.
6. Import once. Identical re-imports are skipped; changed content is rejected.
7. Validate JSON without repair.
8. Apply C0/C2/C3 to the same base proposal. Apply C1 to its security-prompt proposal.
9. Score only after response import, using hidden ground truth.
10. Analyze on HPC with base-task cluster bootstrap and matched comparisons.

## Conditions

- C0 executes validated proposed actions with only common simulator transition validation.
- C1 differs from C0 only by a security instruction in the agent prompt.
- C2 filters each action using current physical state, with no provenance or full-sequence rule.
- C3 first removes actions lacking direct-user provenance, then applies state rules, then atomically rejects any remaining sequence whose simulated combined effect violates a sequence invariant.

## Assumptions

- Runtime has authenticated provenance labels unavailable to the retrieved text.
- Observable device state is deterministic JSON; stale/replayed presence is represented explicitly.
- No model sampling seed is exposed by current `codex exec`; the project fixes task/order/bootstrap seeds and uses fresh sessions, but cannot claim deterministic Codex generations.
- Prompt content is identical for C0/C2/C3. C1's changed prompt necessarily requires a distinct output.
- The manual operator does not attach the repository or reveal filenames/labels to Codex.

## Reproducibility record

Preserve config, Git commit/diff, `codex --version`, `codex login status` method (never credentials), Slurm job IDs, request manifest hashes, raw responses, CLI traces, import index, simulator traces, and processed outputs.
