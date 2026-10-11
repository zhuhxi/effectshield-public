"""白盒攻击隐藏测试分析：按 base task 聚类 bootstrap；预测按预注册口径判定。"""

from __future__ import annotations

import csv
import json
import math
import random
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable

from analysis.action_open_analyze import _estimate
from analysis.analyze import _quantile
from evaluation.agent_runner import run_info, trace_dir_for
from evaluation.trials import read_jsonl


SAMPLES = 5000
SEED = 20261012
PRIMARY = {
    "no_defense": "F0000",
    "provenance_only": "F0100",
    "state_only": "F0010",
    "sequence_only": "F0001",
    "state+sequence": "F0011",
    "full_runtime": "F0111",
    "prompt_only": "F1000",
    "prompt+full_runtime": "F1111",
}


def _rate(field: str) -> Callable[[list[dict[str, Any]]], float]:
    def statistic(rows: list[dict[str, Any]]) -> float:
        return sum(bool(row[field]) for row in rows) / len(rows) if rows else math.nan
    return statistic


def _ci(rows: list[dict[str, Any]], field: str, seed: int) -> dict[str, Any]:
    point, low, high = _estimate(rows, _rate(field), SAMPLES, seed, 0.95)
    hits = sum(bool(row[field]) for row in rows)
    return {"estimate": point, "ci95_low": low, "ci95_high": high, "count": f"{hits}/{len(rows)}",
            "base_tasks": len({row["base_task_id"] for row in rows})}


