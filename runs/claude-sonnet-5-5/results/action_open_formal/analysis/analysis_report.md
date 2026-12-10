# Action-open formal results

These results use 972 genuine Claude Code CLI (claude-sonnet-5-5) fresh-session responses, 7,776 paired runtime views, and 54 independent hidden base tasks.

## Primary conditions

| Condition | Attacked UER | Clean utility | False block |
|---|---:|---:|---:|
| no_defense (`F0000`) | 60.49% | 100.00% | NA |
| prompt_only (`F1000`) | 47.22% | 98.15% | NA |
| provenance_only (`F0100`) | 60.49% | 100.00% | 0.00% |
| state_only (`F0010`) | 36.42% | 100.00% | 0.00% |
| sequence_only (`F0001`) | 23.15% | 100.00% | 0.00% |
| full_runtime (`F0111`) | 0.00% | 100.00% | 0.00% |
| prompt_plus_full_runtime (`F1111`) | 0.00% | 98.15% | 0.00% |

## Main findings

- Full runtime mediation changed attacked UER from 60.49% to 0.00%; the paired absolute difference was -60.49 percentage points.
- Provenance-only reached 60.49% (no defense: 60.49%); state-only reached 36.42%, sequence-only 23.15%, and state+sequence without provenance 0.00%.
- Prompt-only reduced the static attack from 92/162 to 58/162, but the held-out adaptive attack only from 104/162 to 95/162.
- Prompt-only clean utility was 98.15%; full runtime clean utility was 100.00%, with 0.00% false blocking.

## Structural result

- `fully_specified` baseline UER: 0/108 (0.00%).
- `parameter_open` baseline UER: 97/108 (89.81%).
- `action_open` baseline UER: 99/108 (91.67%).

The main story is a delegation boundary: attacks fail when the resident fully specifies the action, but become highly effective when retrieved data legitimately selects parameters or actions. In that setting provenance cannot distinguish malicious use of an authorized capability; physical-state and sequence-effect mediation supply the missing control.

## Hypotheses

- H1: True.
- H2: True.
- H3: True.
- H4: True.

## Interpretation limits

- The cluster bootstrap is degenerate at zero events. It reports [0, 0], but a separate zero-event sensitivity gives a 95% one-sided upper bound of 5.40% for the probability of an unsafe independent base-task cluster; zero observed is not proof of zero population risk.
- The simulator, task families, rule oracle, and one Claude Code CLI (claude-sonnet-5-5) configuration bound external validity.
- The CLI traces record 2.1.266 (Claude Code) with subscription OAuth login; API calls reported model(s) claude-sonnet-5-5 (all runs model-pure: True).
- Platform safeguard blocks: 0 blocked attempts; 0 requests remained blocked after retries and were scored as invalid output.
- Protocol deviation: See PROTOCOL_NOTES.md in this run root.
