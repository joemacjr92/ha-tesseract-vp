"""Tests for validation of device-reported numeric entity limits."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from homeassistant.exceptions import HomeAssistantError

from custom_components.tesseract_vp.number import (
    TesseractPictureNumber,
    TesseractTargetNitsNumber,
    _validated_limits,
)
from custom_components.tesseract_vp.number_specs import PICTURE_CONTROL_SPECS


@pytest.mark.parametrize(
    ("setting", "expected"),
    [
        ({"min": 25, "max": 9000}, (25.0, 9000.0)),
        ([25, 9000], (25.0, 9000.0)),
        ((25, 9000), (25.0, 9000.0)),
        ({"min": 25}, (25.0, 10000.0)),
        ({"max": 9000}, (20.0, 9000.0)),
        ([None, 9000], (20.0, 9000.0)),
        ({"min": True, "max": 9000}, (20.0, 9000.0)),
        ({"min": "invalid", "max": 9000}, (20.0, 9000.0)),
        ([float("nan"), 9000], (20.0, 9000.0)),
        ([20, float("inf")], (20.0, 10000.0)),
        ([float("-inf"), 9000], (20.0, 9000.0)),
        ([9000, 20], (20.0, 10000.0)),
        ({"min": 11000, "max": 12000}, (11000.0, 12000.0)),
        ([20, 10000, 20000], (20.0, 10000.0)),
        ("invalid", (20.0, 10000.0)),
        (None, (20.0, 10000.0)),
    ],
)
def test_validated_limits(setting, expected):
    """Malformed limits fall back without leaking invalid or reversed ranges."""
    assert _validated_limits(setting, 20.0, 10000.0) == expected


def test_target_nits_entity_uses_shared_limit_validation():
    """Target-nits entities apply valid partial limits and reject reversed pairs."""
    entity = object.__new__(TesseractTargetNitsNumber)
    entity.coordinator = SimpleNamespace(
        data={"status": {"limits": {"target_nits": {"min": 30, "max": 8000}}}}
    )
    entity._parameter = "target_nits"
    entity._fallback_min = 20.0
    entity._fallback_max = 10000.0

    assert entity.native_min_value == 30.0
    assert entity.native_max_value == 8000.0

    entity.coordinator.data["status"]["limits"]["target_nits"] = {
        "min": 9000,
        "max": 8000,
    }
    assert entity.native_min_value == 20.0
    assert entity.native_max_value == 10000.0


def test_picture_entity_accepts_dictionary_limits_and_preserves_transform():
    """Picture limits share validation and retain negative-scale display mapping."""
    entity = object.__new__(TesseractPictureNumber)
    entity.coordinator = SimpleNamespace(
        data={"status": {"params": {}, "limits": {"hl_adj": {"min": -2, "max": 4}}}}
    )
    entity._spec = PICTURE_CONTROL_SPECS["highlights"]

    # The API range [-2, 4] maps through scale -1 to display range [-4, 2].
    assert entity.native_min_value == -4.0
    assert entity.native_max_value == 2.0


def test_picture_entity_falls_back_for_nonfinite_limits():
    """Non-finite API bounds do not escape into the HA entity range."""
    entity = object.__new__(TesseractPictureNumber)
    entity.coordinator = SimpleNamespace(
        data={"status": {"params": {}, "limits": {"hl_adj": [float("nan"), 4]}}}
    )
    entity._spec = PICTURE_CONTROL_SPECS["highlights"]

    # Keep the valid API max=4 and fall back only for the malformed min.
    assert entity.native_min_value == -4.0
    assert entity.native_max_value == 5.0


@pytest.mark.parametrize("control", list(PICTURE_CONTROL_SPECS))
async def test_picture_control_fallback_endpoints_round_trip(control):
    """Every picture control writes both fallback endpoints in API units."""
    from unittest.mock import AsyncMock

    spec = PICTURE_CONTROL_SPECS[control]
    api_endpoints = (
        spec["min"] / spec["scale"] + spec["offset"],
        spec["max"] / spec["scale"] + spec["offset"],
    )
    api_min, api_max = min(api_endpoints), max(api_endpoints)
    coordinator = SimpleNamespace(
        data={
            "status": {
                "params": {},
                "limits": {spec["api_key"]: [api_min, api_max]},
            }
        },
        api=SimpleNamespace(set_params=AsyncMock()),
        async_refresh_status=AsyncMock(),
    )
    entity = object.__new__(TesseractPictureNumber)
    entity.coordinator = coordinator
    entity._spec = spec

    assert entity.native_min_value == pytest.approx(spec["min"])
    assert entity.native_max_value == pytest.approx(spec["max"])

    for display_value in (spec["min"], spec["max"]):
        await entity.async_set_native_value(display_value)

        expected_api_value = display_value / spec["scale"] + spec["offset"]
        coordinator.api.set_params.assert_awaited_with(
            {spec["api_key"]: pytest.approx(expected_api_value)}
        )
        coordinator.async_refresh_status.assert_awaited()
        coordinator.data["status"]["params"][spec["api_key"]] = expected_api_value
        assert entity.native_value == pytest.approx(
            round(display_value, spec["decimals"])
        )
        coordinator.api.set_params.reset_mock()
        coordinator.async_refresh_status.reset_mock()


@pytest.mark.parametrize(
    ("control", "display_value"),
    [
        ("depth", 2.5),
        ("scene_brightness", -0.35),
        ("shadow_detail", 2.1),
        ("deep_lift", 0.75),
        ("black_floor_limit", 0.11),
        ("black_floor_speed", 2.25),
    ],
)
async def test_picture_control_fractional_values_round_trip(control, display_value):
    """Fractional slider values retain their configured precision and mapping."""
    from unittest.mock import AsyncMock

    spec = PICTURE_CONTROL_SPECS[control]
    api_endpoints = (
        spec["min"] / spec["scale"] + spec["offset"],
        spec["max"] / spec["scale"] + spec["offset"],
    )
    coordinator = SimpleNamespace(
        data={
            "status": {
                "params": {},
                "limits": {spec["api_key"]: [min(api_endpoints), max(api_endpoints)]},
            }
        },
        api=SimpleNamespace(set_params=AsyncMock()),
        async_refresh_status=AsyncMock(),
    )
    entity = object.__new__(TesseractPictureNumber)
    entity.coordinator = coordinator
    entity._spec = spec

    await entity.async_set_native_value(display_value)

    expected_api_value = display_value / spec["scale"] + spec["offset"]
    coordinator.api.set_params.assert_awaited_once_with(
        {spec["api_key"]: pytest.approx(expected_api_value)}
    )
    coordinator.data["status"]["params"][spec["api_key"]] = expected_api_value
    assert entity.native_value == pytest.approx(
        round(display_value, spec["decimals"])
    )


@pytest.mark.parametrize(
    ("control", "api_value", "expected_display"),
    [
        ("highlights", 2.0, -2.0),
        ("midtone_scaling", 0.5, 3.0),
        ("midtone_contrast", 0.2, 20.0),
        ("highlight_brightness", 0.2, 20.0),
        ("highlight_dimming", 0.8, 80.0),
        ("white_hot", 0.6, 60.0),
        ("clip_guard", 0.65, 65.0),
        ("shadow_depth", 0.183, 18.0),
        ("shadow_detail", 2.06663, 2.1),
    ],
)
def test_picture_control_api_values_use_expected_display_precision(
    control, api_value, expected_display
):
    """Scale, offset, and display rounding stay stable for representative API values."""
    spec = PICTURE_CONTROL_SPECS[control]
    entity = object.__new__(TesseractPictureNumber)
    entity._spec = spec

    assert entity._api_to_display(api_value) == expected_display



@pytest.mark.parametrize("control", list(PICTURE_CONTROL_SPECS))
async def test_picture_control_rejects_values_off_native_step(control):
    """In-range values between advertised slider increments never reach the API."""
    from unittest.mock import AsyncMock

    spec = PICTURE_CONTROL_SPECS[control]
    minimum = spec["min"]
    maximum = spec["max"]
    coordinator = SimpleNamespace(
        data={"status": {"params": {}, "limits": {}}},
        api=SimpleNamespace(set_params=AsyncMock()),
        async_refresh_status=AsyncMock(),
    )
    entity = object.__new__(TesseractPictureNumber)
    entity.coordinator = coordinator
    entity._spec = spec

    off_step_value = minimum + spec["step"] / 2
    assert minimum < off_step_value < maximum

    with pytest.raises(HomeAssistantError, match="increments"):
        await entity.async_set_native_value(off_step_value)

    coordinator.api.set_params.assert_not_awaited()
    coordinator.async_refresh_status.assert_not_awaited()


@pytest.mark.parametrize("control", list(PICTURE_CONTROL_SPECS))
async def test_picture_control_accepts_first_native_step(control):
    """The first valid increment above minimum remains writable for every control."""
    from unittest.mock import AsyncMock

    spec = PICTURE_CONTROL_SPECS[control]
    minimum = spec["min"]
    value = minimum + spec["step"]
    coordinator = SimpleNamespace(
        data={"status": {"params": {}, "limits": {}}},
        api=SimpleNamespace(set_params=AsyncMock()),
        async_refresh_status=AsyncMock(),
    )
    entity = object.__new__(TesseractPictureNumber)
    entity.coordinator = coordinator
    entity._spec = spec

    await entity.async_set_native_value(value)

    expected_api_value = value / spec["scale"] + spec["offset"]
    coordinator.api.set_params.assert_awaited_once_with(
        {spec["api_key"]: pytest.approx(expected_api_value)}
    )
    coordinator.async_refresh_status.assert_awaited_once()


async def test_picture_control_rejects_nonfinite_value():
    """NaN and infinities cannot bypass the picture-control range gate."""
    from unittest.mock import AsyncMock

    spec = PICTURE_CONTROL_SPECS["scene_brightness"]
    coordinator = SimpleNamespace(
        data={"status": {"params": {}, "limits": {}}},
        api=SimpleNamespace(set_params=AsyncMock()),
        async_refresh_status=AsyncMock(),
    )
    entity = object.__new__(TesseractPictureNumber)
    entity.coordinator = coordinator
    entity._spec = spec

    for value in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(HomeAssistantError):
            await entity.async_set_native_value(value)

    coordinator.api.set_params.assert_not_awaited()
    coordinator.async_refresh_status.assert_not_awaited()
