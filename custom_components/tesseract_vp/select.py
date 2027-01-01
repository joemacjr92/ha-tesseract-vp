"""Source-profile assignment selectors for Tesseract VP."""
from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TesseractVPError
from .entity import TesseractVPEntity

NO_PRESET = "No preset"
PROFILE_KINDS = (
    ("game", "Game Profile"),
    ("hdmi", "HDMI Profile"),
    ("film", "Film Profile"),
    ("video", "Video Profile"),
    ("sdr", "SDR Profile"),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one selector for each source kind."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities(
        TesseractSourceProfileSelect(coordinator, entry.entry_id, *profile)
        for profile in PROFILE_KINDS
    )


class TesseractSourceProfileSelect(TesseractVPEntity, SelectEntity):
    """Select which saved preset is assigned to a source kind."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:movie-cog"

    def __init__(self, coordinator, entry_id, kind: str, name: str) -> None:
        super().__init__(coordinator, entry_id, f"{kind}_profile")
        self._kind = kind
        self._attr_name = name

    def _mapping(self) -> dict[str, Any] | None:
        payload = self.coordinator.data.get("profiles")
        mapping = payload.get("map") if isinstance(payload, dict) else None
        return mapping if isinstance(mapping, dict) else None

    @property
    def options(self) -> list[str]:
        """List the current saved presets, retaining any mapped legacy name."""
        payload = self.coordinator.data.get("presets", {})
        entries = payload.get("presets", []) if isinstance(payload, dict) else []
        names = [
            item["name"]
            for item in entries
            if isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and item["name"]
            and item["name"] != NO_PRESET
        ]
        mapping = self._mapping()
        current = mapping.get(self._kind) if mapping is not None else None
        if isinstance(current, str) and current and current not in names:
            names.append(current)
        return [NO_PRESET, *names]

    @property
    def current_option(self) -> str | None:
        """Return the mapped preset, or None until profile data is available."""
        mapping = self._mapping()
        if mapping is None or self._kind not in mapping:
            return None
        current = mapping[self._kind]
        return current if isinstance(current, str) and current else NO_PRESET

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose which source kind is currently active on the device."""
        payload = self.coordinator.data.get("profiles", {})
        return {
            "source_kind": self._kind,
            "currently_active_source_kind": (
                payload.get("kind") if isinstance(payload, dict) else None
            ),
        }

    async def async_select_option(self, option: str) -> None:
        """Assign or clear the selected source profile."""
        preset = "" if option == NO_PRESET else option
        try:
            await self.coordinator.api.set_profile(self._kind, preset)
            await self.coordinator.async_refresh_profiles()
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update the {self._kind} source profile: {err}"
            ) from err
