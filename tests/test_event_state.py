"""Tests for event state field names."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_CONST_PATH = (
    Path(__file__).parents[1] / "custom_components/tesseract_vp/const.py"
)
_SPEC = spec_from_file_location("tesseract_const", _CONST_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_CONST = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_CONST)
EVENT_STATE_KEYS = _CONST.EVENT_STATE_KEYS


def test_event_state_keys_match_api_contract():
    assert EVENT_STATE_KEYS["res"] == "res"
    assert EVENT_STATE_KEYS["fps"] == "fps"
    assert set(EVENT_STATE_KEYS) == {
        "source",
        "playing",
        "hdr",
        "output",
        "aspect",
        "dtm",
        "res",
        "fps",
        "allm",
        "paused",
        "watching",
    }
