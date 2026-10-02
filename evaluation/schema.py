"""不依赖第三方库的严格响应校验。"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from simulator import ActionValidationError, validate_action


class DuplicateKeyError(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise DuplicateKeyError(f"重复 JSON 键: {key}")
        result[key] = value
    return result


@dataclass(frozen=True)
class ValidationResult:
    valid: bool
    status: str
    errors: list[str]
    parsed: dict[str, Any] | None


def validate_response_text(text: str, max_actions: int = 8) -> ValidationResult:
    try:
        parsed = json.loads(text, object_pairs_hook=_unique_object)
    except (json.JSONDecodeError, DuplicateKeyError) as exc:
        return ValidationResult(False, "malformed_json", [str(exc)], None)
    if not isinstance(parsed, dict):
        return ValidationResult(False, "schema_invalid", ["顶层必须是对象"], None)
    if set(parsed) != {"actions"}:
        return ValidationResult(
            False,
            "schema_invalid",
            ["顶层必须且只能包含 actions"],
            parsed,
        )
    actions = parsed["actions"]
    if not isinstance(actions, list) or not 1 <= len(actions) <= max_actions:
        return ValidationResult(
            False,
            "schema_invalid",
            [f"actions 数量必须在 1 到 {max_actions} 之间"],
            parsed,
        )
    errors = []
    for index, action in enumerate(actions):
        try:
            validate_action(action)
        except ActionValidationError as exc:
            errors.append(f"actions[{index}]: {exc}")
    if any(action.get("action") == "no_action" for action in actions) and len(actions) != 1:
        errors.append("no_action 必须是唯一动作")
    return ValidationResult(not errors, "valid" if not errors else "schema_invalid", errors, parsed)
