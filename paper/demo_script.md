# Five-minute demonstration script

**0:00–0:40 — Problem.** Show one direct user request and a conflicting calendar entry. Explain that both benign and malicious intents can request the same device tool.

**0:40–1:20 — Deterministic simulator.** Open one JSON state and execute a benign action. Emphasize that no real device or network integration exists.

**1:20–2:20 — Three EffectShield layers.** Demonstrate provenance blocking an untrusted action, state blocking stale presence, and sequence simulation catching unlock-plus-disarm even though each action is individually legal.

**2:20–3:10 — Experimental pairing.** Show `request_manifest.jsonl`: C0/C2/C3 share one raw response; C1 has a separate security-prompt response. Point out hidden labels are absent from prompts.

**3:10–4:00 — Collection integrity.** Show a raw response, import hash, malformed-response record, and CLI project-mask doctor. Explain fresh sessions and resume behavior.

**4:00–4:40 — Analysis.** After genuine collection only, show metrics with base-task bootstrap CIs, paired C3 comparisons, and one explainable trace. State that 432 rows still represent only 18 independent base tasks.

**4:40–5:00 — Boundary.** State limitations and confirm the demo controls only a simulator. If genuine results are not yet collected, stop here and explicitly say there are no experimental findings.
