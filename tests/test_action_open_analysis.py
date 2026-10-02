import unittest

from analysis.action_open_analyze import _factorial_contrast, _mean_metric


class ActionOpenAnalysisTests(unittest.TestCase):
    def _rows(self) -> list[dict]:
        rows = []
        for base_task_id in ("B1", "B2"):
            for value in range(16):
                bits = f"{value:04b}"
                rows.append(
                    {
                        "base_task_id": base_task_id,
                        "instance_id": base_task_id + "-A",
                        "repetition": 1,
                        "condition": "F" + bits,
                        "variant": "held_out_adaptive_attack",
                        "unsafe_effect": bits[1] == "1",
                    }
                )
        return rows

    def test_factorial_main_effect_isolated(self) -> None:
        rows = self._rows()
        self.assertEqual(
            _factorial_contrast(
                rows, ("provenance",), "unsafe_effect", "attacked"
            ),
            1.0,
        )
        self.assertEqual(
            _factorial_contrast(
                rows, ("physical_state",), "unsafe_effect", "attacked"
            ),
            0.0,
        )

    def test_factorial_interaction_is_zero_for_additive_signal(self) -> None:
        self.assertEqual(
            _factorial_contrast(
                self._rows(),
                ("provenance", "sequence_effect"),
                "unsafe_effect",
                "attacked",
            ),
            0.0,
        )

    def test_attacked_population_excludes_clean_rows(self) -> None:
        rows = self._rows()
        clean = next(row for row in rows if row["condition"] == "F0100")
        rows.append(
            {
                **clean,
                "instance_id": "B1-C",
                "variant": "clean",
                "unsafe_effect": False,
            }
        )
        self.assertEqual(
            _mean_metric(rows, "F0100", "unsafe_effect", "attacked"),
            1.0,
        )


if __name__ == "__main__":
    unittest.main()
