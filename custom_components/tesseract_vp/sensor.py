"""Playback, signal, and processing sensors for Tesseract VP."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .entity import TesseractVPEntity


@dataclass(frozen=True, kw_only=True)
class TesseractSensorDescription(SensorEntityDescription):
    """Describe an event-backed sensor."""

    state_key: str


SENSORS = (
    TesseractSensorDescription(
        key="source",
        name="Playback Source",
        state_key="source",
        icon="mdi:video-input-hdmi"
    ),
    TesseractSensorDescription(
        key="hdr_format",
        name="Playback HDR Format",
        state_key="hdr",
        icon="mdi:hdr"
    ),
    TesseractSensorDescription(
        key="output_mode",
        name="Playback Output Mode",
        state_key="output",
        icon="mdi:video"
    ),
    TesseractSensorDescription(
        key="aspect_ratio",
        name="Playback Aspect Ratio",
        state_key="aspect",
        icon="mdi:aspect-ratio",
    ),
    TesseractSensorDescription(
        key="source_resolution",
        name="Playback Source Resolution",
        state_key="res",
        icon="mdi:monitor",
    ),
    TesseractSensorDescription(
        key="frame_rate", name="Playback Frame Rate", state_key="fps", icon="mdi:film"
    ),
)

# key, name, section, field, unit
SIGNAL_SENSORS = (
    ("input_resolution", "Input Resolution", "input", "resolution", None),
    ("input_frame_rate", "Input Frame Rate", "input", "fps", "fps"),
    ("input_codec", "Input Codec", "input", "codec", None),
    ("input_decoder", "Input Decoder", "input", "decoder", None),
    ("input_fel", "Input FEL", "input", "fel", None),
    ("input_processing", "Input Processing", "input", "process", None),
    ("input_hdr_format", "Input HDR Format", "input", "hdr", None),
    ("input_colour", "Input Colour", "input", "colour", None),
    ("input_gamut", "Input Gamut", "input", "gamut", None),
    ("hdmi_output_mode", "Output HDMI Mode", "output", "mode", None),
    ("output_format", "Output Format", "output", "format", None),
    ("output_signal", "Output Signal", "output", "signal", None),
    ("output_colour", "Output Colour", "output", "colour", None),
    ("output_gamut", "Output Gamut", "output", "gamut", None),
    ("output_refresh_rate", "Output Refresh Rate", "output", "hz", "Hz"),
    ("output_vic", "Output VIC", "output", "vic", None),
    ("output_tmds_clock", "Output TMDS Clock", "output", "tmds_mhz", "MHz"),
    ("output_trim", "Output Trim", "output", "trim", None),
    ("output_pq_sink", "Output PQ Sink", "output", "pq_sink", None),
    ("output_mapping", "Output Mapping", "output", "map", None),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tesseract VP sensors."""
    coordinator = hass.data["tesseract_vp"][entry.entry_id]
    entities: list[SensorEntity] = [
        TesseractVPSensor(coordinator, entry.entry_id, description)
        for description in SENSORS
    ]
    entities.extend(
        TesseractSignalSensor(coordinator, entry.entry_id, *description)
        for description in SIGNAL_SENSORS
    )
    entities.extend(
        [
            TesseractPictureDelaySensor(coordinator, entry.entry_id),
            TesseractAudioMatchSensor(coordinator, entry.entry_id),
            TesseractToneMappingPeakSensor(coordinator, entry.entry_id),
            TesseractDTMMetricSensor(
                coordinator,
                entry.entry_id,
                "raw_peak",
                "Tone Mapping Raw Peak",
                "raw_peak",
                "nits",
            ),
            TesseractDTMMetricSensor(
                coordinator,
                entry.entry_id,
                "average_highlights",
                "Tone Mapping Average Highlights",
                "avg_hl",
                None,
            ),
            TesseractDTMMetricSensor(
                coordinator,
                entry.entry_id,
                "scene_target",
                "Tone Mapping Scene Target",
                "scene_target",
                "nits",
            ),
            TesseractDTMMetricSensor(
                coordinator,
                entry.entry_id,
                "target_raw",
                "Tone Mapping Target Raw",
                "target_raw",
                "nits",
            ),
            TesseractDTMMetricSensor(
                coordinator,
                entry.entry_id,
                "cluster_peak",
                "Tone Mapping Cluster Peak",
                "cluster_peak",
                "nits",
            ),
            TesseractDTMReasonSensor(coordinator, entry.entry_id),
            TesseractSceneCutsSensor(coordinator, entry.entry_id),
            TesseractSceneStatusSensor(coordinator, entry.entry_id),
            TesseractBarsSensor(coordinator, entry.entry_id, "vertical"),
            TesseractBarsSensor(coordinator, entry.entry_id, "horizontal"),
            TesseractBlackFloorSensor(coordinator, entry.entry_id),
            TesseractPJLinkSensor(coordinator, entry.entry_id),
            TesseractEDIDSensor(coordinator, entry.entry_id),
        ]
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
    _availability_endpoints = ("info",)
    _attr_entity_category = EntityCategory.DIAGNOSTIC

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


def _number(value: Any) -> float | None:
    """Return a numeric API value, excluding booleans."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _dict(data: Any, key: str) -> dict[str, Any]:
    """Return a nested API object or an empty mapping."""
    value = data.get(key) if isinstance(data, dict) else None
    return value if isinstance(value, dict) else {}


def _milliseconds(value: Any) -> float | None:
    """Convert an API microsecond value to milliseconds."""
    number = _number(value)
    return round(number / 1000, 1) if number is not None else None


def _api_bool(value: Any) -> bool | None:
    """Parse boolean-like API values without treating arbitrary values as false."""
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in ("1", "true", "yes", "on"):
            return True
        if normalized in ("0", "false", "no", "off"):
            return False
    return None


def _edid_identity(value: Any) -> str | None:
    """Extract the monitor name (or vendor code) from an EDID hex block."""
    if not isinstance(value, str):
        return None
    try:
        raw = bytes.fromhex(value)
    except ValueError:
        return None
    if len(raw) < 128:
        return None

    for offset in range(54, min(len(raw), 126), 18):
        descriptor = raw[offset : offset + 18]
        if descriptor[:5] == b"\x00\x00\x00\xfc\x00":
            name = (
                descriptor[5:18]
                .decode("ascii", errors="ignore")
                .replace("\x00", "")
                .strip()
            )
            if name:
                return name

    manufacturer = int.from_bytes(raw[8:10], "big")
    vendor = "".join(
        chr(((manufacturer >> shift) & 0x1F) + 64)
        for shift in (10, 5, 0)
    )
    return vendor if all("A" <= char <= "Z" for char in vendor) else None


def _edid_length(data: dict[str, Any]) -> int | None:
    """Return generated EDID length without exposing its raw bytes."""
    raw = data.get("now")
    if isinstance(raw, str):
        try:
            parsed = bytes.fromhex(raw)
        except ValueError:
            parsed = b""
        if parsed:
            return len(parsed)
    length = data.get("len")
    if isinstance(length, int) and not isinstance(length, bool) and length >= 0:
        return length
    return None


class TesseractSceneStatusSensor(TesseractVPEntity, SensorEntity):
    """Read-only status for running scenes and the most recent scene run."""
    _availability_endpoints = ("scenes",)

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "Scenes Status"
    _attr_icon = "mdi:movie-check"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "scenes_status")

    def _scenes(self) -> dict[str, Any]:
        """Return the latest scenes snapshot."""
        return _dict(self.coordinator.data, "scenes")

    @property
    def native_value(self):
        scenes = self._scenes()
        if "running" not in scenes:
            return None
        running = scenes.get("running")
        if running is None:
            return "Idle"
        if isinstance(running, str):
            return "Running" if running.strip() else "Idle"
        return None

    @property
    def extra_state_attributes(self):
        scenes = self._scenes()
        running = scenes.get("running")
        last = _dict(scenes, "last")
        inventory = scenes.get("scenes")
        saved = scenes.get("saved")
        if type(saved) is not bool or not isinstance(inventory, list):
            saved_count = None
        elif not saved:
            saved_count = 0
        else:
            saved_count = sum(
                1
                for item in inventory
                if isinstance(item, dict)
                and isinstance(item.get("name"), str)
                and bool(item["name"].strip())
            )
        return {
            "running_scene": (
                running.strip()
                if isinstance(running, str) and running.strip()
                else None
            ),
            "last_run_name": (
                last.get("name") if isinstance(last.get("name"), str) else None
            ),
            "last_run_success": _api_bool(last.get("ok")),
            "last_run_message": (
                last.get("msg") if isinstance(last.get("msg"), str) else None
            ),
            "last_run_ago_seconds": _number(last.get("ago")),
            "saved_scene_count": saved_count,
        }


class TesseractPJLinkSensor(TesseractVPEntity, SensorEntity):
    """Read-only projector connection and full-black diagnostics."""
    _availability_endpoints = ("pjlink",)

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "pjlink_status"
    _attr_icon = "mdi:projector-screen"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "pjlink_status")

    @property
    def native_value(self):
        pjlink = self.coordinator.data.get("pjlink")
        if not isinstance(pjlink, dict):
            return None
        ready = _api_bool(pjlink.get("ready"))
        return "Ready" if ready is True else "Not ready" if ready is False else None

    @property
    def extra_state_attributes(self):
        pjlink = self.coordinator.data.get("pjlink")
        pjlink = pjlink if isinstance(pjlink, dict) else {}
        last = _dict(pjlink, "last")
        black = _dict(pjlink, "black")
        black_state = black.get("state")
        black_labels = {0: "Off", 1: "Waiting", 2: "Picture off now"}
        return {
            "last_command": last.get("command"),
            "last_reply": last.get("reply"),
            "last_response_ms": _number(last.get("ms")),
            "last_error": (
                pjlink.get("error")
                if isinstance(pjlink.get("error"), str) and pjlink.get("error")
                else None
            ),
            "full_black_state": (
                black_labels.get(black_state, black_state)
                if isinstance(black_state, int) and not isinstance(black_state, bool)
                else None
            ),
            "full_black_mutes": _number(black.get("mutes")),
            "full_black_skipped": _number(black.get("skipped")),
        }


class TesseractEDIDSensor(TesseractVPEntity, SensorEntity):
    """Compact EDID builder, receiver identity, and CEC delay diagnostics."""
    _availability_endpoints = ("edid",)

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_translation_key = "edid_status"
    _attr_icon = "mdi:hdmi-port"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "edid_status")

    @property
    def native_value(self):
        edid = self.coordinator.data.get("edid")
        if not isinstance(edid, dict):
            return None
        applied = _api_bool(edid.get("applied"))
        if applied is True:
            return "Applied"
        if applied is False:
            return "Not applied"
        return None

    @property
    def extra_state_attributes(self):
        edid = self.coordinator.data.get("edid")
        edid = edid if isinstance(edid, dict) else {}
        return {
            "selected_mode": edid.get("mode"),
            "applied": _api_bool(edid.get("applied")),
            "source": edid.get("src") if isinstance(edid.get("src"), str) else None,
            "label": edid.get("label") if isinstance(edid.get("label"), str) else None,
            "builder_identity": _edid_identity(edid.get("now")),
            "receiver_identity": _edid_identity(edid.get("avr")),
            "generated_edid_length_bytes": _edid_length(edid),
            "cec_delay_status": (
                edid.get("delay") if isinstance(edid.get("delay"), str) else None
            ),
            "cec_delay_ms": _number(edid.get("delay_ms")),
            "cec_delay_display_ms": _number(edid.get("delay_display_ms")),
            "message": (
                edid.get("msg")
                if isinstance(edid.get("msg"), str) and edid.get("msg")
                else None
            ),
        }


class TesseractPictureDelaySensor(TesseractVPEntity, SensorEntity):
    """Current HDMI picture-path delay, as reported by /api/hdmi."""
    _availability_endpoints = ("hdmi", "status")
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _attr_name = "Synchronization Picture Delay"
    _attr_native_unit_of_measurement = "ms"
    _attr_icon = "mdi:timer-sync"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "picture_delay")

    @property
    def native_value(self):
        pair = self.coordinator.data.get("picture_delay")
        hdmi = pair.get("hdmi", {}) if isinstance(pair, dict) else {}
        return _milliseconds(hdmi.get("lag_us"))

    @property
    def extra_state_attributes(self):
        pair = self.coordinator.data.get("picture_delay")
        pair = pair if isinstance(pair, dict) else {}
        hdmi = pair.get("hdmi", {})
        status = pair.get("status", {})
        delay = _dict(status, "hdmi_delay")
        params = _dict(status, "params")
        hdcp = _dict(hdmi, "hdcp")
        return {
            "target_delay_ms": _milliseconds(delay.get("target_us")),
            "status_delay_ms": _milliseconds(delay.get("us")),
            "delay_frames": delay.get("frames"),
            "held_frames": delay.get("held"),
            "runtime_ahead_frames": delay.get("ahead"),
            "delay_fits": delay.get("fits"),
            "delay_state": delay.get("state"),
            "configured_hdmi_lookahead_frames": params.get("hdmi_ahead"),
            "configured_ahead_frames": params.get("ahead_frames"),
            "timing": hdmi.get("timing"),
            "lock": hdmi.get("lock"),
            "lip_sync": hdmi.get("lip_sync"),
            "input_frame_rate": hdmi.get("fps"),
            "input_bit_depth": hdmi.get("bits"),
            "input_hdr": hdmi.get("hdr"),
            "input_colour": hdmi.get("color"),
            "allm": hdmi.get("allm"),
            "decoding": hdmi.get("decoding"),
            "stable": hdmi.get("stable"),
            "tmds_hz": hdmi.get("tmds"),
            "hdcp_state": hdcp.get("state"),
            "hdcp_ok": hdcp.get("ok"),
            "hdcp_stuck": hdmi.get("hdcp_stuck"),
            "hdcp_fixed": hdmi.get("hdcp_fixed"),
        }


class TesseractAudioMatchSensor(TesseractVPEntity, SensorEntity):
    """Current Tesseract source audio-match delay from /api/match."""
    _availability_endpoints = ("match",)
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _attr_name = "Synchronization Audio Match Delay"
    _attr_native_unit_of_measurement = "ms"
    _attr_icon = "mdi:volume-clock"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "audio_match_delay")

    @property
    def native_value(self):
        return _number(self.coordinator.data.get("match", {}).get("ms"))

    @property
    def extra_state_attributes(self):
        match = self.coordinator.data.get("match", {})
        return {
            "path": match.get("path"),
            "rate": match.get("rate"),
            "sound": match.get("sound"),
            "measured": match.get("measured"),
            "own_ms": match.get("own"),
            "minimum_ms": match.get("lo"),
            "maximum_ms": match.get("hi"),
            "ahead": match.get("ahead"),
            "ready": match.get("ready"),
            "test_playing": match.get("playing"),
        }


class TesseractToneMappingPeakSensor(TesseractVPEntity, SensorEntity):
    """Current tone-mapping curve peak from /api/status."""
    _availability_endpoints = ("status",)
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _attr_name = "Tone Mapping Peak"
    _attr_native_unit_of_measurement = "nits"
    _attr_icon = "mdi:brightness-6"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "tone_mapping_peak")

    @property
    def native_value(self):
        status = self.coordinator.data.get("status", {})
        return _number(status.get("curve_peak"))

    @property
    def extra_state_attributes(self):
        status = self.coordinator.data.get("status", {})
        last = _dict(status, "last")
        dtm = _dict(status, "dtm")
        peak = _dict(status, "peak")
        return {
            "raw_peak_nits": status.get("raw_peak", last.get("raw_peak")),
            "average_highlights": status.get("avg_hl", last.get("avg_hl")),
            "scene_target_nits": status.get("scene_target", last.get("scene_target")),
            "target_raw_nits": status.get("target_raw", last.get("target_raw")),
            "cluster_peak_nits": status.get("cluster_peak", last.get("cluster_peak")),
            "target_peak_nits": peak.get("nits"),
            "peak_setting": peak.get("key"),
            "dtm_active": dtm.get("active"),
            "dtm_held": dtm.get("held"),
            "dtm_reason": dtm.get("reason"),
        }


class TesseractDTMMetricSensor(TesseractVPEntity, SensorEntity):
    """Expose one numeric DTM measurement as a first-class diagnostic sensor."""
    _availability_endpoints = ("status",)

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:chart-line"

    def __init__(self, coordinator, entry_id, key, name, field, unit):
        super().__init__(coordinator, entry_id, f"dtm_{key}")
        self._field = field
        self._attr_name = name
        self._attr_native_unit_of_measurement = unit

    @property
    def native_value(self):
        status = self.coordinator.data.get("status", {})
        last = _dict(status, "last")
        value = status.get(self._field)
        if value is None:
            value = last.get(self._field)
        return _number(value)


class TesseractDTMReasonSensor(TesseractVPEntity, SensorEntity):
    """Explain why DTM is or is not currently active."""
    _availability_endpoints = ("status",)

    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_name = "Tone Mapping DTM Reason"
    _attr_icon = "mdi:information-outline"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "dtm_reason")

    @property
    def native_value(self):
        dtm = _dict(self.coordinator.data.get("status", {}), "dtm")
        reason = dtm.get("reason")
        return reason if isinstance(reason, str) and reason else None


class TesseractBlackFloorSensor(TesseractVPEntity, SensorEntity):
    """Automatic black-floor estimate reported by /api/status."""
    _availability_endpoints = ("status",)

    _attr_name = "Tone Mapping Black Floor Estimate"
    _attr_icon = "mdi:brightness-4"
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "black_floor_estimate")

    @property
    def native_value(self):
        status = self.coordinator.data.get("status", {})
        black_floor = _dict(status, "black_floor")
        return _number(black_floor.get("floor"))

    @property
    def extra_state_attributes(self):
        status = self.coordinator.data.get("status", {})
        black_floor = _dict(status, "black_floor")
        return {
            "off": black_floor.get("off"),
            "watched": black_floor.get("watched"),
        }


class TesseractSceneCutsSensor(TesseractVPEntity, SensorEntity):
    """Scene-cut count reported by the processing status endpoint."""
    _availability_endpoints = ("status",)
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _attr_name = "Tone Mapping Scene Cuts"
    _attr_icon = "mdi:movie-filter"

    def __init__(self, coordinator, entry_id):
        super().__init__(coordinator, entry_id, "scene_cuts")

    @property
    def native_value(self):
        return self.coordinator.data.get("status", {}).get("cuts")


class TesseractBarsSensor(TesseractVPEntity, SensorEntity):
    """Detected letterbox or pillarbox bar proportion."""
    _availability_endpoints = ("status",)
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    _attr_native_unit_of_measurement = "%"

    def __init__(self, coordinator, entry_id, orientation):
        key = f"detected_{orientation}_bars"
        super().__init__(coordinator, entry_id, key)
        self._orientation = orientation
        self._attr_name = f"Tone Mapping Detected {orientation.title()} Bars"
        self._attr_icon = "mdi:crop"

    @property
    def native_value(self):
        status = self.coordinator.data.get("status", {})
        key = "seen_v" if self._orientation == "vertical" else "seen_h"
        value = _number(status.get(key))
        return round(value * 100, 2) if value is not None else None

    @property
    def extra_state_attributes(self):
        status = self.coordinator.data.get("status", {})
        key = "bar_v" if self._orientation == "vertical" else "bar_h"
        kept = status.get("kept")
        kept = kept if isinstance(kept, dict) else {}
        return {
            "current_detection": status.get(key),
            "detection_source": status.get("bars_via"),
            "aspect_ratio": status.get("aspect"),
            "retained_shape_reason": kept.get("why"),
            "retained_cut_fraction": kept.get("cut"),
            "retained_cut_most_fraction": kept.get("cut_most"),
            "retained_seen_vertical": kept.get("seen_v"),
            "retained_seen_horizontal": kept.get("seen_h"),
        }
