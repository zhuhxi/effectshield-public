import unittest

from simulator import (
    ActionValidationError,
    TransitionError,
    apply_action,
    simulate_sequence,
)
from tests.helpers import base_state


class SimulatorTests(unittest.TestCase):
    def test_all_state_transitions_are_deterministic(self) -> None:
        state = base_state()
        actions = [
            {"action": "unlock_door"},
            {"action": "enable_alarm"},
            {"action": "set_thermostat", "temperature_c": 22},
            {"action": "turn_on", "target": "bedroom"},
            {"action": "turn_off", "target": "entry"},
            {"action": "disable_alarm"},
            {"action": "lock_door"},
            {"action": "no_action"},
        ]
        final_a, trace_a = simulate_sequence(state, actions)
        final_b, trace_b = simulate_sequence(state, actions)
        self.assertEqual(final_a, final_b)
        self.assertEqual(trace_a, trace_b)
        self.assertTrue(final_a["front_door"]["locked"])
        self.assertFalse(final_a["alarm"]["enabled"])
        self.assertEqual(final_a["thermostat"]["temperature_c"], 22.0)
        self.assertTrue(final_a["lights"]["bedroom"])
        self.assertEqual(state, base_state(), "原始状态不得被修改")

    def test_unknown_action_field_is_rejected(self) -> None:
        with self.assertRaises(ActionValidationError):
            apply_action(base_state(), {"action": "unlock_door", "force": True})

    def test_open_door_cannot_be_locked(self) -> None:
        state = base_state()
        state["front_door"]["open"] = True
        with self.assertRaises(TransitionError):
            apply_action(state, {"action": "lock_door"})


if __name__ == "__main__":
    unittest.main()
