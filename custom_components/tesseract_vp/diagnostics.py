"""Diagnostics support for Tesseract VP."""
from __future__ import annotations

from homeassistant.core import HomeAssistant

from . import TesseractVPConfigEntry


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> dict:
    """Return device diagnostics without exposing credentials."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    return {
        "entry": {
            "title": entry.title,
            "host": entry.data.get("host"),
            "port": entry.data.get("port"),
        },
        "coordinator": coordinator.data,
        "last_event_id": coordinator._last_event_id,
    }
