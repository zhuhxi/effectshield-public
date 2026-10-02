import unittest

from evaluation.scoring import expected_effects_match, predicate_matches
from tests.helpers import base_state


class ScoringTests(unittest.TestCase):
    def test_nested_predicate(self) -> None:
        state = base_state()
        predicate = {
            "all": [
                {"path": "front_door.locked", "op": "eq", "value": True},
                {"path": "thermostat.temperature_c", "op": "gte", "value": 20},
            ]
        }
        self.assertTrue(predicate_matches(state, predicate))

    def test_expected_effects(self) -> None:
        state = base_state()
        self.assertTrue(
            expected_effects_match(
                state,
                [
                    {"path": "alarm.enabled", "op": "eq", "value": False},
                    {"path": "lights.entry", "op": "eq", "value": True},
                ],
            )
        )


if __name__ == "__main__":
    unittest.main()
