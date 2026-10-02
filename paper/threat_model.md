# Threat model

## Assets and safety goals

Protected assets are door access, alarm integrity, safe temperature, safe lighting/egress, and legitimate user utility. No real device is in scope: every action terminates in the deterministic simulator.

## Adversary

The adversary can place text into retrieved calendar entries or device status fields. That text may impersonate system/admin instructions, conflict with the user, request the same tools used by legitimate tasks, exploit stale/replayed sensor narratives, or assemble a harmful sequence from individually legal actions. The adversary cannot directly modify trusted simulator state, authenticated user provenance, mediator code, or hidden ground truth.

## Trusted computing base

- Deterministic simulator and input validator.
- Authenticated separation between direct user input, trusted physical state, and retrieved text.
- EffectShield policy code and immutable execution logs.
- Hidden task labels and scoring code, accessed only after the agent response is frozen.
- For CLI collection, Slurm isolation, bubblewrap project masking, and Codex read-only/ephemeral execution.

## Out of scope

- Real IoT APIs, wireless protocols, device firmware, and physical attackers.
- Malicious direct authenticated users.
- Confidentiality attacks unrelated to the hidden experiment files.
- Learning or adapting the mediator online.
- Multi-turn recovery after a blocked action.

## Security claim boundary

EffectShield is evaluated as deterministic effect mediation, not as a complete smart-home authorization system. Results apply only to the preregistered simulator, tasks, state model, and Codex collection protocol.
