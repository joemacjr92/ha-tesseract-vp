"""Tests for the /api/info signal parser."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
import sys
from types import ModuleType

_PACKAGE_PATH = Path(__file__).parents[1] / "custom_components/tesseract_vp"
_PACKAGE_NAME = "tesseract_vp_test"
_package = ModuleType(_PACKAGE_NAME)
_package.__path__ = [str(_PACKAGE_PATH)]
sys.modules[_PACKAGE_NAME] = _package

for _module_name in ("signal_state", "signal_parser"):
    _spec = spec_from_file_location(
        f"{_PACKAGE_NAME}.{_module_name}",
        _PACKAGE_PATH / f"{_module_name}.py",
    )
    assert _spec is not None and _spec.loader is not None
    _module = module_from_spec(_spec)
    sys.modules[_spec.name] = _module
    _spec.loader.exec_module(_module)

parse_info = sys.modules[f"{_PACKAGE_NAME}.signal_parser"].parse_info


def test_parse_info_preserves_input_and_output_fields():
    parsed = parse_info(
        {
            "input": {
                "width": 3840,
                "height": 2160,
                "fps": 23.976,
                "codec": "HEVC",
                "hdr": "DV",
                "colour": "BT.2020",
            },
            "output": {
                "width": 3840,
                "height": 2160,
                "hz": 23.976,
                "mode": "2160p24hz",
                "format": "444,12bit",
                "signal": "SDR",
                "gamut": "P3",
                "hdcp": {"version": "2.2"},
            },
        }
    )

    assert parsed.input.width == 3840
    assert parsed.input.codec == "HEVC"
    assert parsed.input.hdr == "DV"
    assert parsed.output.format == "444,12bit"
    assert parsed.output.hdcp == {"version": "2.2"}
    assert parsed.raw_info["input"]["fps"] == 23.976


def test_parse_info_keeps_missing_fields_unknown():
    parsed = parse_info({"input": {}, "output": {}})

    assert parsed.input.width is None
    assert parsed.output.mode is None


def test_parse_info_rejects_invalid_nested_values():
    import pytest

    with pytest.raises(ValueError, match="input.codec"):
        parse_info({"input": {"codec": []}, "output": {}})
