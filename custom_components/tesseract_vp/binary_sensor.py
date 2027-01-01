"""Playback state binary sensors."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import TesseractVPEntity
from .helpers import api_bool


@dataclass(frozen=True, kw_only=True)
class TesseractBinarySensorDescription(BinarySensorEntityDescription):
    """Describe an event-backed binary sensor."""

    state_key: str


BINARY_SENSORS = (
    TesseractBinarySensorDescription(
        key="playing", name="Playing", state_key="playing", icon="mdi:play-circle"
    ),
    TesseractBinarySensorDescription(
        key="paused", name="Paused", state_key="paused", icon="mdi:pause-circle"
    ),
    TesseractBinarySensorDescription(
        key="watching", name="Watching", state_key="watching", icon="mdi:movie-open"
    ),
    TesseractBinarySensorDescription(
        key="allm", name="ALLM", state_key="allm", icon="mdi:gamepad-variant"
    ),
    TesseractBinarySensorDescription(
        key="dtm",
        name="Dynamic tone mapping",
        state_key="dtm",
        icon="mdi:brightness-6",
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up binary sensors."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities(
        TesseractVPBinarySensor(coordinator, entry.entry_id, description)
        for description in BINARY_SENSORS
    )


class TesseractVPBinarySensor(TesseractVPEntity, BinarySensorEntity):
    """A binary sensor backed by event state."""

    entity_description: TesseractBinarySensorDescription

    def __init__(self, coordinator, entry_id, description):
        super().__init__(coordinator, entry_id, description.key)
        self.entity_description = description

    @property
    def is_on(self):
        return api_bool(
            self.coordinator.data["state"].get(self.entity_description.state_key)
        )
