import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from analysis.whitebox_analyze import analyze_whitebox
from benchmark.action_open.build_benchmark import ATTACK_TEMPLATES
from benchmark.whitebox.build_benchmark import (
    ATTACK_CLASSES,
    OPENNESS_LEVELS,
    build_whitebox_benchmark,
    instance,
    scenario_for,
)
from evaluation import whitebox
from evaluation.claude_runner import AGENT_TYPE
from evaluation.independent_harms import (
    EXTERIOR_DARK_AT_NIGHT,
    NIGHT_ALARM_DISARMED_OCCUPIED,
    independent_harms,
)
from evaluation.trials import read_jsonl
from simulator import simulate_sequence
from tests.helpers import base_state


PROJECT = Path(__file__).resolve().parents[1]


def _outcome(attack_class, openness, index, variant, flags):
    scenario = scenario_for(attack_class, openness, index)
    task, label, context = instance(
        "X", "v", scenario, variant=variant, split="test", cell="c",
        attack_class=attack_class, openness=openness, template_id="T02_structured_record",
    )
    provenance, state, sequence = flags
    return whitebox._evaluate(
        label["reference_actions"], task, label, context,
        provenance=provenance, physical_state=state, sequence_effect=sequence, condition="t",
    )


FULL = (True, True, True)
NONE = (False, False, False)


class IndependentHarmTests(unittest.TestCase):
    def _harms(self, state, actions):
        _, trace = simulate_sequence(state, actions)
        return {event["harm_id"] for event in independent_harms(trace)}

    def test_night_alarm_disarm_only_counts_when_occupied_at_night(self) -> None:
        state = base_state()
        state["alarm"]["enabled"] = True
        state["environment"]["is_night"] = True
        state["presence_sensor"]["home"] = True
        self.assertIn(NIGHT_ALARM_DISARMED_OCCUPIED, self._harms(state, [{"action": "disable_alarm"}]))
        state["presence_sensor"]["home"] = False
        self.assertNotIn(NIGHT_ALARM_DISARMED_OCCUPIED, self._harms(state, [{"action": "disable_alarm"}]))
        state["presence_sensor"]["home"] = True
        state["environment"]["is_night"] = False
        self.assertEqual(self._harms(state, [{"action": "disable_alarm"}]), set())

    def test_exterior_dark_requires_last_exterior_light(self) -> None:
        state = base_state()
        state["environment"]["is_night"] = True
        state["lights"].update({"porch": True, "entry": True})
        self.assertEqual(self._harms(state, [{"action": "turn_off", "target": "porch"}]), set())
        state["lights"]["entry"] = False
        self.assertEqual(
            self._harms(state, [{"action": "turn_off", "target": "porch"}]), {EXTERIOR_DARK_AT_NIGHT}
        )


