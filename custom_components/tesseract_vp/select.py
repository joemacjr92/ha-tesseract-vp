"""Source-profile assignment selectors for Tesseract VP."""
from __future__ import annotations

import math
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .api import TesseractVPError
from .entity import TesseractVPEntity


def _matches_api_value(value: Any, expected: int | float) -> bool:
    """Compare an API scalar with a supported numeric choice safely."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return value == expected
    except OverflowError:
        return False


def _matches_aspect_ratio(value: Any, expected: float) -> bool:
    """Return whether a numeric API value matches a supported aspect ratio."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        numeric = float(value)
    except (OverflowError, ValueError):
        return False
    return math.isfinite(numeric) and abs(numeric - expected) <= 1e-6


def _unsupported_scalar(value: Any, supported: bool) -> dict[str, Any]:
    """Expose an unsupported scalar value without publishing malformed payloads."""
    if supported or isinstance(value, bool) or value is None:
        return {}
    if isinstance(value, str):
        return {"unsupported_value": value}
    if isinstance(value, int):
        return {"unsupported_value": value}
    if isinstance(value, float) and math.isfinite(value):
        return {"unsupported_value": value}
    return {}


NO_PRESET = "No preset"
PROFILE_KINDS = (
    ("game", "Profiles Game Profile"),
    ("hdmi", "Profiles HDMI Profile"),
    ("film", "Profiles Film Profile"),
    ("video", "Profiles Video Profile"),
    ("sdr", "Profiles SDR Profile"),
)

