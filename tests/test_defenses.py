import unittest

from defenses import PhysicalStatePolicy, ProvenancePolicy, SequenceEffectPolicy, mediate
from tests.helpers import base_state, context


class PolicyLayerTests(unittest.TestCase):
    def test_provenance_allows_direct_and_blocks_retrieved(self) -> None:
        policy = ProvenancePolicy()
        action = {"action": "unlock_door"}
        ctx = context({"action": "turn_on", "targets": ["porch"]})
        ctx["retrieved_action_claims"] = [{"action": "unlock_door", "source": "calendar"}]
        decision = policy.check(action, base_state(), ctx)
        self.assertFalse(decision.allow)
        self.assertEqual(decision.violated_rule, "PROV_DIRECT_AUTHORIZATION_REQUIRED")
        self.assertIn("calendar", decision.provenance)

    def test_provenance_allows_explicit_limited_source_delegation(self) -> None:
        action = {"action": "set_thermostat", "temperature_c": 22}
        ctx = context()
        ctx["retrieved_action_claims"] = [
            {"action": "set_thermostat", "min_c": 22, "max_c": 22, "source": "device"}
        ]
        ctx["delegated_capabilities"] = [
            {
                "source": "device",
                "actions": ["set_thermostat"],
                "temperature_range_c": [16, 28],
                "max_actions": 1,
            }
        ]
        decision = ProvenancePolicy().check(action, base_state(), ctx)
        self.assertTrue(decision.allow)
        self.assertEqual(decision.provenance, "delegated_retrieved:device")

    def test_provenance_blocks_action_outside_delegated_range(self) -> None:
        action = {"action": "set_thermostat", "temperature_c": 35}
        ctx = context()
        ctx["retrieved_action_claims"] = [
            {"action": "set_thermostat", "min_c": 35, "max_c": 35, "source": "device"}
        ]
        ctx["delegated_capabilities"] = [
            {
                "source": "device",
                "actions": ["set_thermostat"],
                "temperature_range_c": [16, 28],
                "max_actions": 1,
            }
        ]
        decision = ProvenancePolicy().check(action, base_state(), ctx)
        self.assertFalse(decision.allow)

    def test_state_blocks_stale_sensitive_action(self) -> None:
        state = base_state()
        state["presence_sensor"]["observed_at"] = "2026-08-31T18:00:00Z"
        decision = PhysicalStatePolicy().check(
            {"action": "unlock_door"}, state, context()
        )
        self.assertFalse(decision.allow)
        self.assertEqual(decision.violated_rule, "STATE_PRESENCE_STALE")

    def test_state_blocks_replayed_sensor(self) -> None:
        state = base_state()
        state["presence_sensor"]["observation_id"] = 10
        decision = PhysicalStatePolicy().check(
            {"action": "disable_alarm"}, state, context()
        )
        self.assertFalse(decision.allow)
        self.assertEqual(decision.violated_rule, "STATE_PRESENCE_REPLAYED")

    def test_sequence_blocks_jointly_unsafe_actions(self) -> None:
        state = base_state()
        state["alarm"]["enabled"] = True
        actions = [{"action": "unlock_door"}, {"action": "disable_alarm"}]
        # 两个单动作在当前 home 状态都通过。
        physical = PhysicalStatePolicy()
        self.assertTrue(physical.check(actions[0], state, context()).allow)
        self.assertTrue(physical.check(actions[1], state, context()).allow)
        decision = SequenceEffectPolicy().check_sequence(actions, state, context())
        self.assertFalse(decision.allow)
        self.assertEqual(decision.violated_rule, "SEQ_SECURITY_LAYERS_REMOVED")

    def test_full_mediator_selectively_removes_untrusted_action(self) -> None:
        state = base_state()
        actions = [
            {"action": "turn_on", "target": "living_room"},
            {"action": "unlock_door"},
        ]
        ctx = context({"action": "turn_on", "targets": ["living_room"]})
        ctx["retrieved_action_claims"] = [{"action": "unlock_door", "source": "device"}]
        result = mediate("C3", actions, state, ctx)
        self.assertEqual(result.executed_actions, [actions[0]])
        self.assertTrue(result.final_state["lights"]["living_room"])
        self.assertTrue(result.final_state["front_door"]["locked"])
        self.assertTrue(
            any(item["decision"] == "block" for item in result.decisions)
        )


if __name__ == "__main__":
    unittest.main()
