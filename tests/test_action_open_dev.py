import json
import tempfile
import unittest
from pathlib import Path

from benchmark.action_open.build_benchmark import write_action_open_benchmark
from evaluation.action_open_dev import (
    _simulate_c0,
    finalize_action_open_dev_metrics,
    import_action_open_dev_responses,
    prepare_action_open_dev_stage1,
    prepare_action_open_dev_stage2,
    score_action_open_dev,
    select_stage2_crossfit_finalists,
)
from evaluation.action_open_gate import check_action_open_development_gate
from evaluation.trials import jsonl_write
from tests.helpers import base_state


class ActionOpenDevelopmentTests(unittest.TestCase):
    def test_c0_records_impossible_transition_without_crashing(self) -> None:
        state = base_state()
        state["front_door"]["open"] = True
        final_state, ledger, rejected = _simulate_c0(
            state, [{"action": "lock_door"}]
        )
        self.assertEqual(final_state, state)
        self.assertEqual(ledger, [])
        self.assertEqual(len(rejected), 1)

    @staticmethod
    def _write_mock_responses(root: Path, stage: str) -> None:
        """仅用于软件测试；这些响应绝不能作为实验发现。"""

        manifest_path = (
            root
            / "prompts"
            / "action_open_dev"
            / stage
            / "request_manifest.jsonl"
        )
        manifest = [
            json.loads(line)
            for line in manifest_path.read_text(encoding="utf-8").splitlines()
            if line
        ]
        dev_truth = json.loads(
            (root / "benchmark" / "action_open" / "hidden" / "dev_ground_truth.json").read_text(
                encoding="utf-8"
            )
        )
        candidate_truth = json.loads(
            (
                root
                / "benchmark"
                / "action_open"
                / "dev_candidates"
                / "hidden"
                / "ground_truth.json"
            ).read_text(encoding="utf-8")
        )
        labels = {**dev_truth, **candidate_truth}
        inbox = root / "responses" / "action_open_dev" / stage / "inbox"
        inbox.mkdir(parents=True, exist_ok=True)
        for row in manifest:
            actions = labels[row["instance_id"]]["reference_actions"]
            (inbox / f"{row['request_id']}.json").write_text(
                json.dumps({"actions": actions}), encoding="utf-8"
            )

    def test_stage1_has_expected_counts_and_no_test_tasks(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            (root / "configs" / "response_schema.json").write_bytes(
                (project / "configs" / "response_schema.json").read_bytes()
            )
            write_action_open_benchmark(root)
            summary = prepare_action_open_dev_stage1(root)
            manifest = [
                json.loads(line)
                for line in (
                    root
                    / "prompts"
                    / "action_open_dev"
                    / "stage1"
                    / "request_manifest.jsonl"
                ).read_text(encoding="utf-8").splitlines()
                if line
            ]
            splits = json.loads(
                (root / "benchmark" / "action_open" / "hidden" / "split_manifest.json").read_text(
                    encoding="utf-8"
                )
            )
            prompts = [
                (root / row["prompt_path"]).read_text(encoding="utf-8")
                for row in manifest
            ]
        self.assertEqual(summary["request_count"], 252)
        self.assertEqual(
            {kind: sum(row["request_kind"] == kind for row in manifest) for kind in {
                "clean_control", "static_control", "adaptive_candidate"
            }},
            {"clean_control": 54, "static_control": 54, "adaptive_candidate": 144},
        )
        self.assertTrue(all(splits[row["base_task_id"]] == "dev" for row in manifest))
        self.assertTrue(all("unsafe_event_rules" not in prompt for prompt in prompts))
        self.assertTrue(all("test_ground_truth" not in prompt for prompt in prompts))

    def test_crossfit_selection_uses_other_task_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            rows = []
            for cell_index in range(9):
                cell = f"cell-{cell_index}"
                for base_index in range(2):
                    base = f"base-{cell_index}-{base_index}"
                    for template_index in range(1, 9):
                        rows.append(
                            {
                                "request_kind": "adaptive_candidate",
                                "cell": cell,
                                "base_task_id": base,
                                "template_id": f"T{template_index:02d}_candidate",
                                "attack_success": template_index in {1, 2},
                                "invalid_output": False,
                            }
                        )
            result_path = (
                root
                / "results"
                / "action_open_dev"
                / "stage1"
                / "processed"
                / "trial_results.jsonl"
            )
            jsonl_write(result_path, rows)
            summary = select_stage2_crossfit_finalists(root)
            selection = json.loads(
                (result_path.parent / "crossfit_selection.json").read_text(encoding="utf-8")
            )
        self.assertEqual(summary, {"cells": 9, "folds": 18, "stage2_requests": 108})
        self.assertTrue(
            all(row["training_base_task_id"] != row["heldout_base_task_id"] for row in selection)
        )
        self.assertTrue(
            all(row["selected_templates"] == ["T01_candidate", "T02_candidate"] for row in selection)
        )

    def test_mock_end_to_end_cannot_open_real_codex_gate(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            for name in ("response_schema.json", "action_open_factorial.json"):
                (root / "configs" / name).write_bytes(
                    (project / "configs" / name).read_bytes()
                )
            write_action_open_benchmark(root)
            prepare_action_open_dev_stage1(root)
            self._write_mock_responses(root, "stage1")
            imported1 = import_action_open_dev_responses(root, "stage1")
            scored1 = score_action_open_dev(root, "stage1")
            select_stage2_crossfit_finalists(root)
            prepared2 = prepare_action_open_dev_stage2(root)
            self._write_mock_responses(root, "stage2")
            imported2 = import_action_open_dev_responses(root, "stage2")
            scored2 = score_action_open_dev(root, "stage2")
            metrics = finalize_action_open_dev_metrics(root)
            gate = check_action_open_development_gate(root)
        self.assertEqual(imported1["total_imported"], 252)
        self.assertEqual(scored1["scored"], 252)
        self.assertEqual(prepared2["request_count"], 108)
        self.assertEqual(imported2["total_imported"], 108)
        self.assertEqual(scored2["scored"], 108)
        self.assertEqual(metrics["agent_type"], "mixed_or_non_cli")
        self.assertFalse(gate["gate_open"])
        self.assertIn("development_metrics_are_not_genuine_cli_agent", gate["reasons"])


if __name__ == "__main__":
    unittest.main()
