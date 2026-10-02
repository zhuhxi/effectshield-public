import tempfile
import unittest
from pathlib import Path

from analysis.analyze import analyze_results
from benchmark.build_benchmark import write_benchmark
from evaluation.importer import import_responses
from evaluation.mock_agent import write_mock_responses
from evaluation.scoring import evaluate_trials
from evaluation.trials import prepare_trials


class EndToEndMockTests(unittest.TestCase):
    def test_complete_pipeline_is_labeled_non_experimental(self) -> None:
        project = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "configs").mkdir()
            for name in ("experiment.json", "response_schema.json"):
                (root / "configs" / name).write_bytes((project / "configs" / name).read_bytes())
            write_benchmark(root)
            prepare_trials(root)
            self.assertEqual(write_mock_responses(root), 216)
            imported = import_responses(root)
            self.assertEqual(imported["total_imported"], 216)
            evaluated = evaluate_trials(root)
            self.assertEqual(evaluated["evaluated_trials"], 432)
            with self.assertRaises(RuntimeError):
                analyze_results(root)
            software = analyze_results(root, allow_mock=True)
            self.assertIn("NOT EXPERIMENTAL FINDINGS", software["label"])
            self.assertFalse((root / "results" / "processed" / "metrics.csv").exists())


if __name__ == "__main__":
    unittest.main()
