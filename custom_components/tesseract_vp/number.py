"""Configurable target-nits controls for Tesseract VP."""
from __future__ import annotations

from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TesseractVPError
from .entity import TesseractVPEntity

TARGET_NITS = (
    ("sdr_target_nits", "SDR Target Nits", "target_nits"),
    ("hdr_target_nits", "HDR Target Nits", "target_nits_hdr"),
)
DEFAULT_MIN_NITS = 20.0
DEFAULT_MAX_NITS = 10000.0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up target-nits number entities."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities(
        TesseractTargetNitsNumber(coordinator, entry.entry_id, *description)
        for description in TARGET_NITS
    )


def _numeric(value: Any) -> float | None:
    """Return a numeric value while excluding booleans and malformed values."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


class TesseractTargetNitsNumber(TesseractVPEntity, NumberEntity):
    """A live target-nits setting read back from /api/status."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_native_unit_of_measurement = "nits"
    _attr_native_step = 1.0
    _attr_mode = NumberMode.BOX
    _attr_icon = "mdi:brightness-6"

    def __init__(self, coordinator, entry_id, unique_key, name, parameter):
        super().__init__(coordinator, entry_id, unique_key)
        self._attr_name = name
        self._parameter = parameter

    @property
    def native_value(self) -> float | None:
        """Return the configured value, not the measured curve peak."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {})
        return _numeric(params.get(self._parameter))

    def _limit(self, bound: str, fallback: float) -> float:
        """Use the device-reported limit when available."""
        status = self.coordinator.data.get("status", {})
        limits = status.get("limits", {})
        setting = limits.get(self._parameter) if isinstance(limits, dict) else None
        if isinstance(setting, dict):
            value = _numeric(setting.get(bound))
            if value is not None:
                return value
        if isinstance(setting, (list, tuple)) and len(setting) >= 2:
            index = 0 if bound == "min" else 1
            value = _numeric(setting[index])
            if value is not None:
                return value
        return fallback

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
        return self._limit("min", DEFAULT_MIN_NITS)

    @property
    def native_max_value(self) -> float:
        return self._limit("max", DEFAULT_MAX_NITS)

    async def async_set_native_value(self, value: float) -> None:
        """Write the parameter and immediately confirm it from device status."""
        numeric = float(value)
        if not self.native_min_value <= numeric <= self.native_max_value:
            raise HomeAssistantError(
                f"{self.name} must be between {self.native_min_value:g} "
                f"and {self.native_max_value:g} nits"
            )
        if not numeric.is_integer():
            raise HomeAssistantError(f"{self.name} must use whole-nit increments")
        try:
            await self.coordinator.api.set_params({self._parameter: int(numeric)})
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update or confirm {self.name}: {err}"
            ) from err
