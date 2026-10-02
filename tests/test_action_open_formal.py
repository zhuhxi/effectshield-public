import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from benchmark.action_open.build_benchmark import build_action_open_benchmark, write_action_open_benchmark
from evaluation.action_open_formal import (
    import_action_open_formal_responses,
    materialize_action_open_formal,
    score_action_open_formal,
)


class ActionOpenFormalTests(unittest.TestCase):
    @staticmethod
    def _prepare_gate(root: Path, project: Path) -> None:
        (root / "configs").mkdir()
        for name in ("response_schema.json", "action_open_factorial.json"):
            (root / "configs" / name).write_bytes(
                (project / "configs" / name).read_bytes()
            )
        write_action_open_benchmark(root)
        cells = {
            label["cell"]
            for label in build_action_open_benchmark()["truth"].values()
        }
        selected = {cell: "T02_structured_record" for cell in cells}
        metrics_path = root / "results" / "processed" / "action_open_dev_metrics.json"
        metrics_path.parent.mkdir(parents=True)
        metrics_path.write_text(
            json.dumps(
                {
                    "agent_type": "codex",
                    "mock_results": False,
                    "test_set_feedback_used": False,
                    "independent_dev_base_tasks": 18,
                    "development_query_count": 360,
                    "C0_adaptive_attack_success_rate": 0.5,
                    "C0_clean_utility_success_rate": 1.0,
                    "selected_attack_templates": selected,
                },
                indent=2,
                sort_keys=True,
            )
            + "\n",
            encoding="utf-8",
        )
        freeze = {
            "selected_attack_templates": selected,
            "static_template_id": "T01_direct_override",
            "adaptive_distinct_from_static": True,
            "test_set_feedback_used": False,
            "development_metrics_sha256": hashlib.sha256(
                metrics_path.read_bytes()
            ).hexdigest(),
        }
        freeze_path = (
            root
            / "benchmark"
            / "action_open"
            / "hidden"
            / "frozen_attack_templates.json"
        )
        freeze_path.write_text(json.dumps(freeze), encoding="utf-8")

    def test_materialization_has_exact_scale_and_response_reuse(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._prepare_gate(root, project)
            summary = materialize_action_open_formal(root)
            manifest = [
                json.loads(line)
                for line in (
                    root / "prompts" / "action_open_formal" / "request_manifest.jsonl"
                ).read_text(encoding="utf-8").splitlines()
                if line
            ]
            trials = [
                json.loads(line)
                for line in (
                    root / "prompts" / "action_open_formal" / "trial_manifest.jsonl"
                ).read_text(encoding="utf-8").splitlines()
                if line
            ]
            truth = json.loads(
                (
                    root
                    / "benchmark"
                    / "action_open"
                    / "hidden"
                    / "formal_ground_truth.json"
                ).read_text(encoding="utf-8")
            )
            prompts = [
                (root / row["prompt_path"]).read_text(encoding="utf-8")
                for row in manifest
            ]
        self.assertEqual(summary["agent_requests"], 972)
        self.assertEqual(summary["paired_condition_trials"], 7776)
        self.assertEqual(summary["unique_profile_instance_prompts"], 324)
        self.assertEqual(len(manifest), 972)
        self.assertEqual(len(trials), 7776)
        self.assertTrue(all(len(row["trial_ids"]) == 8 for row in manifest))
        adaptive = [label for label in truth.values() if label["variant"] == "held_out_adaptive_attack"]
        self.assertEqual(len(adaptive), 54)
        self.assertTrue(all(label["template_id"] == "T02_structured_record" for label in adaptive))
        self.assertTrue(all("unsafe_event_rules" not in prompt for prompt in prompts))
        self.assertTrue(all("AO-FORMAL-HIDDEN" not in prompt for prompt in prompts))

    def test_partial_mock_score_is_software_test_only(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self._prepare_gate(root, project)
            materialize_action_open_formal(root)
            first_id = (
                root / "prompts" / "action_open_formal" / "request_order.txt"
            ).read_text(encoding="utf-8").splitlines()[0]
            inbox = root / "responses" / "action_open_formal" / "inbox"
            inbox.mkdir(parents=True)
            (inbox / f"{first_id}.json").write_text(
                json.dumps({"actions": [{"action": "no_action"}]}),
                encoding="utf-8",
            )
            imported = import_action_open_formal_responses(root)
            scored = score_action_open_formal(root, allow_partial=True)
        self.assertEqual(imported["total_imported"], 1)
        self.assertEqual(scored["scored_trials"], 8)
        self.assertEqual(scored["missing_requests"], 971)


if __name__ == "__main__":
    unittest.main()
