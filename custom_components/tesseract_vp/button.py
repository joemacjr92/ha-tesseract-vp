"""DTM preset recall buttons for Tesseract VP."""
from __future__ import annotations

import logging
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TesseractVPError
from .entity import TesseractVPEntity

_LOGGER = logging.getLogger(__name__)
DTM_SLOTS = (1, 2, 3)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one recall button for each DTM preset slot."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities(
        TesseractDtmPresetButton(coordinator, entry.entry_id, slot)
        for slot in DTM_SLOTS
    )


class TesseractDtmPresetButton(TesseractVPEntity, ButtonEntity):
    """Recall a DTM-only preset without implying active-slot readback."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:play-box"

    def __init__(self, coordinator, entry_id, slot: int) -> None:
        super().__init__(coordinator, entry_id, f"recall_dtm_preset_{slot}")
        self._slot = slot
        self._attr_name = f"Recall DTM Preset {slot}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the current saved name for this slot, if available."""
        payload = self.coordinator.data.get("dtm_presets", {})
        slots = payload.get("slots", []) if isinstance(payload, dict) else []
        name = next(
            (
                item.get("name")
                for item in slots
                if isinstance(item, dict) and item.get("slot") == self._slot
            ),
            None,
        )
        return {"slot": self._slot, "preset_name": name}

    async def async_press(self) -> None:
        """Load the selected slot and refresh read-only status."""
        try:
            await self.coordinator.api.load_dtm_preset(self._slot)
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to recall DTM preset slot {self._slot}: {err}"
            ) from err

        try:
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            # The recall succeeded; retain the last status and let normal polling
            # retry the readback without reporting the preset action as failed.
            _LOGGER.warning(
                "DTM preset slot %s loaded, but status readback failed: %s",
                self._slot,
                err,
            )
            self.coordinator._last_status = None
