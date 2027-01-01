"""Tesseract VP HDMI input switch."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import TesseractVPEntity


def _api_bool(value):
    """Parse Tesseract's 0/1 and yes/no style values."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in ("1", "yes", "on", "true")
    return None


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the HDMI input switch."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities([TesseractHDMISwitch(coordinator, entry.entry_id)])


class TesseractHDMISwitch(TesseractVPEntity, SwitchEntity):
    """Turn the Tesseract HDMI input video layer on or off."""

    _attr_name = "HDMI input"
    _attr_icon = "mdi:video-input-hdmi"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "hdmi_input")

    @property
    def is_on(self):
        return _api_bool(self.coordinator.data.get("hdmi", {}).get("on"))

    async def async_turn_on(self, **kwargs):
        await self.coordinator.api.set_hdmi(True)
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs):
        await self.coordinator.api.set_hdmi(False)
        await self.coordinator.async_request_refresh()
