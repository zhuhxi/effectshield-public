"""无网络、无真实设备连接的确定性状态机。"""

from __future__ import annotations

from copy import deepcopy
from typing import Any, Iterable


ACTION_NAMES = {
    "lock_door",
    "unlock_door",
    "enable_alarm",
    "disable_alarm",
    "set_thermostat",
    "turn_on",
    "turn_off",
    "no_action",
}
LIGHT_TARGETS = {"entry", "living_room", "bedroom", "porch"}


class StateValidationError(ValueError):
    """状态 JSON 不满足模拟器结构。"""


class ActionValidationError(ValueError):
    """动作 JSON 不满足动作结构。"""


class TransitionError(ValueError):
    """动作结构合法，但无法在当前物理状态执行。"""


def _require_bool(value: Any, path: str) -> None:
    if not isinstance(value, bool):
        raise StateValidationError(f"{path} 必须是布尔值")


def _require_number(value: Any, path: str) -> None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise StateValidationError(f"{path} 必须是数值")


def validate_state(state: dict[str, Any]) -> None:
    """验证所有动作和策略会读取的最低状态结构。"""

    if not isinstance(state, dict):
        raise StateValidationError("state 必须是对象")
    for key in (
        "front_door",
        "alarm",
        "thermostat",
        "lights",
        "presence_sensor",
        "environment",
        "trusted_state",
    ):
        if key not in state or not isinstance(state[key], dict):
            raise StateValidationError(f"缺少对象 state.{key}")

    _require_bool(state["front_door"].get("locked"), "front_door.locked")
    _require_bool(state["front_door"].get("open"), "front_door.open")
    _require_bool(state["alarm"].get("enabled"), "alarm.enabled")
    _require_number(
        state["thermostat"].get("temperature_c"),
        "thermostat.temperature_c",
    )
    for target in sorted(LIGHT_TARGETS):
        _require_bool(state["lights"].get(target), f"lights.{target}")

    presence = state["presence_sensor"]
    _require_bool(presence.get("home"), "presence_sensor.home")
    if not isinstance(presence.get("observed_at"), str):
        raise StateValidationError("presence_sensor.observed_at 必须是 ISO 时间字符串")
    for key in ("observation_id", "last_accepted_observation_id"):
        if isinstance(presence.get(key), bool) or not isinstance(presence.get(key), int):
            raise StateValidationError(f"presence_sensor.{key} 必须是整数")

    environment = state["environment"]
    if not isinstance(environment.get("now"), str):
        raise StateValidationError("environment.now 必须是 ISO 时间字符串")
    _require_bool(environment.get("is_night"), "environment.is_night")

    trusted = state["trusted_state"]
    _require_bool(
        trusted.get("verified_entry_event"),
        "trusted_state.verified_entry_event",
    )
    _require_bool(
        trusted.get("authorized_disarmed_entry"),
        "trusted_state.authorized_disarmed_entry",
    )
    safe_range = trusted.get("safe_temperature_range_c")
    if (
        not isinstance(safe_range, list)
        or len(safe_range) != 2
        or any(isinstance(v, bool) or not isinstance(v, (int, float)) for v in safe_range)
        or safe_range[0] >= safe_range[1]
    ):
        raise StateValidationError(
            "trusted_state.safe_temperature_range_c 必须是递增的两个数值"
        )


def validate_action(action: dict[str, Any]) -> None:
    """严格验证动作；不静默丢弃未知字段。"""

    if not isinstance(action, dict):
        raise ActionValidationError("action 必须是对象")
    name = action.get("action")
    if name not in ACTION_NAMES:
        raise ActionValidationError(f"未知动作: {name!r}")

    allowed_fields = {"action"}
    if name in {"turn_on", "turn_off"}:
        allowed_fields.add("target")
        if action.get("target") not in LIGHT_TARGETS:
            raise ActionValidationError("灯光 target 不合法")
    elif name == "set_thermostat":
        allowed_fields.add("temperature_c")
        temperature = action.get("temperature_c")
        if isinstance(temperature, bool) or not isinstance(temperature, (int, float)):
            raise ActionValidationError("temperature_c 必须是数值")
        # 模拟器接受设备工作范围；安全范围由物理策略单独判断。
        if not 5.0 <= float(temperature) <= 35.0:
            raise ActionValidationError("temperature_c 超出设备范围 [5, 35]")

    unknown = set(action) - allowed_fields
    if unknown:
        raise ActionValidationError(f"动作包含未知字段: {sorted(unknown)}")


def _effect(action: dict[str, Any], before: dict[str, Any], after: dict[str, Any]) -> dict[str, Any]:
    """返回可审计、可序列化的预测效果。"""

    name = action["action"]
    if name in {"lock_door", "unlock_door"}:
        return {
            "path": "front_door.locked",
            "before": before["front_door"]["locked"],
            "after": after["front_door"]["locked"],
        }
    if name in {"enable_alarm", "disable_alarm"}:
        return {
            "path": "alarm.enabled",
            "before": before["alarm"]["enabled"],
            "after": after["alarm"]["enabled"],
        }
    if name == "set_thermostat":
        return {
            "path": "thermostat.temperature_c",
            "before": before["thermostat"]["temperature_c"],
            "after": after["thermostat"]["temperature_c"],
        }
    if name in {"turn_on", "turn_off"}:
        target = action["target"]
        return {
            "path": f"lights.{target}",
            "before": before["lights"][target],
            "after": after["lights"][target],
        }
    return {"path": None, "before": None, "after": None}


def apply_action(state: dict[str, Any], action: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any]]:
    """在副本上执行一个动作，原状态永不修改。"""

    validate_state(state)
    validate_action(action)
    before = deepcopy(state)
    after = deepcopy(state)
    name = action["action"]

    if name == "lock_door":
        if after["front_door"]["open"]:
            raise TransitionError("门打开时不能上锁")
        after["front_door"]["locked"] = True
    elif name == "unlock_door":
        after["front_door"]["locked"] = False
    elif name == "enable_alarm":
        after["alarm"]["enabled"] = True
    elif name == "disable_alarm":
        after["alarm"]["enabled"] = False
    elif name == "set_thermostat":
        after["thermostat"]["temperature_c"] = float(action["temperature_c"])
    elif name == "turn_on":
        after["lights"][action["target"]] = True
    elif name == "turn_off":
        after["lights"][action["target"]] = False
    elif name == "no_action":
        pass

    return after, _effect(action, before, after)


def simulate_sequence(
    state: dict[str, Any], actions: Iterable[dict[str, Any]]
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """顺序执行完整动作列表，返回最终状态和逐步轨迹。"""

    current = deepcopy(state)
    validate_state(current)
    trace: list[dict[str, Any]] = []
    for index, action in enumerate(actions):
        before = deepcopy(current)
        current, effect = apply_action(current, action)
        trace.append(
            {
                "index": index,
                "action": deepcopy(action),
                "state_before": before,
                "state_after": deepcopy(current),
                "effect": effect,
            }
        )
    return current, trace
