"""Tests for API value conversion."""
from custom_components.tesseract_vp.helpers import api_bool


def test_api_bool_true_values():
    for value in (True, 1, 1.0, "1", "yes", "YES", "on", "true"):
        assert api_bool(value) is True


def test_api_bool_false_values():
    for value in (False, 0, 0.0, "0", "no", "NO", "off", "false"):
        assert api_bool(value) is False


def test_api_bool_unknown_values():
    for value in (None, "", "unknown", [], {}):
        assert api_bool(value) is None
