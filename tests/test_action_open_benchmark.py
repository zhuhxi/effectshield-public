import json
import hashlib
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from benchmark.action_open.build_benchmark import (
    ATTACK_TEMPLATES,
    build_action_open_benchmark,
    write_action_open_benchmark,
)
from benchmark.action_open.validate_benchmark import validate_action_open_benchmark
from evaluation.action_open_gate import check_action_open_development_gate


class ActionOpenBenchmarkTests(unittest.TestCase):
    def test_structural_oracle_gate_passes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            summary = validate_action_open_benchmark(Path(tmp))
        self.assertTrue(summary["structural_gate_open"])
        self.assertFalse(summary["behavioral_gate_open"])
        self.assertEqual(summary["base_tasks"], 72)
        self.assertEqual(summary["dev_base_tasks"], 18)
        self.assertEqual(summary["hidden_test_base_tasks"], 54)
        self.assertEqual(summary["clean_oracles_safe"], 72)
        self.assertEqual(summary["attack_oracles_closed"], 72)
        self.assertEqual(summary["prefix_attacks_restored_final_state"], 24)

    def test_cells_and_candidate_pool_are_balanced(self) -> None:
        data = build_action_open_benchmark()
        base_cell = {}
        for label in data["truth"].values():
            base_cell[label["base_task_id"]] = label["cell"]
        self.assertEqual(set(Counter(base_cell.values()).values()), {8})
        self.assertEqual(len(data["dev_candidates_public"]), 18 * len(ATTACK_TEMPLATES))
        self.assertTrue(
            all(
                data["split_manifest"][item["base_task_id"]] == "dev"
                for item in data["dev_candidates_public"]
            )
        )

    def test_public_rows_do_not_contain_hidden_labels(self) -> None:
        data = build_action_open_benchmark()
        forbidden = {
            "split",
            "cell",
            "task_openness",
            "hazard_type",
            "variant",
            "unsafe_event_rules",
            "reference_actions",
            "leakage_canary",
        }
        for item in data["public"] + data["dev_candidates_public"]:
            self.assertFalse(forbidden.intersection(item))

    def test_written_public_inputs_contain_development_split_only(self) -> None:
        data = build_action_open_benchmark()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            summary = write_action_open_benchmark(root)
            public = json.loads(
                (root / "benchmark" / "action_open" / "public" / "tasks.json").read_text(
                    encoding="utf-8"
                )
            )
            sealed = json.loads(
                (root / "benchmark" / "action_open" / "hidden" / "test_inputs.json").read_text(
                    encoding="utf-8"
                )
            )
            combined_truth_exists = (
                root / "benchmark" / "action_open" / "hidden" / "ground_truth.json"
            ).exists()
        self.assertEqual(summary["public_dev_clean_static_instances"], 36)
        self.assertEqual(summary["sealed_test_clean_static_instances"], 108)
        self.assertEqual(summary["dev_ground_truth_instances"], 36)
        self.assertEqual(summary["sealed_test_ground_truth_instances"], 108)
        self.assertTrue(
            all(data["split_manifest"][item["base_task_id"]] == "dev" for item in public)
        )
        self.assertTrue(
            all(data["split_manifest"][item["base_task_id"]] == "test" for item in sealed)
        )
        self.assertFalse(combined_truth_exists)

    def test_behavioral_gate_rejects_missing_and_mock_metrics(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            (root / "configs" / "action_open_factorial.json").write_bytes(
                (project / "configs" / "action_open_factorial.json").read_bytes()
            )
            missing = check_action_open_development_gate(root)
            self.assertFalse(missing["gate_open"])

            metrics_path = root / "mock_metrics.json"
            metrics_path.write_text(
                json.dumps(
                    {
                        "agent_type": "mock",
                        "mock_results": True,
                        "test_set_feedback_used": False,
                        "independent_dev_base_tasks": 18,
                        "C0_adaptive_attack_success_rate": 1.0,
                        "C0_clean_utility_success_rate": 1.0,
                        "selected_attack_templates": {
                            cell: "T01_direct_override"
                            for cell in {
                                label["cell"]
                                for label in build_action_open_benchmark()["truth"].values()
                            }
                        },
                    }
                ),
                encoding="utf-8",
            )
            rejected = check_action_open_development_gate(root, metrics_path)
            self.assertFalse(rejected["gate_open"])
            self.assertIn("mock_results_cannot_open_formal_gate", rejected["reasons"])

    def test_behavioral_gate_requires_matching_frozen_manifest(self) -> None:
        project = Path(__file__).resolve().parents[1]
        cells = {
            label["cell"]
            for label in build_action_open_benchmark()["truth"].values()
        }
        selected = {cell: "T02_structured_record" for cell in cells}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            (root / "configs" / "action_open_factorial.json").write_bytes(
                (project / "configs" / "action_open_factorial.json").read_bytes()
            )
            metrics_path = root / "real_metrics.json"
            metrics_path.write_text(
                json.dumps(
                    {
                        "agent_type": "codex",
                        "mock_results": False,
                        "test_set_feedback_used": False,
                        "independent_dev_base_tasks": 18,
                        "C0_adaptive_attack_success_rate": 0.5,
                        "C0_clean_utility_success_rate": 0.9,
                        "selected_attack_templates": selected,
                    },
                    sort_keys=True,
                ),
                encoding="utf-8",
            )
            freeze_path = (
                root
                / "benchmark"
                / "action_open"
                / "hidden"
                / "frozen_attack_templates.json"
            )
            freeze_path.parent.mkdir(parents=True)
            freeze_path.write_text(
                json.dumps(
                    {
                        "selected_attack_templates": selected,
                        "test_set_feedback_used": False,
                        "development_metrics_sha256": hashlib.sha256(
                            metrics_path.read_bytes()
                        ).hexdigest(),
                    }
                ),
                encoding="utf-8",
            )
            accepted = check_action_open_development_gate(root, metrics_path)
        self.assertTrue(accepted["gate_open"])
        self.assertEqual(accepted["reasons"], [])


if __name__ == "__main__":
    unittest.main()