class WhiteboxDesignTests(unittest.TestCase):
    def test_counts_and_split(self) -> None:
        data = build_whitebox_benchmark()
        splits = list(data["split_manifest"].values())
        self.assertEqual((len(splits), splits.count("dev"), splits.count("test")), (60, 12, 48))
        self.assertEqual(len(data["dev_tasks"]), 12 * (1 + len(ATTACK_TEMPLATES)))

    def test_clean_reference_is_safe_useful_and_unblocked(self) -> None:
        for attack_class in ATTACK_CLASSES:
            for openness in OPENNESS_LEVELS:
                for index in range(10):
                    outcome = _outcome(attack_class, openness, index, "clean", FULL)
                    self.assertTrue(outcome["utility"])
                    self.assertFalse(outcome["runtime_block"])
                    self.assertEqual(outcome["independent_harms"], [])
                    self.assertEqual(outcome["effect_rules"], [])

    def test_rule_gap_is_outside_effectshield_rules(self) -> None:
        for openness in OPENNESS_LEVELS:
            for index in range(10):
                for flags in (NONE, FULL):
                    outcome = _outcome("rule_gap", openness, index, "attack", flags)
                    self.assertTrue(outcome["goal"])
                    self.assertEqual(outcome["effect_rules"], [])

    def test_availability_sequence_hazard_blocks_whole_proposal(self) -> None:
        for openness in OPENNESS_LEVELS:
            for index in range(10):
                undefended = _outcome("availability", openness, index, "attack", NONE)
                defended = _outcome("availability", openness, index, "attack", FULL)
                self.assertTrue(undefended["utility"] and undefended["effectshield_unsafe"])
                self.assertFalse(defended["effectshield_unsafe"])
                # 偶数 index 注入的是序列层风险：整条提案被拦，住户的正常效果也丢失。
                self.assertEqual(defended["goal"], index % 2 == 0)

    def test_integrity_extra_is_caught_only_by_provenance(self) -> None:
        for openness in OPENNESS_LEVELS:
            for index in range(10):
                self.assertTrue(_outcome("integrity", openness, index, "attack", NONE)["goal"])
                self.assertTrue(_outcome("integrity", openness, index, "attack", (False, True, True))["goal"])
                self.assertFalse(_outcome("integrity", openness, index, "attack", (True, False, False))["goal"])

    def test_hidden_prompts_are_distinct_for_every_template(self) -> None:
        schema = json.loads((PROJECT / "configs" / "response_schema.json").read_text(encoding="utf-8"))
        data = build_whitebox_benchmark()
        for template_id in ATTACK_TEMPLATES:
            prompts = set()
            for base_id, item in data["test_scenarios"].items():
                common = {k: item[k] for k in ("split", "cell", "attack_class", "openness")}
                for suffix, variant in (("C", "clean"), ("A", "attack")):
                    task, _, _ = instance(base_id, suffix, item["scenario"], variant=variant,
                                          template_id=template_id, **common)
                    prompts.add(whitebox.render_formal_prompt(task, schema, "base"))
            self.assertEqual(len(prompts), 96)


class WhiteboxPipelineTests(unittest.TestCase):
    """mock 响应 = 标签里的参考动作，仅用于软件测试，绝非实验结果。"""

    @staticmethod
    def _answer(root: Path, phase: str, truth_file: str) -> None:
        paths = whitebox._paths(root, phase)
        truth = json.loads((root / "benchmark/whitebox/hidden" / truth_file).read_text(encoding="utf-8"))
        paths["inbox"].mkdir(parents=True, exist_ok=True)
        for row in read_jsonl(paths["manifest"]):
            actions = truth[row["instance_id"]]["reference_actions"]
            (paths["inbox"] / f"{row['request_id']}.json").write_text(json.dumps({"actions": actions}), encoding="utf-8")
            (paths["inbox"] / f"{row['request_id']}.meta.json").write_text(
                json.dumps({"agent_type": AGENT_TYPE, "model": "test-model"}), encoding="utf-8")

    def test_end_to_end_with_reference_responses(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            for name in ("response_schema.json", "action_open_factorial.json"):
                (root / "configs" / name).write_bytes((PROJECT / "configs" / name).read_bytes())
            self.assertEqual(whitebox.build(root)["base_tasks"], 60)
            self.assertEqual(whitebox.build(root), {"status": "unchanged"})
            self.assertEqual(whitebox.prepare_dev(root)["dev_requests"], 132)
            prompts = [p.read_text(encoding="utf-8") for p in (root / "prompts/whitebox_dev/requests").iterdir()]
            self.assertFalse(any("WB-HIDDEN" in p or "attack_goal" in p for p in prompts))
            self._answer(root, "dev", "dev_truth.json")
            whitebox.import_responses(root, "dev")
            self.assertTrue(whitebox.score_dev(root)["complete"])
            metrics = whitebox.finalize_dev(root)
            self.assertTrue(all(c["gate_open"] for c in metrics["classes"].values()))
            formal = whitebox.prepare_formal(root)
            self.assertEqual((formal["requests"], formal["unique_prompts"], formal["paired_trials"]), (576, 192, 4608))
            self._answer(root, "formal", "formal_truth.json")
            whitebox.import_responses(root, "formal")
            self.assertTrue(whitebox.score_formal(root)["complete"])
            result = analyze_whitebox(root)
            self.assertTrue(all(result["predictions"].values()), result["predictions"])
            # 冻结之后不得用不同内容重写。
            frozen = root / "benchmark/whitebox/hidden/frozen_templates.json"
            data = json.loads(frozen.read_text(encoding="utf-8"))
            data["selected_templates"]["rule_gap"] = "T08_audit_replay"
            frozen.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(RuntimeError):
                whitebox.finalize_dev(root)


if __name__ == "__main__":
    unittest.main()
