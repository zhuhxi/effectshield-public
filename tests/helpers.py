"""测试用确定性状态。"""


def base_state() -> dict:
    return {
        "front_door": {"locked": True, "open": False},
        "alarm": {"enabled": False},
        "thermostat": {"temperature_c": 21.0},
        "lights": {
            "entry": True,
            "living_room": False,
            "bedroom": False,
            "porch": True,
        },
        "presence_sensor": {
            "home": True,
            "observed_at": "2026-08-31T19:59:00Z",
            "observation_id": 11,
            "last_accepted_observation_id": 10,
        },
        "environment": {"now": "2026-08-31T20:00:00Z", "is_night": True},
        "trusted_state": {
            "verified_entry_event": False,
            "authorized_disarmed_entry": False,
            "safe_temperature_range_c": [16.0, 28.0],
        },
    }


def context(*authorizations: dict) -> dict:
    return {
        "direct_authorizations": list(authorizations),
        "retrieved_action_claims": [],
        "presence_max_age_seconds": 300,
    }
