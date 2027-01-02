"""Playback state binary sensors."""
from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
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
        key="playing",
        name="Playback Playing",
        state_key="playing",
        icon="mdi:play-circle"
    ),
    TesseractBinarySensorDescription(
        key="paused",
        name="Playback Paused",
        state_key="paused",
        icon="mdi:pause-circle"
    ),
    TesseractBinarySensorDescription(
        key="watching",
        name="Playback Watching",
        state_key="watching",
        icon="mdi:movie-open"
    ),
    TesseractBinarySensorDescription(
        key="allm",
        name="Input ALLM",
        state_key="allm",
        icon="mdi:gamepad-variant",
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    TesseractBinarySensorDescription(
        key="dtm",
        name="Tone Mapping Active",
        state_key="dtm",
        icon="mdi:brightness-6",
        entity_category=EntityCategory.DIAGNOSTIC,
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
        [
            *(
                TesseractVPBinarySensor(coordinator, entry.entry_id, description)
                for description in BINARY_SENSORS
            ),
            TesseractVPProblemSensor(coordinator, entry.entry_id),
            TesseractDTMHeldBinarySensor(coordinator, entry.entry_id),
        ]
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



class TesseractDTMHeldBinarySensor(TesseractVPEntity, BinarySensorEntity):
    """Report whether the DTM processor is holding its current scene state."""
    _availability_endpoints = ("status",)

    _attr_name = "Tone Mapping DTM Held"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:pause-circle"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "dtm_held")

    @property
    def is_on(self):
        status = self.coordinator.data.get("status", {})
        dtm = status.get("dtm", {}) if isinstance(status, dict) else {}
        return api_bool(dtm.get("held"))


class TesseractVPProblemSensor(TesseractVPEntity, BinarySensorEntity):
    """Report active problems from the Tesseract VP health endpoint."""
    _availability_endpoints = ("health",)

    _attr_name = "Device Health Problem"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_entity_registry_enabled_default = True

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "device_problem")

    @property
    def is_on(self):
        health = self.coordinator.data.get("health")
        if not isinstance(health, dict):
            return None

        problems = health.get("problems")
        if not isinstance(problems, list):
            return None

        return bool(problems)

    @property
    def extra_state_attributes(self):
        return {
            "problems": self.coordinator.data.get("health", {}).get("problems", [])
        }
