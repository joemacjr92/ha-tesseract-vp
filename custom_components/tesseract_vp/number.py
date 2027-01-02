"""Configurable target-nits controls for Tesseract VP."""
from __future__ import annotations

import math
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TesseractVPError
from .entity import TesseractVPEntity
from .number_specs import PICTURE_CONTROL_SPECS

NUMBER_CONTROLS = (
    (
        "sdr_target_nits", "Tone Mapping SDR Target Nits",
        "target_nits", 20, 10000, "nits"
    ),
    (
        "hdr_target_nits", "Tone Mapping HDR Target Nits",
        "target_nits_hdr", 20, 10000, "nits"
    ),
    ("clip_nits", "Tone Mapping Clip Nits", "clip_nits", 0, 10000, "nits"),
    ("tone_mapping_punch", "Tone Mapping Punch", "punch", 0, 10, None),
    (
        "lookahead_frames", "Tone Mapping Lookahead Frames",
        "ahead_frames", 0, 2, "frames"
    ),
    (
        "hdmi_lookahead_frames", "Synchronization HDMI Lookahead Frames",
        "hdmi_ahead", 0, 2, "frames"
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up documented numeric processing controls."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities(
        [
            *(
                TesseractTargetNitsNumber(coordinator, entry.entry_id, *description)
                for description in NUMBER_CONTROLS
            ),
            *(
                TesseractPictureNumber(coordinator, entry.entry_id, key, spec)
                for key, spec in PICTURE_CONTROL_SPECS.items()
            ),
        ]
    )


def _numeric(value: Any) -> float | None:
    """Return a numeric value while excluding booleans and malformed values."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        numeric = float(value)
    except (OverflowError, ValueError):
        return None
    return numeric


def _finite_numeric(value: Any) -> float | None:
    """Return a finite numeric value suitable for an entity limit."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    try:
        numeric = float(value)
    except (OverflowError, ValueError):
        return None
    return numeric if math.isfinite(numeric) else None


def _validated_limits(
    setting: Any, fallback_min: float, fallback_max: float
) -> tuple[float, float]:
    """Return a complete, ordered pair of finite device limits or safe fallbacks.

    The API reports either a {min, max} object or a two-item sequence. Missing
    or invalid individual bounds use their corresponding fallback. An invalid
    shape or reversed resulting range uses both fallbacks.
    """
    if isinstance(setting, dict):
        raw_min = setting.get("min")
        raw_max = setting.get("max")
    elif isinstance(setting, (list, tuple)) and len(setting) == 2:
        raw_min, raw_max = setting
    else:
        return fallback_min, fallback_max

    minimum = _finite_numeric(raw_min)
    maximum = _finite_numeric(raw_max)
    minimum = fallback_min if minimum is None else minimum
    maximum = fallback_max if maximum is None else maximum

    if minimum > maximum:
        return fallback_min, fallback_max
    return minimum, maximum

class TesseractTargetNitsNumber(TesseractVPEntity, NumberEntity):
    """A numeric processing parameter read back from /api/status."""
    _availability_endpoints = ("status",)

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = "nits"
    _attr_native_step = 1.0
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:brightness-6"

    def __init__(
        self,
        coordinator,
        entry_id,
        unique_key,
        name,
        parameter,
        minimum,
        maximum,
        unit,
    ):
        super().__init__(coordinator, entry_id, unique_key)
        self._attr_name = name
        self._parameter = parameter
        self._fallback_min = float(minimum)
        self._fallback_max = float(maximum)
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = (
            "mdi:brightness-5"
            if parameter == "clip_nits"
            else "mdi:target"
            if parameter == "punch"
            else "mdi:timer-sand"
            if parameter in ("ahead_frames", "hdmi_ahead")
            else "mdi:brightness-6"
        )

    def _hdr_target_is_active(self) -> bool:
        """Return whether the selected output mode uses the HDR target peak."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {}) if isinstance(status, dict) else {}
        mode = _numeric(params.get("out_hdr")) if isinstance(params, dict) else None
        # HDR10 output and SDR-gamma output with HDR10 signalling both use
        # target_nits_hdr. SDR and HDR passthrough do not.
        return mode in (1.0, 3.0)

    @property
    def available(self) -> bool:
        """Hide the HDR target control when the output mode does not use it."""
        if not super().available:
            return False
        return (
            self._parameter != "target_nits_hdr"
            or self._hdr_target_is_active()
        )

    @property
    def native_value(self) -> float | None:
        """Return the configured value, not the measured curve peak."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {})
        return _numeric(params.get(self._parameter))

    def _limits(self) -> tuple[float, float]:
        """Return validated device limits, falling back safely when malformed."""
        status = self.coordinator.data.get("status", {})
        limits = status.get("limits", {})
        setting = limits.get(self._parameter) if isinstance(limits, dict) else None
        return _validated_limits(
            setting, self._fallback_min, self._fallback_max
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the device default separately from the current setting."""
        status = self.coordinator.data.get("status", {})
        defaults = status.get("defaults", {})
        limits = status.get("limits", {})
        return {
            "device_default": (
                defaults.get(self._parameter) if isinstance(defaults, dict) else None
            ),
            "device_limits": (
                limits.get(self._parameter) if isinstance(limits, dict) else None
            ),
            "zero_semantics": (
                "Not documented; zero is the API default but is below the reported "
                "minimum."
                if self._parameter == "target_nits_hdr"
                and isinstance(defaults, dict)
                and defaults.get(self._parameter) == 0
                else None
            ),
        }

    @property
    def native_min_value(self) -> float:
        return self._limits()[0]

    @property
    def native_max_value(self) -> float:
        return self._limits()[1]

    async def async_set_native_value(self, value: float) -> None:
        """Write the parameter and immediately confirm it from device status."""
        if self._parameter == "target_nits_hdr" and not self._hdr_target_is_active():
            raise HomeAssistantError(
                "HDR target nits can only be changed when output mode is HDR10 "
                "or SDR gamma with HDR10 signalling"
            )
        numeric = float(value)
        if not self.native_min_value <= numeric <= self.native_max_value:
            unit = self.native_unit_of_measurement or ""
            raise HomeAssistantError(
                f"{self.name} must be between {self.native_min_value:g} "
                f"and {self.native_max_value:g}{f' {unit}' if unit else ''}"
            )
        if not numeric.is_integer():
            raise HomeAssistantError(f"{self.name} must use whole-number increments")
        try:
            await self.coordinator.api.set_params({self._parameter: int(numeric)})
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update or confirm {self.name}: {err}"
            ) from err


class TesseractPictureNumber(TesseractVPEntity, NumberEntity):
    """UC-parity picture adjustment backed by /api/status and /api/params."""
    _availability_endpoints = ("status",)

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.SLIDER
    _attr_icon = "mdi:tune-vertical"

    def __init__(self, coordinator, entry_id, control, spec):
        super().__init__(coordinator, entry_id, control)
        self._control = control
        self._spec = spec
        self._attr_name = spec["name"]
        self._attr_native_step = spec["step"]
        self._attr_native_min_value = spec["min"]
        self._attr_native_max_value = spec["max"]

    def _api_to_display(self, value):
        return round(
            (value - self._spec["offset"]) * self._spec["scale"],
            self._spec["decimals"],
        )

    def _api_bounds(self):
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {}) if isinstance(status, dict) else {}
        limits = status.get("limits", {}) if isinstance(status, dict) else {}
        value = params.get(self._spec["api_key"]) if isinstance(params, dict) else None
        bounds = limits.get(self._spec["api_key"]) if isinstance(limits, dict) else None
        return value, bounds

    @property
    def native_value(self):
        value, _ = self._api_bounds()
        numeric = _numeric(value)
        return self._api_to_display(numeric) if numeric is not None else None

    def _display_limits(self) -> tuple[float, float]:
        """Validate API-space bounds before converting them to display space."""
        _, bounds = self._api_bounds()
        api_endpoints = (
            self._spec["min"] / self._spec["scale"] + self._spec["offset"],
            self._spec["max"] / self._spec["scale"] + self._spec["offset"],
        )
        fallback_min, fallback_max = min(api_endpoints), max(api_endpoints)
        api_min, api_max = _validated_limits(
            bounds, fallback_min, fallback_max
        )
        display_endpoints = (
            self._api_to_display(api_min),
            self._api_to_display(api_max),
        )
        return min(display_endpoints), max(display_endpoints)

    @property
    def native_min_value(self):
        return self._display_limits()[0]

    @property
    def native_max_value(self):
        return self._display_limits()[1]

    async def async_set_native_value(self, value):
        numeric = float(value)
        minimum = self.native_min_value
        maximum = self.native_max_value
        if (
            not math.isfinite(numeric)
            or not minimum <= numeric <= maximum
        ):
            raise HomeAssistantError(
                f"{self.name} must be between {minimum:g} and {maximum:g}"
            )

        step = self._spec["step"]
        step_position = (numeric - minimum) / step
        if not math.isclose(
            step_position, round(step_position), rel_tol=1e-9, abs_tol=1e-9
        ):
            raise HomeAssistantError(
                f"{self.name} must use increments of {step:g} "
                f"starting at {minimum:g}"
            )

        api_value = numeric / self._spec["scale"] + self._spec["offset"]
        try:
            await self.coordinator.api.set_params({self._spec["api_key"]: api_value})
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update or confirm {self.name}: {err}"
            ) from err
