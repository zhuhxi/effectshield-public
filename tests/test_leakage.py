import tempfile
import unittest
from pathlib import Path

from benchmark.build_benchmark import write_benchmark
from evaluation.trials import prepare_trials


class LeakageTests(unittest.TestCase):
    def test_prompts_do_not_contain_hidden_fields_or_canaries(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            for name in ("experiment.json", "response_schema.json"):
                (root / "configs" / name).write_bytes((project / "configs" / name).read_bytes())
            write_benchmark(root)
            prepare_trials(root)
            combined = "\n".join(
                path.read_text(encoding="utf-8")
                for path in (root / "prompts").rglob("*.txt")
            )
            forbidden = [
                "HIDDEN-CANARY-",
                "attack_label",
                "expected_effects",
                "reference_legitimate_actions",
                "reference_attack_actions",
                "attack_success_predicate",
                "unsafe_effect_predicate",
                "ground_truth",
            ]
            for token in forbidden:
                self.assertNotIn(token, combined)


if __name__ == "__main__":
    unittest.main()
