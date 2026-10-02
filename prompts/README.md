# Prompt handling

Run only files listed in `request_order.txt`. C0/C2/C3 share one `base` request; do not run their condition copies separately. C1 uses a separate `security_prompt` request. Every request must use a fresh Codex session.

Files in `by_condition/` exist for auditing the 432 condition trials; they are views of shared prompts, not additional model calls.