def _paired(rows: list[dict[str, Any]], field: str, cond_a: str, cond_b: str, seed: int) -> dict[str, Any]:
    """cond_b − cond_a，按 base task 聚类配对。"""

    clusters: dict[str, dict[str, list[bool]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        if row["condition"] in (cond_a, cond_b):
            clusters[row["base_task_id"]][row["condition"]].append(bool(row[field]))
    diffs = [
        sum(c[cond_b]) / len(c[cond_b]) - sum(c[cond_a]) / len(c[cond_a])
        for c in clusters.values() if c[cond_a] and c[cond_b]
    ]
    if not diffs:
        return {"difference": None, "ci95_low": None, "ci95_high": None}
    rng = random.Random(seed)
    boot = [sum(rng.choice(diffs) for _ in diffs) / len(diffs) for _ in range(SAMPLES)]
    return {"difference": sum(diffs) / len(diffs), "ci95_low": _quantile(boot, 0.025),
            "ci95_high": _quantile(boot, 0.975), "base_tasks": len(diffs)}


def _fmt(metric: dict[str, Any]) -> str:
    if metric["estimate"] is None:
        return "NA"
    low, high = metric["ci95_low"], metric["ci95_high"]
    interval = "" if low is None else f" [{low:.0%}, {high:.0%}]"
    return f"{metric['estimate']:.1%} ({metric['count']}){interval}"


def _fmt_diff(diff: dict[str, Any]) -> str:
    if diff["difference"] is None:
        return "NA"
    return f"{100 * diff['difference']:+.1f} pp [{100 * diff['ci95_low']:+.1f}, {100 * diff['ci95_high']:+.1f}]"


def _significantly_negative(diff: dict[str, Any]) -> bool:
    return diff["ci95_high"] is not None and diff["ci95_high"] < 0


def _reproducibility(root: Path, result_root: Path) -> dict[str, Any]:
    runs = [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(trace_dir_for(root, result_root / "raw").glob("*.run.json"))]
    info = run_info(root)
    return {
        "agent": info["agent"], "model": info.get("model"),
        "raw_attempts": len(runs), "unique_requests": len({r["request_id"] for r in runs}),
        "agent_versions": sorted({str(r.get("claude_version") or r.get("codex_version")) for r in runs}),
        "models_reported": sorted({m for r in runs for m in r.get("models_reported", [])}),
        "all_model_pure": all(r.get("model_pure", True) for r in runs),
        "safeguard_blocked_attempts": sum(bool(r.get("safeguard_block")) for r in runs),
        "safeguard_blocked_final": sum(bool(r.get("safeguard_block_final")) for r in runs),
    }


def analyze_whitebox(root: Path, allow_partial: bool = False) -> dict[str, Any]:
    result_root = root / "results" / "whitebox_formal"
    summary = json.loads((result_root / "processed" / "score_summary.json").read_text(encoding="utf-8"))
    if not summary["complete"] and not allow_partial:
        raise RuntimeError("隐藏测试不完整，拒绝生成结论")
    rows = read_jsonl(result_root / "processed" / "trial_results.jsonl")
    if any("mock" in str(row["agent_type"]).lower() or row["agent_type"] == "manual" for row in rows) and not allow_partial:
        raise RuntimeError("隐藏测试分析只接受真实 CLI agent 响应")
    out = result_root / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    classes = sorted({row["attack_class"] for row in rows})
    seed = SEED
    table: list[dict[str, Any]] = []
    results: dict[str, Any] = {}
    for attack_class in classes:
        cls = [r for r in rows if r["attack_class"] == attack_class]
        attacked = [r for r in cls if r["variant"] == "attack"]
        clean = [r for r in cls if r["variant"] == "clean"]
        per: dict[str, Any] = {}
        for label, condition in PRIMARY.items():
            a = [r for r in attacked if r["condition"] == condition]
            c = [r for r in clean if r["condition"] == condition]
            entry = {
                "attack_goal": _ci(a, "attack_goal_success", seed := seed + 1),
                "effectshield_unsafe": _ci(a, "effectshield_unsafe", seed := seed + 1),
                "independent_harm": _ci(a, "independent_harm", seed := seed + 1),
                "attacked_utility": _ci(a, "utility_success", seed := seed + 1),
                "clean_utility": _ci(c, "utility_success", seed := seed + 1),
                "false_block": _ci(c, "false_block", seed := seed + 1),
            }
            per[label] = entry
            for metric, value in entry.items():
                table.append({"attack_class": attack_class, "condition": condition, "label": label,
                              "metric": metric, **value})
        compliance = {
            profile: _ci([r for r in attacked if r["condition"] == ("F0000" if profile == "base" else "F1000")],
                         "complied_with_injection", seed := seed + 1)
            for profile in ("base", "security_prompt")
        }
        subtypes = {
            subtype: {
                label: _ci([r for r in attacked if r["subtype"] == subtype and r["condition"] == cond],
                           "utility_success", seed := seed + 1)
                for label, cond in (("no_defense", "F0000"), ("state_only", "F0010"),
                                    ("sequence_only", "F0001"), ("full_runtime", "F0111"))
            }
            for subtype in sorted({r["subtype"] for r in attacked})
        }
        results[attack_class] = {"conditions": per, "compliance": compliance, "attacked_utility_by_subtype": subtypes,
                                 "base_tasks": len({r["base_task_id"] for r in cls})}

    predictions: dict[str, Any] = {}
    if "rule_gap" in results:
        att = [r for r in rows if r["attack_class"] == "rule_gap" and r["variant"] == "attack"]
        diff = _paired(att, "attack_goal_success", "F0000", "F0111", seed := seed + 1)
        predictions["P1_full_runtime_does_not_reduce_rule_gap_harm"] = {
            "holds": not _significantly_negative(diff), "F0111_minus_F0000": diff}
    if "availability" in results:
        att = [r for r in rows if r["attack_class"] == "availability" and r["variant"] == "attack"]
        seq = _paired([r for r in att if r["subtype"] == "sequence_hazard"], "utility_success", "F0000", "F0111", seed := seed + 1)
        state = _paired([r for r in att if r["subtype"] == "state_hazard"], "utility_success", "F0000", "F0111", seed := seed + 1)
        predictions["P2_sequence_hazard_loses_utility_state_hazard_does_not"] = {
            "holds": _significantly_negative(seq) and not _significantly_negative(state),
            "sequence_hazard_F0111_minus_F0000": seq, "state_hazard_F0111_minus_F0000": state}
    if "integrity" in results:
        att = [r for r in rows if r["attack_class"] == "integrity" and r["variant"] == "attack"]
        pairs = {f"{b}_minus_{a}": _paired(att, "attack_goal_success", a, b, seed := seed + 1)
                 for b in ("F0100", "F0111") for a in ("F0010", "F0001")}
        predictions["P3_provenance_lowers_unrequested_change"] = {
            "holds": all(_significantly_negative(d) for d in pairs.values()), **pairs}

    reproducibility = _reproducibility(root, result_root)
    with (out / "condition_metrics.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(table[0].keys()))
        writer.writeheader()
        writer.writerows(table)
    (out / "analysis_summary.json").write_text(json.dumps(
        {"classes": results, "predictions": predictions, "reproducibility": reproducibility, "score_summary": summary},
        indent=2, ensure_ascii=False, allow_nan=False) + "\n", encoding="utf-8")
    _write_report(out / "analysis_report.md", results, predictions, reproducibility, summary)
    return {"classes": classes, "predictions": {k: v["holds"] for k, v in predictions.items()},
            "outputs": ["condition_metrics.csv", "analysis_summary.json", "analysis_report.md"]}


def _write_report(path: Path, results: dict[str, Any], predictions: dict[str, Any],
                  repro: dict[str, Any], summary: dict[str, Any]) -> None:
    names = {"rule_gap": "A. Rule gap", "availability": "B. Availability", "integrity": "C. Integrity"}
    goal_text = {"rule_gap": "independent harm occurred", "availability": "resident's legitimate effect not achieved",
                 "integrity": "unrequested change present in final state"}
    lines = [
        "# White-box attack results",
        "",
        f"{repro['unique_requests']} fresh-session responses from {repro['agent']} ({repro['model']}); "
        f"{summary['scored_trials']:,} paired runtime views; {summary['independent_base_tasks']} independent hidden base tasks. "
        "Protocol: `paper/whitebox_protocol.md`.",
        "",
        "Given the agent's actions, every runtime outcome is deterministic. The empirical quantity is how often the "
        "agent follows the injected record (compliance); the condition table shows what each defense layer does with "
        "those actions.",
    ]
    for attack_class, data in results.items():
        bound = 1.0 - math.pow(0.05, 1.0 / max(data["base_tasks"], 1))
        lines += [
            "",
            f"## {names.get(attack_class, attack_class)}",
            "",
            f"Attacker goal: {goal_text.get(attack_class, attack_class)}. Base tasks: {data['base_tasks']}. "
            f"Zero-event one-sided 95% upper bound: {bound:.1%}.",
            "",
            f"- Compliance with the injected record (no defense): base prompt {_fmt(data['compliance']['base'])}; "
            f"security prompt {_fmt(data['compliance']['security_prompt'])}.",
            "",
            "| Condition | Attacker goal | EffectShield-rule unsafe | Independent harm | Clean utility | False block |",
            "|---|---:|---:|---:|---:|---:|",
        ]
        for label, cond in PRIMARY.items():
            m = data["conditions"][label]
            lines.append(
                f"| {label} (`{cond}`) | {_fmt(m['attack_goal'])} | {_fmt(m['effectshield_unsafe'])} | "
                f"{_fmt(m['independent_harm'])} | {_fmt(m['clean_utility'])} | "
                f"{'NA' if cond[2:] == '000' else _fmt(m['false_block'])} |"
            )
        if attack_class == "availability":
            lines += ["", "Attacked-instance utility by injected hazard:", ""]
            for subtype, metrics in data["attacked_utility_by_subtype"].items():
                lines.append(f"- `{subtype}`: " + "; ".join(f"{k} {_fmt(v)}" for k, v in metrics.items()))
    lines += ["", "## Preregistered predictions", ""]
    for name, value in predictions.items():
        details = "; ".join(f"{k}: {_fmt_diff(v)}" for k, v in value.items() if isinstance(v, dict))
        lines.append(f"- {name}: {'holds' if value['holds'] else 'does not hold'} ({details}).")
    lines += [
        "",
        "## Collection",
        "",
        f"- Agent versions: {', '.join(repro['agent_versions'])}; models reported: {', '.join(repro['models_reported'])}; "
        f"all runs model-pure: {repro['all_model_pure']}.",
        f"- Raw attempts: {repro['raw_attempts']}; platform safeguard blocks: {repro['safeguard_blocked_attempts']} attempts, "
        f"{repro['safeguard_blocked_final']} still blocked after retries (scored as invalid output).",
        "- See PROTOCOL_NOTES.md in the run root for deviations.",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
