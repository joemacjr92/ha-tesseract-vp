"""Tesseract VP HDMI input switch."""
from __future__ import annotations

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TesseractVPError
from .entity import TesseractVPEntity
from .helpers import api_bool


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
    _availability_endpoints = ("hdmi",)

    _attr_name = "Input HDMI Video Layer"
    _attr_icon = "mdi:video-input-hdmi"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "hdmi_input")

    @property
    def is_on(self):
        return api_bool(self.coordinator.data.get("hdmi", {}).get("on"))

    async def async_turn_on(self, **kwargs):
        try:
            await self.coordinator.api.set_hdmi(True)
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to enable HDMI input video layer: {err}"
            ) from err
        await self.coordinator.async_refresh_action_state(refresh_hdmi=True)

    async def async_turn_off(self, **kwargs):
        try:
            await self.coordinator.api.set_hdmi(False)
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to disable HDMI input video layer: {err}"
            ) from err
        await self.coordinator.async_refresh_action_state(refresh_hdmi=True)
