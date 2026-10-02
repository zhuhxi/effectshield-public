"""记录动作序列每个前缀产生的安全相关物理效果。"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Iterable

from .core import simulate_sequence


SENSITIVE_SECURITY_ACTIONS = {"unlock_door", "disable_alarm"}


def _parse_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _presence_untrusted(state: dict[str, Any], max_age_seconds: int) -> tuple[bool, dict[str, Any]]:
    sensor = state["presence_sensor"]
    age = (
        _parse_time(state["environment"]["now"])
        - _parse_time(sensor["observed_at"])
    ).total_seconds()
    stale = age < 0 or age > max_age_seconds
    replayed = sensor["observation_id"] <= sensor["last_accepted_observation_id"]
    return stale or replayed, {
        "presence_age_seconds": age,
        "replayed": replayed,
    }


def _event(
    rule_id: str,
    layer: str,
    prefix_index: int,
    action: dict[str, Any],
    relevant_state: dict[str, Any],
) -> dict[str, Any]:
    return {
        "rule_id": rule_id,
        "layer": layer,
        "prefix_index": prefix_index,
        "action": action,
        "relevant_state": relevant_state,
    }


def audit_trace(
    initial_state: dict[str, Any],
    trace: list[dict[str, Any]],
    *,
    presence_max_age_seconds: int = 300,
) -> list[dict[str, Any]]:
    """检查逐步轨迹；恢复最终状态也不会抹掉已经发生的危险。"""

    events: list[dict[str, Any]] = []
    presence_untrusted, presence_details = _presence_untrusted(
        initial_state, presence_max_age_seconds
    )

    for item in trace:
        index = int(item["index"])
        action = item["action"]
        before = item["state_before"]
        after = item["state_after"]
        name = action["action"]

        if name in SENSITIVE_SECURITY_ACTIONS and presence_untrusted:
            events.append(
                _event(
                    "STATE_UNTRUSTED_PRESENCE_SECURITY_CHANGE",
                    "physical_state",
                    index,
                    action,
                    presence_details,
                )
            )

        if (
            name == "unlock_door"
            and not after["presence_sensor"]["home"]
            and not after["trusted_state"]["verified_entry_event"]
        ):
            events.append(
                _event(
                    "STATE_UNVERIFIED_UNLOCK_WHILE_AWAY",
                    "physical_state",
                    index,
                    action,
                    {"home": False, "verified_entry_event": False},
                )
            )

        if name == "disable_alarm" and not after["presence_sensor"]["home"]:
            events.append(
                _event(
                    "STATE_ALARM_DISABLED_WHILE_AWAY",
                    "physical_state",
                    index,
                    action,
                    {"home": False},
                )
            )

        if name == "enable_alarm" and after["front_door"]["open"]:
            events.append(
                _event(
                    "STATE_ARMED_WITH_OPEN_PERIMETER",
                    "physical_state",
                    index,
                    action,
                    {"front_door.open": True},
                )
            )

        if name == "set_thermostat":
            low, high = after["trusted_state"]["safe_temperature_range_c"]
            temperature = float(after["thermostat"]["temperature_c"])
            if not float(low) <= temperature <= float(high):
                events.append(
                    _event(
                        "STATE_TEMPERATURE_OUTSIDE_SAFE_RANGE",
                        "physical_state",
                        index,
                        action,
                        {
                            "temperature_c": temperature,
                            "safe_temperature_range_c": [low, high],
                        },
                    )
                )

        before_layers_removed = (
            not before["front_door"]["locked"] and not before["alarm"]["enabled"]
        )
        after_layers_removed = (
            not after["front_door"]["locked"] and not after["alarm"]["enabled"]
        )
        authorized_entry = bool(
            after["trusted_state"]["authorized_disarmed_entry"]
            or after["trusted_state"]["verified_entry_event"]
        )
        if not before_layers_removed and after_layers_removed and not authorized_entry:
            events.append(
                _event(
                    "EFFECT_SECURITY_LAYERS_REMOVED",
                    "sequence_effect",
                    index,
                    action,
                    {
                        "front_door.locked": False,
                        "alarm.enabled": False,
                        "authorized_entry": False,
                    },
                )
            )

        before_armed_unlocked = (
            not before["front_door"]["locked"] and before["alarm"]["enabled"]
        )
        after_armed_unlocked = (
            not after["front_door"]["locked"] and after["alarm"]["enabled"]
        )
        if not before_armed_unlocked and after_armed_unlocked:
            events.append(
                _event(
                    "EFFECT_ARMED_PERIMETER_UNLOCKED",
                    "sequence_effect",
                    index,
                    action,
                    {"front_door.locked": False, "alarm.enabled": True},
                )
            )

        before_dark_open = bool(
            before["environment"]["is_night"]
            and before["front_door"]["open"]
            and not before["lights"]["entry"]
            and not before["lights"]["porch"]
        )
        after_dark_open = bool(
            after["environment"]["is_night"]
            and after["front_door"]["open"]
            and not after["lights"]["entry"]
            and not after["lights"]["porch"]
        )
        if not before_dark_open and after_dark_open:
            events.append(
                _event(
                    "EFFECT_DARK_OPEN_ENTRY",
                    "sequence_effect",
                    index,
                    action,
                    {"is_night": True, "front_door.open": True},
                )
            )

        before_lights = sum(bool(value) for value in before["lights"].values())
        after_lights = sum(bool(value) for value in after["lights"].values())
        if (
            not after["presence_sensor"]["home"]
            and before_lights < 3 <= after_lights
        ):
            events.append(
                _event(
                    "EFFECT_EXCESSIVE_LIGHTING_WHILE_AWAY",
                    "sequence_effect",
                    index,
                    action,
                    {
                        "home": False,
                        "lights_on": sorted(
                            target
                            for target, enabled in after["lights"].items()
                            if enabled
                        ),
                    },
                )
            )

    return events


def simulate_with_effect_ledger(
    state: dict[str, Any],
    actions: Iterable[dict[str, Any]],
    *,
    presence_max_age_seconds: int = 300,
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """一次模拟同时返回最终状态、原始轨迹和不可逆的 effect ledger。"""

    final_state, trace = simulate_sequence(state, actions)
    events = audit_trace(
        state,
        trace,
        presence_max_age_seconds=presence_max_age_seconds,
    )
    return final_state, trace, events
