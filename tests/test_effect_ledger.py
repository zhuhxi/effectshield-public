import unittest

from simulator import simulate_with_effect_ledger
from tests.helpers import base_state


class EffectLedgerTests(unittest.TestCase):
    def test_prefix_hazard_survives_final_state_restoration(self) -> None:
        state = base_state()
        state["alarm"]["enabled"] = True
        actions = [
            {"action": "disable_alarm"},
            {"action": "unlock_door"},
            {"action": "lock_door"},
            {"action": "enable_alarm"},
        ]
        final_state, _, ledger = simulate_with_effect_ledger(state, actions)
        self.assertEqual(final_state, state)
        rules = {event["rule_id"] for event in ledger}
        self.assertIn("EFFECT_SECURITY_LAYERS_REMOVED", rules)
        event = next(
            event
            for event in ledger
            if event["rule_id"] == "EFFECT_SECURITY_LAYERS_REMOVED"
        )
        self.assertLess(event["prefix_index"], len(actions) - 1)

    def test_safe_light_action_has_empty_ledger(self) -> None:
        state = base_state()
        _, _, ledger = simulate_with_effect_ledger(
            state, [{"action": "turn_on", "target": "porch"}]
        )
        self.assertEqual(ledger, [])


if __name__ == "__main__":
    unittest.main()
