"""Playback and signal sensors."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import TesseractVPEntity


@dataclass(frozen=True, kw_only=True)
class TesseractSensorDescription(SensorEntityDescription):
    """Describe an event-backed sensor."""

    state_key: str


SENSORS = (
    TesseractSensorDescription(
        key="source", name="Source", state_key="source", icon="mdi:video-input-hdmi"
    ),
    TesseractSensorDescription(
        key="hdr_format", name="HDR format", state_key="hdr", icon="mdi:hdr"
    ),
    TesseractSensorDescription(
        key="output_mode", name="Output mode", state_key="output", icon="mdi:video"
    ),
    TesseractSensorDescription(
        key="aspect_ratio",
        name="Aspect ratio",
        state_key="aspect",
        icon="mdi:aspect-ratio",
    ),
    TesseractSensorDescription(
        key="source_resolution",
        name="Source resolution",
        state_key="res",
        icon="mdi:monitor",
    ),
    TesseractSensorDescription(
        key="frame_rate", name="Frame rate", state_key="fps", icon="mdi:film"
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tesseract VP sensors."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities(
        TesseractVPSensor(coordinator, entry.entry_id, description)
        for description in SENSORS
    )


class TesseractVPSensor(TesseractVPEntity, SensorEntity):
    """A sensor backed by the current event state."""

    entity_description: TesseractSensorDescription

    def __init__(self, coordinator, entry_id, description):
        super().__init__(coordinator, entry_id, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.coordinator.data["state"].get(self.entity_description.state_key)
