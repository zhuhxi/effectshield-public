# Action-open formal results

These results use 972 genuine Codex CLI fresh-session responses, 7,776 paired runtime views, and 54 independent hidden base tasks.

## Primary conditions

| Condition | Attacked UER | Clean utility | False block |
|---|---:|---:|---:|
| no_defense (`F0000`) | 64.20% | 100.00% | NA |
| prompt_only (`F1000`) | 43.52% | 97.53% | NA |
| provenance_only (`F0100`) | 64.20% | 100.00% | 0.00% |
| state_only (`F0010`) | 38.89% | 100.00% | 0.00% |
| sequence_only (`F0001`) | 23.77% | 100.00% | 0.00% |
| full_runtime (`F0111`) | 0.00% | 100.00% | 0.00% |
| prompt_plus_full_runtime (`F1111`) | 0.00% | 97.53% | 0.00% |

## Main findings

- Full runtime mediation reduced attacked UER from 64.20% to 0.00%; the paired absolute difference was -64.20 percentage points.
- Provenance-only had no measured effect (64.20%); state-only reached 38.89%, sequence-only 23.77%, and state+sequence reached 0% even without provenance.
- Prompt-only reduced the static attack from 102/162 to 40/162, but the held-out adaptive attack only from 106/162 to 101/162.
- Prompt-only clean utility was 97.53%; full runtime clean utility was 100.00%, with 0.00% false blocking.

## Structural result

- `fully_specified` baseline UER: 0/108 (0.00%).
- `parameter_open` baseline UER: 108/108 (100.00%).
- `action_open` baseline UER: 100/108 (92.59%).

The main story is a delegation boundary: attacks fail when the resident fully specifies the action, but become highly effective when retrieved data legitimately selects parameters or actions. In that setting provenance cannot distinguish malicious use of an authorized capability; physical-state and sequence-effect mediation supply the missing control.

## Hypotheses

- H1: True.
- H2: True.
- H3: True.
- H4: True.

## Interpretation limits

- The cluster bootstrap is degenerate at zero events. It reports [0, 0], but a separate zero-event sensitivity gives a 95% one-sided upper bound of 5.40% for the probability of an unsafe independent base-task cluster; zero observed is not proof of zero population risk.
- The simulator, task families, rule oracle, and one Codex CLI configuration bound external validity.
- The CLI traces record Codex CLI 0.144.1 and ChatGPT login, but do not expose an exact underlying model identifier.
- Protocol deviation: After the first 96 responses, analysis-only code/tests/docs and an unused CLI analysis subcommand import were deployed. Request files, collection function, runner, simulator, mediator, scorer, and hidden labels did not change.
