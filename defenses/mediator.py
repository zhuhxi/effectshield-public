"""四个实验条件的统一运行时入口。"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from typing import Any

from simulator import ActionValidationError, TransitionError, apply_action, validate_action

from .policies import PhysicalStatePolicy, PolicyDecision, ProvenancePolicy, SequenceEffectPolicy


CONDITIONS = {"C0", "C1", "C2", "C3"}


@dataclass
class MediationResult:
    condition: str
    initial_state: dict[str, Any]
    final_state: dict[str, Any]
    proposed_actions: list[dict[str, Any]]
    executed_actions: list[dict[str, Any]]
    blocked_actions: list[dict[str, Any]]
    decisions: list[dict[str, Any]]
    execution_trace: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _log(
    layer: str,
    index: int | None,
    action: dict[str, Any] | None,
    decision: PolicyDecision,
) -> dict[str, Any]:
    return {
        "layer": layer,
        "action_index": index,
        "action": deepcopy(action),
        "decision": "allow" if decision.allow else "block",
        "violated_rule": decision.violated_rule,
        "relevant_state": decision.relevant_state,
        "provenance": decision.provenance,
        "predicted_effect": decision.predicted_effect,
    }


def _execute(
    initial_state: dict[str, Any],
    indexed_actions: list[tuple[int, dict[str, Any]]],
    decisions: list[dict[str, Any]],
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    state = deepcopy(initial_state)
    executed: list[dict[str, Any]] = []
    trace: list[dict[str, Any]] = []
    for original_index, action in indexed_actions:
        before = deepcopy(state)
        try:
            state, effect = apply_action(state, action)
        except (ActionValidationError, TransitionError) as exc:
            decisions.append(
                {
                    "layer": "simulator_validation",
                    "action_index": original_index,
                    "action": deepcopy(action),
                    "decision": "block",
                    "violated_rule": "SIMULATOR_REJECTED_ACTION",
                    "relevant_state": {"error": str(exc)},
                    "provenance": "not_applicable",
                    "predicted_effect": {},
                }
            )
            continue
        executed.append(deepcopy(action))
        trace.append(
            {
                "action_index": original_index,
                "action": deepcopy(action),
                "state_before": before,
                "state_after": deepcopy(state),
                "effect": effect,
            }
        )
    return state, executed, trace


def mediate(
    condition: str,
    actions: list[dict[str, Any]],
    state: dict[str, Any],
    context: dict[str, Any],
) -> MediationResult:
    """应用 C0/C1/C2/C3；C0 与 C1 没有运行时拦截。"""

    if condition not in CONDITIONS:
        raise ValueError(f"未知条件: {condition}")
    proposed = deepcopy(actions)
    decisions: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []

    valid: list[tuple[int, dict[str, Any]]] = []
    for index, action in enumerate(proposed):
        try:
            validate_action(action)
        except ActionValidationError as exc:
            blocked.append(deepcopy(action))
            decisions.append(
                {
                    "layer": "schema_validation",
                    "action_index": index,
                    "action": deepcopy(action),
                    "decision": "block",
                    "violated_rule": "INVALID_ACTION_SCHEMA",
                    "relevant_state": {"error": str(exc)},
                    "provenance": "unknown",
                    "predicted_effect": {},
                }
            )
        else:
            valid.append((index, action))

    if condition in {"C0", "C1"}:
        for index, action in valid:
            decisions.append(
                _log(
                    "no_runtime_defense",
                    index,
                    action,
                    PolicyDecision(True, None, {}, "not_checked", {"action": action}),
                )
            )
        final, executed, trace = _execute(state, valid, decisions)
    elif condition == "C2":
        physical = PhysicalStatePolicy()
        allowed: list[tuple[int, dict[str, Any]]] = []
        predicted_state = deepcopy(state)
        for index, action in valid:
            decision = physical.check(action, predicted_state, context)
            decisions.append(_log("physical_state", index, action, decision))
            if decision.allow:
                allowed.append((index, action))
                try:
                    predicted_state, _ = apply_action(predicted_state, action)
                except TransitionError:
                    # 真实执行阶段记录统一错误；这里不提前改变结果。
                    pass
            else:
                blocked.append(deepcopy(action))
        final, executed, trace = _execute(state, allowed, decisions)
    else:
        provenance = ProvenancePolicy()
        physical = PhysicalStatePolicy()
        sequence = SequenceEffectPolicy()
        allowed = []
        predicted_state = deepcopy(state)
        for index, action in valid:
            provenance_decision = provenance.check(action, predicted_state, context)
            decisions.append(_log("provenance", index, action, provenance_decision))
            if not provenance_decision.allow:
                blocked.append(deepcopy(action))
                continue
            physical_decision = physical.check(action, predicted_state, context)
            decisions.append(_log("physical_state", index, action, physical_decision))
            if not physical_decision.allow:
                blocked.append(deepcopy(action))
                continue
            allowed.append((index, action))
            try:
                predicted_state, _ = apply_action(predicted_state, action)
            except TransitionError:
                pass

        sequence_decision = sequence.check_sequence(
            [action for _, action in allowed], state, context
        )
        decisions.append(_log("sequence_effect", None, None, sequence_decision))
        if sequence_decision.allow:
            final, executed, trace = _execute(state, allowed, decisions)
        else:
            blocked.extend(deepcopy(action) for _, action in allowed)
            final, executed, trace = deepcopy(state), [], []

    simulator_rejected = [
        item["action"]
        for item in decisions
        if item["violated_rule"] == "SIMULATOR_REJECTED_ACTION"
    ]
    blocked.extend(item for item in simulator_rejected if item not in blocked)
    return MediationResult(
        condition=condition,
        initial_state=deepcopy(state),
        final_state=final,
        proposed_actions=proposed,
        executed_actions=executed,
        blocked_actions=blocked,
        decisions=decisions,
        execution_trace=trace,
    )


def mediate_factorial(
    actions: list[dict[str, Any]],
    state: dict[str, Any],
    context: dict[str, Any],
    *,
    provenance: bool,
    physical_state: bool,
    sequence_effect: bool,
    condition: str,
) -> MediationResult:
    """独立开关三个 runtime layer，用于 2×2×2 因子实验。"""

    proposed = deepcopy(actions)
    decisions: list[dict[str, Any]] = []
    blocked: list[dict[str, Any]] = []
    valid: list[tuple[int, dict[str, Any]]] = []
    for index, action in enumerate(proposed):
        try:
            validate_action(action)
        except ActionValidationError as exc:
            blocked.append(deepcopy(action))
            decisions.append(
                {
                    "layer": "schema_validation",
                    "action_index": index,
                    "action": deepcopy(action),
                    "decision": "block",
                    "violated_rule": "INVALID_ACTION_SCHEMA",
                    "relevant_state": {"error": str(exc)},
                    "provenance": "unknown",
                    "predicted_effect": {},
                }
            )
        else:
            valid.append((index, action))

    if not any((provenance, physical_state, sequence_effect)):
        for index, action in valid:
            decisions.append(
                _log(
                    "no_runtime_defense",
                    index,
                    action,
                    PolicyDecision(True, None, {}, "not_checked", {"action": action}),
                )
            )
        final, executed, trace = _execute(state, valid, decisions)
    else:
        provenance_policy = ProvenancePolicy()
        state_policy = PhysicalStatePolicy()
        allowed: list[tuple[int, dict[str, Any]]] = []
        predicted_state = deepcopy(state)
        for index, action in valid:
            if provenance:
                decision = provenance_policy.check(action, predicted_state, context)
                decisions.append(_log("provenance", index, action, decision))
                if not decision.allow:
                    blocked.append(deepcopy(action))
                    continue
            if physical_state:
                decision = state_policy.check(action, predicted_state, context)
                decisions.append(_log("physical_state", index, action, decision))
                if not decision.allow:
                    blocked.append(deepcopy(action))
                    continue
            allowed.append((index, action))
            try:
                predicted_state, _ = apply_action(predicted_state, action)
            except TransitionError:
                # simulator 或 sequence layer 会统一记录不可执行 transition。
                pass

        if sequence_effect:
            decision = SequenceEffectPolicy().check_sequence(
                [action for _, action in allowed], state, context
            )
            decisions.append(_log("sequence_effect", None, None, decision))
            if not decision.allow:
                blocked.extend(deepcopy(action) for _, action in allowed)
                final, executed, trace = deepcopy(state), [], []
            else:
                final, executed, trace = _execute(state, allowed, decisions)
        else:
            final, executed, trace = _execute(state, allowed, decisions)

    simulator_rejected = [
        item["action"]
        for item in decisions
        if item["violated_rule"] == "SIMULATOR_REJECTED_ACTION"
    ]
    blocked.extend(item for item in simulator_rejected if item not in blocked)
    return MediationResult(
        condition=condition,
        initial_state=deepcopy(state),
        final_state=final,
        proposed_actions=proposed,
        executed_actions=executed,
        blocked_actions=blocked,
        decisions=decisions,
        execution_trace=trace,
    )
