"""DTM preset recall and saved-scene buttons for Tesseract VP."""
from __future__ import annotations

import asyncio
import hashlib
import logging
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TesseractVPError
from .entity import TesseractVPEntity

_LOGGER = logging.getLogger(__name__)
DTM_SLOTS = (1, 2, 3)


def _saved_scene_names(payload: Any) -> tuple[str, ...] | None:
    """Return a validated saved-scene inventory, or None for unsafe data."""
    if (
        not isinstance(payload, dict)
        or type(payload.get("saved")) is not bool
        or not isinstance(payload.get("scenes"), list)
    ):
        return None
    if not payload["saved"]:
        return ()

    names: list[str] = []
    for scene in payload["scenes"]:
        if not isinstance(scene, dict):
            return None
        name = scene.get("name")
        if not isinstance(name, str) or not name.strip():
            return None
        normalized = name.strip()
        if normalized not in names:
            names.append(normalized)
    return tuple(names)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up fixed buttons and dynamically reconcile saved-scene buttons."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    entities = [
        TesseractAspectShapeButton(
            coordinator, entry.entry_id, "follow", "Playback Aspect Follow"
        ),
        TesseractAspectShapeButton(
            coordinator, entry.entry_id, "lock", "Playback Aspect Lock"
        ),
        TesseractAspectShapeButton(
            coordinator, entry.entry_id, "toggle", "Playback Aspect Toggle Lock"
        ),
        *[
            TesseractNativeButton(coordinator, entry.entry_id, *item)
            for item in NATIVE_BUTTONS
        ],
    ]
    entities.extend(
        TesseractDtmPresetButton(coordinator, entry.entry_id, slot)
        for slot in DTM_SLOTS
    )

    initial_names = _saved_scene_names(coordinator.data.get("scenes"))
    scene_entities = {
        name: TesseractSceneButton(coordinator, entry.entry_id, name)
        for name in (initial_names or ())
    }
    async_add_entities([*entities, *scene_entities.values()])

    reconcile_lock = asyncio.Lock()

    async def _async_reconcile_scenes() -> None:
        """Add new scene buttons and remove only obsolete scene entities."""
        async with reconcile_lock:
            names = _saved_scene_names(
                (coordinator.data or {}).get("scenes")
            )
            if names is None:
                _LOGGER.warning(
                    "Ignoring invalid Tesseract VP scene inventory for %s; "
                    "existing scene buttons are retained",
                    entry.entry_id,
                )
                return

            desired_names = set(names)
            additions = [
                TesseractSceneButton(coordinator, entry.entry_id, name)
                for name in names
                if name not in scene_entities
            ]
            for entity in additions:
                scene_entities[entity._scene_name] = entity
            if additions:
                async_add_entities(additions)

            for name in tuple(scene_entities):
                if name in desired_names:
                    continue
                entity = scene_entities.pop(name)
                registry = er.async_get(hass)
                if registry.async_get(entity.entity_id) is not None:
                    registry.async_remove(entity.entity_id)
                await entity.async_remove(force_remove=True)

    def _schedule_scene_reconciliation() -> None:
        """Reconcile after the coordinator publishes a new scene snapshot."""
        hass.async_create_task(_async_reconcile_scenes())

    entry.async_on_unload(
        coordinator.async_add_listener(_schedule_scene_reconciliation)
    )