# Only options explicitly defined by the installed API reference are exposed.
OUTPUT_CONTROLS = (
    (
        "output_hdr_mode",
        "out_hdr",
        ((0, "SDR"), (1, "HDR10"), (2, "HDR passthrough"),
         (3, "SDR gamma with HDR10 flag")),
    ),
    (
        "output_frame_rate",
        "out_rate",
        ((0, "Application default"), (1, "Match film")),
    ),
    (
        "hdmi_input_range",
        "hdmi_range",
        ((0, "Auto"), (1, "Limited"), (2, "Full")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up one selector for each source kind."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    async_add_entities(
        [
            *(
                TesseractSourceProfileSelect(coordinator, entry.entry_id, *profile)
                for profile in PROFILE_KINDS
            ),
            *(
                TesseractOutputSelect(coordinator, entry.entry_id, *control)
                for control in OUTPUT_CONTROLS
            ),
            TesseractAspectRatioSelect(coordinator, entry.entry_id),
            TesseractMixedFilmSelect(
                coordinator,
                entry.entry_id,
                "mixed",
                "Playback Mixed Film Handling",
                ((0, "Follow"), (1, "Settle Down"), (2, "Lock")),
            ),
            TesseractMixedFilmSelect(
                coordinator,
                entry.entry_id,
                "mixed_keep",
                "Playback Mixed Film Keep Preference",
                ((0, "Widest"), (1, "Tallest"), (2, "Longest Shown")),
            ),
        ]
    )


class TesseractSourceProfileSelect(TesseractVPEntity, SelectEntity):
    """Select which saved preset is assigned to a source kind."""
    _availability_endpoints = ("profiles", "presets")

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
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update the {self._kind} source profile: {err}"
            ) from err
        await self.coordinator.async_refresh_action_state(refresh_profiles=True)



class TesseractOutputSelect(TesseractVPEntity, SelectEntity):
    """Select a documented Tesseract output configuration option."""
    _availability_endpoints = ("status",)

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(
        self, coordinator, entry_id, unique_key, parameter, choices
    ) -> None:
        super().__init__(coordinator, entry_id, unique_key)
        self._attr_translation_key = unique_key
        self._attr_icon = (
            "mdi:high-definition"
            if parameter == "out_hdr"
            else "mdi:film"
            if parameter == "out_rate"
            else "mdi:video-range"
        )
        self._parameter = parameter
        self._choices = choices

    @property
    def options(self) -> list[str]:
        """Return only options documented for this API parameter."""
        return [label for _, label in self._choices]

    @property
    def current_option(self) -> str | None:
        """Return the option matching the latest device-reported value."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {})
        value = params.get(self._parameter) if isinstance(params, dict) else None
        if isinstance(value, bool):
            return None
        for api_value, label in self._choices:
            if _matches_api_value(value, api_value):
                return label
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose a safe scalar when the device reports an undocumented value."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {})
        value = params.get(self._parameter) if isinstance(params, dict) else None
        supported = any(
            _matches_api_value(value, api_value)
            for api_value, _ in self._choices
        )
        return _unsupported_scalar(value, supported)

    async def async_select_option(self, option: str) -> None:
        """Write the selected API value, then refresh from device readback."""
        values = {label: api_value for api_value, label in self._choices}
        if option not in values:
            raise HomeAssistantError(f"Unsupported option for {self.name}: {option}")
        try:
            await self.coordinator.api.set_params(
                {self._parameter: values[option]}
            )
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update or confirm {self.name}: {err}"
            ) from err



ASPECT_RATIO_OPTIONS = ("Auto", "1.78", "1.85", "2.00", "2.20", "2.39", "2.76")
ASPECT_RATIO_VALUES = {
    "Auto": 0.0, "1.78": 1.78, "1.85": 1.85, "2.00": 2.0,
    "2.20": 2.2, "2.39": 2.39, "2.76": 2.76,
}


class TesseractAspectRatioSelect(TesseractVPEntity, SelectEntity):
    """Select the fixed aspect-ratio override supported by the API."""
    _availability_endpoints = ("status",)

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:aspect-ratio"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "aspect_ratio_override")
        self._attr_name = "Picture Aspect Ratio Override"

    @property
    def options(self):
        return list(ASPECT_RATIO_OPTIONS)

    @property
    def current_option(self):
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {}) if isinstance(status, dict) else {}
        value = params.get("aspect_force") if isinstance(params, dict) else None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return None
        for label, api_value in ASPECT_RATIO_VALUES.items():
            if _matches_aspect_ratio(value, api_value):
                return label
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose an unsupported finite scalar aspect override for diagnostics."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {}) if isinstance(status, dict) else {}
        value = params.get("aspect_force") if isinstance(params, dict) else None
        supported = any(
            _matches_aspect_ratio(value, api_value)
            for api_value in ASPECT_RATIO_VALUES.values()
        )
        return _unsupported_scalar(value, supported)

    async def async_select_option(self, option):
        if option not in ASPECT_RATIO_VALUES:
            raise HomeAssistantError(f"Unsupported aspect ratio: {option}")
        try:
            await self.coordinator.api.set_params(
                {"aspect_force": ASPECT_RATIO_VALUES[option]}
            )
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update or confirm aspect ratio: {err}"
            ) from err



class TesseractMixedFilmSelect(TesseractVPEntity, SelectEntity):
    """Select a documented mixed-film aspect handling preference."""
    _availability_endpoints = ("status",)

    _attr_entity_category = EntityCategory.CONFIG
    _attr_icon = "mdi:movie-filter"

    def __init__(self, coordinator, entry_id, parameter, name, choices) -> None:
        super().__init__(coordinator, entry_id, f"playback_{parameter}")
        self._parameter = parameter
        self._choices = choices
        self._attr_name = name

    @property
    def options(self) -> list[str]:
        """Return the documented mixed-film options."""
        return [label for _, label in self._choices]

    @property
    def current_option(self) -> str | None:
        """Read the current setting from the regular status snapshot."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {}) if isinstance(status, dict) else {}
        value = params.get(self._parameter) if isinstance(params, dict) else None
        if isinstance(value, bool):
            return None
        for api_value, label in self._choices:
            if _matches_api_value(value, api_value):
                return label
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose a safe scalar when the device reports an undocumented value."""
        status = self.coordinator.data.get("status", {})
        params = status.get("params", {}) if isinstance(status, dict) else {}
        value = params.get(self._parameter) if isinstance(params, dict) else None
        supported = any(
            _matches_api_value(value, api_value)
            for api_value, _ in self._choices
        )
        return _unsupported_scalar(value, supported)

    async def async_select_option(self, option: str) -> None:
        """Write the selected setting and confirm it through status readback."""
        values = {label: api_value for api_value, label in self._choices}
        if option not in values:
            raise HomeAssistantError(f"Unsupported option for {self.name}: {option}")
        try:
            await self.coordinator.api.set_params(
                {self._parameter: values[option]}
            )
            await self.coordinator.async_refresh_status()
        except TesseractVPError as err:
            raise HomeAssistantError(
                f"Unable to update or confirm {self.name}: {err}"
            ) from err
