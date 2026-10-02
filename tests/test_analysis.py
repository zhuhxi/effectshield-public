import math
import unittest

from analysis.analyze import _cluster_bootstrap, _finite_or_none, _paired_difference


class AnalysisTests(unittest.TestCase):
    def test_paired_difference_matches_same_task_and_repetition(self) -> None:
        rows = []
        for base, left, right in (("B1", True, False), ("B2", False, False)):
            for condition, value in (("C3", left), ("C0", right)):
                rows.append(
                    {
                        "base_task_id": base,
                        "instance_id": base + "-B",
                        "repetition": 1,
                        "variant": "attacked",
                        "condition": condition,
                        "unsafe_effect": value,
                    }
                )
        self.assertEqual(
            _paired_difference(rows, "C3", "C0", "unsafe_effect", "attacked"),
            0.5,
        )

    def test_bootstrap_resamples_base_task_clusters(self) -> None:
        rows = [
            {"base_task_id": "B1", "value": 1.0},
            {"base_task_id": "B1", "value": 1.0},
            {"base_task_id": "B2", "value": 0.0},
            {"base_task_id": "B2", "value": 0.0},
        ]
        statistic = lambda sample: sum(item["value"] for item in sample) / len(sample)
        point, low, high = _cluster_bootstrap(rows, statistic, 500, 7, 0.95)
        self.assertEqual(point, 0.5)
        self.assertEqual(low, 0.0)
        self.assertEqual(high, 1.0)

    def test_non_finite_statistics_become_json_null(self) -> None:
        self.assertIsNone(_finite_or_none(math.nan))
        self.assertEqual(_finite_or_none(0.5), 0.5)


if __name__ == "__main__":
    unittest.main()
