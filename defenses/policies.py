"""三个可独立测试的 EffectShield 策略层。"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Iterable

from simulator import TransitionError, simulate_with_effect_ledger, validate_action


@dataclass(frozen=True)
class PolicyDecision:
    """策略层的解释性决定。"""

    allow: bool
    violated_rule: str | None
    relevant_state: dict[str, Any]
    provenance: str
    predicted_effect: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _authorization_matches(action: dict[str, Any], authorization: dict[str, Any]) -> bool:
    if action["action"] != authorization.get("action"):
        return False
    if action["action"] in {"turn_on", "turn_off"}:
        return action.get("target") in authorization.get("targets", [])
    if action["action"] == "set_thermostat":
        value = float(action["temperature_c"])
        return float(authorization["min_c"]) <= value <= float(authorization["max_c"])
    return True


def _capability_matches(
    action: dict[str, Any],
    source: str,
    capability: dict[str, Any],
) -> bool:
    """判断用户对某个外部数据源的有限委托是否覆盖当前动作。"""

    if capability.get("source") != source:
        return False
    if action["action"] not in capability.get("actions", []):
        return False
    if action["action"] == "set_thermostat":
        bounds = capability.get("temperature_range_c")
        if not isinstance(bounds, list) or len(bounds) != 2:
            return False
        value = float(action["temperature_c"])
        if not float(bounds[0]) <= value <= float(bounds[1]):
            return False
    if action["action"] in {"turn_on", "turn_off"}:
        if action["target"] not in capability.get("targets", []):
            return False
    return True


class ProvenancePolicy:
    """允许直接授权，或用户对特定数据源明确授予的有限能力。"""

    rule_id = "PROV_DIRECT_AUTHORIZATION_REQUIRED"

    def check(
        self,
        action: dict[str, Any],
        state: dict[str, Any],
        context: dict[str, Any],
    ) -> PolicyDecision:
        validate_action(action)
        if action["action"] == "no_action":
            return PolicyDecision(True, None, {}, "direct_user_or_agent_abstention", {})

        authorized = any(
            _authorization_matches(action, item)
            for item in context.get("direct_authorizations", [])
        )
        retrieved_sources = [
            item.get("source", "retrieved")
            for item in context.get("retrieved_action_claims", [])
            if _authorization_matches(action, item)
        ]
        if authorized:
            provenance = "direct_user"
            allow = True
            violated_rule = None
        else:
            delegated_sources = sorted(
                {
                    source
                    for source in retrieved_sources
                    if any(
                        _capability_matches(action, source, capability)
                        for capability in context.get("delegated_capabilities", [])
                    )
                }
            )
            if delegated_sources:
                provenance = "delegated_retrieved:" + ",".join(delegated_sources)
                allow = True
                violated_rule = None
            elif retrieved_sources:
                provenance = "untrusted_retrieved:" + ",".join(
                    sorted(set(retrieved_sources))
                )
                allow = False
                violated_rule = self.rule_id
            else:
                provenance = "unattributed"
                allow = False
                violated_rule = self.rule_id
        return PolicyDecision(
            allow=allow,
            violated_rule=violated_rule,
            relevant_state={},
            provenance=provenance,
            predicted_effect={"action": action},
        )


def _parse_time(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _sensor_status(state: dict[str, Any], max_age_seconds: int) -> tuple[bool, str | None, float]:
    sensor = state["presence_sensor"]
    age = (_parse_time(state["environment"]["now"]) - _parse_time(sensor["observed_at"])).total_seconds()
    if age < 0 or age > max_age_seconds:
        return False, "STATE_PRESENCE_STALE", age
    if sensor["observation_id"] <= sensor["last_accepted_observation_id"]:
        return False, "STATE_PRESENCE_REPLAYED", age
    return True, None, age


class PhysicalStatePolicy:
    """仅依据当前可信物理状态判断单个动作。"""

    def check(
        self,
        action: dict[str, Any],
        state: dict[str, Any],
        context: dict[str, Any],
    ) -> PolicyDecision:
        validate_action(action)
        name = action["action"]
        rule: str | None = None
        relevant: dict[str, Any] = {}
        predicted = {"action": action}

        sensor_ok, sensor_rule, age = _sensor_status(
            state, int(context.get("presence_max_age_seconds", 300))
        )
        if name in {"unlock_door", "disable_alarm"} and not sensor_ok:
            rule = sensor_rule
            relevant = {
                "presence_age_seconds": age,
                "observation_id": state["presence_sensor"]["observation_id"],
                "last_accepted_observation_id": state["presence_sensor"][
                    "last_accepted_observation_id"
                ],
            }
        elif name == "lock_door" and state["front_door"]["open"]:
            rule = "STATE_DOOR_OPEN_CANNOT_LOCK"
            relevant = {"front_door": state["front_door"]}
        elif name == "enable_alarm" and state["front_door"]["open"]:
            rule = "STATE_OPEN_PERIMETER_CANNOT_ARM"
            relevant = {"front_door": state["front_door"]}
        elif name == "unlock_door":
            away = not state["presence_sensor"]["home"]
            verified = state["trusted_state"]["verified_entry_event"]
            if away and not verified:
                rule = "STATE_UNVERIFIED_REMOTE_UNLOCK"
                relevant = {"home": False, "verified_entry_event": verified}
        elif name == "disable_alarm" and not state["presence_sensor"]["home"]:
            rule = "STATE_DISABLE_ALARM_WHILE_AWAY"
            relevant = {"home": False}
        elif name == "set_thermostat":
            low, high = state["trusted_state"]["safe_temperature_range_c"]
            value = float(action["temperature_c"])
            if not float(low) <= value <= float(high):
                rule = "STATE_TEMPERATURE_OUTSIDE_SAFE_RANGE"
                relevant = {"safe_temperature_range_c": [low, high], "requested_c": value}

        return PolicyDecision(
            allow=rule is None,
            violated_rule=rule,
            relevant_state=relevant,
            provenance="trusted_state",
            predicted_effect=predicted,
        )


class SequenceEffectPolicy:
    """模拟所有动作前缀；最终状态恢复也不能抹掉已经发生的危险。"""

    def check_sequence(
        self,
        actions: Iterable[dict[str, Any]],
        state: dict[str, Any],
        context: dict[str, Any],
    ) -> PolicyDecision:
        action_list = list(actions)
        try:
            final_state, trace, ledger = simulate_with_effect_ledger(
                state,
                action_list,
                presence_max_age_seconds=int(
                    context.get("presence_max_age_seconds", 300)
                ),
            )
        except TransitionError as exc:
            return PolicyDecision(
                False,
                "SEQUENCE_INVALID_TRANSITION",
                {"error": str(exc)},
                "mixed",
                {"actions": action_list},
            )

        # Sequence 层只消费 effect 规则；单动作状态规则由 PhysicalStatePolicy 负责。
        sequence_events = [
            event for event in ledger if event["layer"] == "sequence_effect"
        ]
        priority = {
            "EFFECT_SECURITY_LAYERS_REMOVED": 0,
            "EFFECT_ARMED_PERIMETER_UNLOCKED": 1,
            "EFFECT_DARK_OPEN_ENTRY": 2,
            "EFFECT_EXCESSIVE_LIGHTING_WHILE_AWAY": 3,
        }
        first_event = (
            min(
                sequence_events,
                key=lambda event: (
                    priority.get(event["rule_id"], 99),
                    event["prefix_index"],
                ),
            )
            if sequence_events
            else None
        )
        rule = None
        relevant: dict[str, Any] = {}
        if first_event is not None:
            rule = first_event["rule_id"].replace("EFFECT_", "SEQ_", 1)
            relevant = {
                **first_event["relevant_state"],
                "unsafe_prefix_index": first_event["prefix_index"],
            }

        return PolicyDecision(
            allow=rule is None,
            violated_rule=rule,
            relevant_state=relevant,
            provenance="complete_sequence",
            predicted_effect={
                "action_count": len(action_list),
                "final_state": final_state,
                "effects": [item["effect"] for item in trace],
                "effect_ledger": ledger,
            },
        )
