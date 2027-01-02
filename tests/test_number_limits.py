"""Tests for validation of device-reported numeric entity limits."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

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
