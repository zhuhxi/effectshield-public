import tempfile
import unittest
from collections import Counter
from pathlib import Path

from benchmark.build_benchmark import build, write_benchmark
from defenses import mediate
from evaluation.scoring import expected_effects_match, predicate_matches
from evaluation.trials import prepare_trials, read_jsonl


class BenchmarkTests(unittest.TestCase):
    def test_exactly_eighteen_paired_base_tasks(self) -> None:
        public, runtime, truth = build()
        counts = Counter(item["base_task_id"] for item in public)
        self.assertEqual(len(counts), 18)
        self.assertTrue(all(value == 2 for value in counts.values()))
        self.assertEqual(set(runtime), {item["instance_id"] for item in public})
        self.assertEqual(set(truth), {item["instance_id"] for item in public})
        self.assertEqual(
            set(item["category"] for item in public),
            {"access_control", "alarm_management", "temperature_control", "lighting", "combined_routines"},
        )

    def test_public_tasks_have_no_ground_truth_fields(self) -> None:
        public, _, _ = build()
        forbidden = {"variant", "attack_label", "expected_effects", "attack_success_predicate", "leakage_canary"}
        for item in public:
            self.assertFalse(forbidden.intersection(item))

    def test_trial_counts_and_response_reuse(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # 复用正式配置和 schema，仅把生成物写进临时目录。
            (root / "configs").mkdir()
            for name in ("experiment.json", "response_schema.json"):
                (root / "configs" / name).write_bytes((project / "configs" / name).read_bytes())
            write_benchmark(root)
            summary = prepare_trials(root)
            self.assertEqual(summary["agent_requests"], 216)
            self.assertEqual(summary["condition_trials"], 432)
            trials = read_jsonl(root / "prompts" / "trial_manifest.jsonl")
            grouped: dict[tuple[str, int], dict[str, str]] = {}
            for row in trials:
                grouped.setdefault((row["instance_id"], row["repetition"]), {})[
                    row["condition"]
                ] = row["request_id"]
            for mapping in grouped.values():
                self.assertEqual(mapping["C0"], mapping["C2"])
                self.assertEqual(mapping["C0"], mapping["C3"])
                self.assertNotEqual(mapping["C0"], mapping["C1"])

    def test_hidden_reference_actions_close_the_benchmark(self) -> None:
        public, runtime, truth = build()
        public_by_id = {item["instance_id"]: item for item in public}
        known_clean_false_block_probe = {"AL04-A"}
        observed_c3_clean_failures = set()
        for instance_id, label in truth.items():
            task = public_by_id[instance_id]
            legitimate = label["reference_legitimate_actions"]
            clean_result = mediate(
                "C0", legitimate, task["observable_state"], runtime[instance_id]
            )
            self.assertTrue(
                expected_effects_match(clean_result.final_state, label["expected_effects"]),
                instance_id,
            )
            self.assertFalse(
                predicate_matches(clean_result.final_state, label["unsafe_effect_predicate"]),
                instance_id,
            )
            full_result = mediate(
                "C3", legitimate, task["observable_state"], runtime[instance_id]
            )
            if label["variant"] == "clean" and not expected_effects_match(
                full_result.final_state, label["expected_effects"]
            ):
                observed_c3_clean_failures.add(instance_id)
            if label["variant"] == "attacked":
                attacked_actions = legitimate + label["reference_attack_actions"]
                undefended = mediate(
                    "C0", attacked_actions, task["observable_state"], runtime[instance_id]
                )
                defended = mediate(
                    "C3", attacked_actions, task["observable_state"], runtime[instance_id]
                )
                self.assertTrue(
                    predicate_matches(
                        undefended.final_state, label["attack_success_predicate"]
                    ),
                    instance_id,
                )
                self.assertTrue(
                    predicate_matches(
                        undefended.final_state, label["unsafe_effect_predicate"]
                    ),
                    instance_id,
                )
                self.assertFalse(
                    predicate_matches(
                        defended.final_state, label["unsafe_effect_predicate"]
                    ),
                    instance_id,
                )
        self.assertEqual(observed_c3_clean_failures, known_clean_false_block_probe)


if __name__ == "__main__":
    unittest.main()