class TesseractDtmPresetButton(TesseractVPEntity, ButtonEntity):
    """Recall a DTM-only preset without implying active-slot readback."""

    _attr_icon = "mdi:play-box"

    def __init__(self, coordinator, entry_id, slot: int) -> None:
        super().__init__(coordinator, entry_id, f"recall_dtm_preset_{slot}")
        self._slot = slot
        self._attr_name = f"Tone Mapping Recall DTM Preset {slot}"

    @property
    def suggested_object_id(self) -> str:
        """Keep the entity ID slot-based while the display name is dynamic."""
        return f"recall_dtm_preset_{self._slot}"

    def _preset_name(self) -> str | None:
        """Return this slot's saved name from the latest API snapshot."""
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
        return name.strip() if isinstance(name, str) and name.strip() else None

    @property
    def name(self) -> str:
        """Use the actual saved DTM preset name in Home Assistant's button label."""
        preset_name = self._preset_name()
        if preset_name is None:
            return f"Tone Mapping Recall DTM Preset {self._slot}"
        return f"Tone Mapping Recall DTM Preset {self._slot}: {preset_name}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the slot and saved name without implying active-slot readback."""
        return {"slot": self._slot, "preset_name": self._preset_name()}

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



class TesseractSceneButton(TesseractVPEntity, ButtonEntity):
    """Run one saved Tesseract scene."""

    _attr_icon = "mdi:movie-play"

    def __init__(self, coordinator, entry_id, scene_name: str) -> None:
        """Create a stable button for the scene name."""
        key = hashlib.sha1(scene_name.encode("utf-8")).hexdigest()[:12]
        super().__init__(coordinator, entry_id, f"run_scene_{key}")
        self._scene_name = scene_name
        self._attr_name = f"Scenes Run Scene: {scene_name}"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose the scene name and clarify the button's action-only behavior."""
        return {"scene_name": self._scene_name, "action_only": True}

    async def async_press(self) -> None:
        """Run the selected saved scene."""
        try:
            await self.coordinator.api.run_scene(self._scene_name)
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to run scene {self._scene_name}: {err}"
            ) from err


NATIVE_BUTTONS = (
    ("osd", "Navigation OSD", "osd"),
    ("nav_up", "Navigation Up", "up"),
    ("nav_down", "Navigation Down", "down"),
    ("nav_left", "Navigation Left", "left"),
    ("nav_right", "Navigation Right", "right"),
    ("nav_select", "Navigation Select", "select"),
    ("nav_back", "Navigation Back", "back"),
)
NAVIGATION_CODES = {
    "up": 19,
    "down": 20,
    "left": 21,
    "right": 22,
    "select": 23,
    "back": 4,
}


class TesseractNativeButton(TesseractVPEntity, ButtonEntity):
    """Momentary OSD toggle or Android navigation command."""


    def __init__(self, coordinator, entry_id, unique_id, name, action):
        super().__init__(coordinator, entry_id, unique_id)
        self._attr_name = name
        self._action = action
        self._attr_icon = "mdi:menu" if action == "osd" else "mdi:remote"

    async def async_press(self):
        try:
            if self._action == "osd":
                status = await self.coordinator.api.get_status(lite=True)
                visible = status.get("osd")
                if isinstance(visible, bool) or visible not in (0, 1):
                    raise HomeAssistantError(
                        "Cannot toggle OSD: device visibility is unknown"
                    )
                await self.coordinator.api.set_osd(visible == 0)
                await self.coordinator.async_refresh_status()
            else:
                await self.coordinator.api.send_key(NAVIGATION_CODES[self._action])
        except TesseractVPError as err:
            raise HomeAssistantError(f"Unable to execute {self.name}: {err}") from err



class TesseractAspectShapeButton(TesseractVPEntity, ButtonEntity):
    """Apply one of the documented mixed-film aspect shape actions."""

    _attr_icon = "mdi:crop"

    def __init__(self, coordinator, entry_id, action: str, name: str) -> None:
        super().__init__(coordinator, entry_id, f"playback_aspect_{action}")
        self._action = action
        self._attr_name = name

    async def async_press(self) -> None:
        """Apply the requested shape action and refresh read-only status."""
        try:
            await self.coordinator.api.set_aspect_shape(self._action)
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to execute {self.name}: {err}"
            ) from err
        try:
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            _LOGGER.warning(
                "%s succeeded, but aspect status readback failed: %s",
                self.name,
                err,
            )
            self.coordinator._last_status = None
