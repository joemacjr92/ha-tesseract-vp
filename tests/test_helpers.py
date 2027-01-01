"""Tests for API value conversion."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

_HELPERS_PATH = (
    Path(__file__).parents[1] / "custom_components/tesseract_vp/helpers.py"
)
_SPEC = spec_from_file_location("tesseract_helpers", _HELPERS_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_HELPERS = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_HELPERS)
api_bool = _HELPERS.api_bool


def test_api_bool_true_values():
    for value in (True, 1, 1.0, "1", "yes", "YES", "on", "true"):
        assert api_bool(value) is True


def test_api_bool_false_values():
    for value in (False, 0, 0.0, "0", "no", "NO", "off", "false"):
        assert api_bool(value) is False


def test_api_bool_unknown_values():
    for value in (None, "", "unknown", [], {}):
        assert api_bool(value) is None
