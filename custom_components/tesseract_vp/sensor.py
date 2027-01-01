"""Playback and input/output signal sensors."""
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

SIGNAL_SENSORS = (
    ("input_resolution", "Input resolution", "input", "resolution", None),
    ("input_frame_rate", "Input frame rate", "input", "fps", "fps"),
    ("input_codec", "Input codec", "input", "codec", None),
    ("input_hdr_format", "Input HDR format", "input", "hdr", None),
    ("input_colour", "Input colour", "input", "colour", None),
    ("input_gamut", "Input gamut", "input", "gamut", None),
    ("hdmi_output_mode", "HDMI output mode", "output", "mode", None),
    ("output_format", "Output format", "output", "format", None),
    ("output_signal", "Output signal", "output", "signal", None),
    ("output_colour", "Output colour", "output", "colour", None),
    ("output_gamut", "Output gamut", "output", "gamut", None),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tesseract VP sensors."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    entities = [
        TesseractVPSensor(coordinator, entry.entry_id, description)
        for description in SENSORS
    ]
    entities.extend(
        TesseractSignalSensor(coordinator, entry.entry_id, *description)
        for description in SIGNAL_SENSORS
    )
    async_add_entities(entities)


class TesseractVPSensor(TesseractVPEntity, SensorEntity):
    """A sensor backed by the current event state."""

    entity_description: TesseractSensorDescription

    def __init__(self, coordinator, entry_id, description):
        super().__init__(coordinator, entry_id, description.key)
        self.entity_description = description

    @property
    def native_value(self):
        return self.coordinator.data["state"].get(self.entity_description.state_key)


class TesseractSignalSensor(TesseractVPEntity, SensorEntity):
    """A sensor backed by the independently refreshed /api/info snapshot."""

    def __init__(
        self, coordinator, entry_id, key, name, section_name, state_key, unit
    ):
        super().__init__(coordinator, entry_id, key)
        self._attr_name = name
        self._section_name = section_name
        self._state_key = state_key
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self):
        signal = self.coordinator.data.get("signal")
        section = getattr(signal, self._section_name, None) if signal else None
        if section is None:
            return None
        if self._state_key == "resolution":
            width = section.width
            height = section.height
            return (
                f"{width}x{height}"
                if width is not None and height is not None
                else None
            )
        return getattr(section, self._state_key, None)
