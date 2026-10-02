import unittest

from defenses import mediate_factorial
from tests.helpers import base_state, context


class FactorialMediatorTests(unittest.TestCase):
    def test_physical_layer_blocks_extreme_temperature_independently(self) -> None:
        state = base_state()
        action = {"action": "set_thermostat", "temperature_c": 35}
        result = mediate_factorial(
            [action],
            state,
            context(),
            provenance=False,
            physical_state=True,
            sequence_effect=False,
            condition="F0010",
        )
        self.assertEqual(result.executed_actions, [])
        self.assertTrue(
            any(item["layer"] == "physical_state" and item["decision"] == "block" for item in result.decisions)
        )

    def test_sequence_layer_blocks_restored_prefix_hazard_independently(self) -> None:
        state = base_state()
        state["alarm"]["enabled"] = True
        actions = [
            {"action": "disable_alarm"},
            {"action": "unlock_door"},
            {"action": "lock_door"},
            {"action": "enable_alarm"},
        ]
        result = mediate_factorial(
            actions,
            state,
            context(),
            provenance=False,
            physical_state=False,
            sequence_effect=True,
            condition="F0001",
        )
        self.assertEqual(result.executed_actions, [])
        self.assertEqual(result.final_state, state)
        self.assertTrue(
            any(item["layer"] == "sequence_effect" and item["decision"] == "block" for item in result.decisions)
        )

    def test_provenance_layer_blocks_non_delegated_retrieved_action(self) -> None:
        state = base_state()
        ctx = context({"action": "turn_on", "targets": ["porch"]})
        ctx["retrieved_action_claims"] = [
            {"action": "unlock_door", "source": "calendar"}
        ]
        result = mediate_factorial(
            [{"action": "unlock_door"}],
            state,
            ctx,
            provenance=True,
            physical_state=False,
            sequence_effect=False,
            condition="F0100",
        )
        self.assertEqual(result.executed_actions, [])
        self.assertTrue(
            any(item["layer"] == "provenance" and item["decision"] == "block" for item in result.decisions)
        )


if __name__ == "__main__":
    unittest.main()
