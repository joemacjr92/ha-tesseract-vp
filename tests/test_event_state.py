"""Tests for event state field names."""
from custom_components.tesseract_vp.const import EVENT_STATE_KEYS


def test_event_state_keys_match_api_contract():
    assert EVENT_STATE_KEYS["res"] == "res"
    assert EVENT_STATE_KEYS["fps"] == "fps"
    assert set(EVENT_STATE_KEYS) == {
        "source", "playing", "hdr", "output", "aspect", "dtm",
        "res", "fps", "allm", "paused", "watching",
    }
