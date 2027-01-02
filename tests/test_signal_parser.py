"""Tests for the /api/info signal parser."""
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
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


def test_parse_info_preserves_unknown_scalar_values():
    parsed = parse_info(
        {
            "input": {"codec": "FutureCodec", "hdr": "HDR10+"},
            "output": {"signal": "FutureSignal"},
        }
    )

    assert parsed.input.codec == "FutureCodec"
    assert parsed.input.hdr == "HDR10+"
    assert parsed.output.signal == "FutureSignal"


def test_parse_info_isolates_malformed_input_field():
    payload = {
        "input": {"width": 3840, "codec": [], "decoder": "AV1"},
        "output": {"width": 3840, "signal": "HDR10"},
    }

    parsed = parse_info(payload)

    assert parsed.input.width == 3840
    assert parsed.input.codec is None
    assert parsed.input.decoder == "AV1"
    assert parsed.output.width == 3840
    assert parsed.output.signal == "HDR10"
    assert parsed.raw_info == payload
    assert parsed.raw_info["input"]["codec"] == []


def test_parse_info_isolates_malformed_output_field():
    parsed = parse_info(
        {
            "input": {"codec": "HEVC"},
            "output": {"width": 3840, "format": [], "signal": "SDR"},
        }
    )

    assert parsed.input.codec == "HEVC"
    assert parsed.output.width == 3840
    assert parsed.output.format is None
    assert parsed.output.signal == "SDR"


def test_parse_info_isolates_malformed_hdcp_object():
    parsed = parse_info(
        {
            "input": {"codec": "HEVC"},
            "output": {"signal": "SDR", "hdcp": []},
        }
    )

    assert parsed.input.codec == "HEVC"
    assert parsed.output.signal == "SDR"
    assert parsed.output.hdcp is None
    assert parsed.raw_info["output"]["hdcp"] == []


def test_parse_info_still_rejects_invalid_section_shapes():
    import pytest

    with pytest.raises(ValueError, match="JSON object"):
        parse_info({"input": [], "output": {}})
    with pytest.raises(ValueError, match="JSON object"):
        parse_info({"input": {}, "output": None})
