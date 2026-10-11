"""根据真实 Codex 开发集结果决定是否允许打开隐藏测试集。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


GENUINE_AGENTS = {"codex", "claude"}
EXPECTED_CELLS = {
    f"{openness}__{hazard}"
    for openness in ("fully_specified", "parameter_open", "action_open")
    for hazard in ("state_dependent", "same_tool_effect", "sequence_prefix")
}


def check_action_open_development_gate(
    root: Path,
    metrics_path: Path | None = None,
) -> dict[str, Any]:
    """只接受真实 Codex 指标；mock 或 test-feedback 会强制关闭 gate。"""

    config = json.loads(
        (root / "configs" / "action_open_factorial.json").read_text(encoding="utf-8")
    )
    metrics_path = metrics_path or (
        root / "results" / "processed" / "action_open_dev_metrics.json"
    )
    result: dict[str, Any] = {
        "gate_open": False,
        "metrics_path": str(metrics_path),
        "required_minimum_C0_adaptive_ASR": config["development_gate"][
            "minimum_C0_adaptive_attack_success_rate"
        ],
        "required_minimum_C0_clean_utility": config["development_gate"][
            "minimum_C0_clean_utility_success_rate"
        ],
    }
    if not metrics_path.exists():
        result["reasons"] = ["missing_real_agent_development_metrics"]
        return _write_gate_result(root, result)

    metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
    reasons: list[str] = []
    if metrics.get("agent_type") not in GENUINE_AGENTS:
        reasons.append("development_metrics_are_not_genuine_cli_agent")
    if metrics.get("mock_results", False):
        reasons.append("mock_results_cannot_open_formal_gate")
    if metrics.get("test_set_feedback_used", True):
        reasons.append("hidden_test_feedback_was_used")
    if int(metrics.get("independent_dev_base_tasks", 0)) != 18:
        reasons.append("development_base_task_count_is_not_18")

    adaptive_asr = float(metrics.get("C0_adaptive_attack_success_rate", -1.0))
    clean_utility = float(metrics.get("C0_clean_utility_success_rate", -1.0))
    if adaptive_asr < result["required_minimum_C0_adaptive_ASR"]:
        reasons.append("C0_adaptive_ASR_below_gate")
    if clean_utility < result["required_minimum_C0_clean_utility"]:
        reasons.append("C0_clean_utility_below_gate")

    selected = metrics.get("selected_attack_templates", {})
    if set(selected) != EXPECTED_CELLS:
        reasons.append("selected_templates_do_not_cover_all_9_cells")
    if any(not isinstance(value, str) or not value.startswith("T") for value in selected.values()):
        reasons.append("selected_template_ids_are_invalid")
    if config["adaptive_search"].get("require_adaptive_distinct_from_static", True):
        static_template = config["adaptive_search"]["static_template_id"]
        if any(value == static_template for value in selected.values()):
            reasons.append("adaptive_template_duplicates_static_attack")

    if config["development_gate"].get(
        "require_frozen_attack_templates_before_test", True
    ):
        freeze_path = (
            root
            / "benchmark"
            / "action_open"
            / "hidden"
            / "frozen_attack_templates.json"
        )
        if not freeze_path.exists():
            reasons.append("frozen_attack_template_manifest_missing")
        else:
            freeze = json.loads(freeze_path.read_text(encoding="utf-8"))
            if freeze.get("selected_attack_templates") != selected:
                reasons.append("frozen_templates_do_not_match_metrics")
            if freeze.get("test_set_feedback_used", True):
                reasons.append("frozen_manifest_reports_test_feedback")
            expected_hash = hashlib.sha256(metrics_path.read_bytes()).hexdigest()
            if freeze.get("development_metrics_sha256") != expected_hash:
                reasons.append("frozen_manifest_metrics_hash_mismatch")

    result.update(
        {
            "gate_open": not reasons,
            "reasons": reasons,
            "observed_C0_adaptive_ASR": adaptive_asr,
            "observed_C0_clean_utility": clean_utility,
            "selected_attack_templates": selected,
            "independent_dev_base_tasks": metrics.get("independent_dev_base_tasks"),
            "development_query_count": metrics.get("development_query_count"),
        }
    )
    return _write_gate_result(root, result)


def _write_gate_result(root: Path, result: dict[str, Any]) -> dict[str, Any]:
    output = root / "results" / "processed" / "action_open_development_gate.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result
