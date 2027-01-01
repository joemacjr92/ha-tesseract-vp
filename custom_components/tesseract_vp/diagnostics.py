"""Diagnostics support for Tesseract VP."""
from __future__ import annotations

from dataclasses import asdict

from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers.redact import async_redact_data

from . import TesseractVPConfigEntry

TO_REDACT = {CONF_HOST, "file"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> dict:
    """Return useful diagnostics while redacting local and media file paths."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    coordinator_data = dict(coordinator.data)
    signal = coordinator_data.get("signal")
    if signal is not None:
        # Convert typed dataclasses to dictionaries so nested API fields can be
        # passed through Home Assistant's recursive diagnostics redactor.
        coordinator_data["signal"] = asdict(signal)

    return {
        "entry": async_redact_data(
            {
                "title": entry.title,
                "host": entry.data.get(CONF_HOST),
                "port": entry.data.get("port"),
            },
            TO_REDACT,
        ),
        "coordinator": async_redact_data(coordinator_data, TO_REDACT),
        "last_event_id": coordinator._last_event_id,
    }
