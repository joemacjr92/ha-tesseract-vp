"""Home Assistant-level tests for the Tesseract VP integration."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, call

import pytest
from homeassistant.const import CONF_HOST, CONF_PORT, EntityCategory
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tesseract_vp.api import TesseractVPConnectionError
from custom_components.tesseract_vp.const import DOMAIN
from custom_components.tesseract_vp.number import _numeric

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def _event_payload(last: int = 1, events: list[dict] | None = None) -> dict:
    """Return a representative /api/events response."""
    return {
        "last": last,
        "state": {
            "source": "org.xbmc.kodi",
            "playing": "yes",
            "paused": "no",
            "watching": "yes",
            "hdr": "HDR10",
            "output": "2160p24hz",
            "aspect": "1.78",
            "dtm": "on",
            "res": "3840x2160",
            "fps": 23.976,
            "allm": "off",
        },
        "events": events or [],
    }


async def _patch_api(monkeypatch, *, event_response: dict | None = None) -> None:
    """Mock API methods while keeping real config-entry and entity setup."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    responses = {
        "get_name": {"name": "Tesseract"},
        "get_events": event_response or _event_payload(),
        "get_info": {
            "input": {
                "width": 3840,
                "height": 2160,
                "fps": 23.976,
                "hdr": "HDR10",
                "decoder": "HEVC",
                "fel": 1,
                "process": "active",
            },
            "output": {
                "width": 3840,
                "height": 2160,
                "hz": 23.976,
                "mode": "2160p24hz",
                "vic": 93,
                "tmds_mhz": 594.0,
            },
        },
        "get_hdmi": {"on": True, "lag_us": 151586},
        "get_status": {
            "curve_peak": 151,
            "raw_peak": 147,
            "avg_hl": 119.7,
            "scene_target": 110,
            "target_raw": 125,
            "cluster_peak": 142,
            "cuts": 2,
            "seen_v": 0.0389,
            "seen_h": 0,
            "bars_via": "frame",
            "kept": {
                "why": "film",
                "cut": 0.12,
                "cut_most": 0.2,
                "seen_v": 0.1,
                "seen_h": 0.02,
            },
            "hdmi_delay": {
                "us": 149773,
                "target_us": 151625,
                "frames": 3.59,
                "held": 2,
                "ahead": 2,
                "state": "held",
            },
            "params": {
                "hdmi_ahead": 1,
                "ahead_frames": 2,
                "target_nits": 100,
                "target_nits_hdr": 100,
                "clip_nits": 4000,
                "punch": 4,
                "out_hdr": 0,
                "out_rate": 1,
                "hdmi_range": 0,
            },
            "limits": {
                "target_nits": [20, 10000],
                "target_nits_hdr": [20, 10000],
                "clip_nits": [0, 10000],
                "punch": [0, 10],
                "ahead_frames": [0, 2],
                "hdmi_ahead": [0, 2],
                "out_hdr": [0, 3],
                "out_rate": [0, 120],
                "hdmi_range": [0, 2],
            },
            "defaults": {
                "target_nits": 100,
                "target_nits_hdr": 0,
                "clip_nits": 4000,
                "punch": 4,
                "ahead_frames": 2,
                "hdmi_ahead": 1,
                "out_hdr": 0,
                "out_rate": 1,
                "hdmi_range": 0,
            },
            "black_floor": {"floor": 0.0088, "off": 0.0, "watched": 1591},
            "peak": {"nits": 100, "key": "target_nits"},
            "dtm": {"active": True, "held": False, "reason": ""},
        },
        "get_match": {
            "path": "hdmi", "rate": "24", "sound": "eac3",
            "measured": True, "lo": 0, "hi": 300, "ms": 0, "own": 0,
            "ahead": False, "ready": True, "playing": False,
        },
        "get_health": {"problems": []},
        "get_pjlink": {
            "host": "192.0.2.30",
            "ready": True,
            "last": {"command": "POWR ?", "reply": "0", "ms": 42},
            "error": "",
            "black": {"state": 2, "mutes": 1, "skipped": 0},
        },
        "get_edid": {
            "mode": 1,
            "applied": 1,
            "msg": "",
            "avr": "",
            "now": "",
            "src": "builder",
            "label": "Builder",
            "len": 256,
            "delay": "told",
            "delay_ms": 120,
            "delay_display_ms": 100,
        },
        "get_dtm_presets": {
            "slots": [
                {"slot": 1, "name": "Cinema"},
                {"slot": 2, "name": "Bright"},
                {"slot": 3, "name": "Reference"},
            ]
        },
        "get_presets": {
            "presets": [
                {"name": "Cinema", "params": {}},
                {"name": "Bright", "params": {}},
                {"name": "Reference", "params": {}},
            ]
        },
        "get_profiles": {
            "kind": "film",
            "map": {
                "game": "",
                "hdmi": "",
                "film": "Cinema",
                "video": "",
                "sdr": "",
            },
        },
        "get_scenes": {
            "saved": True,
            "scenes": [{"name": "Movie night", "steps": ["cec=on"]}],
        },
        "get_webhooks": {"urls": ["http://192.0.2.99:8123/api/webhook/other"]},
    }
    for method, response in responses.items():
        monkeypatch.setattr(
            TesseractVPApi, method, AsyncMock(return_value=response)
        )
    for method in (
        "set_hdmi",
        "set_params",
        "set_profile",
        "run_scene",
        "load_preset",
        "load_dtm_preset",
        "set_webhooks",
        "test_webhook",
    ):
        monkeypatch.setattr(
            TesseractVPApi, method, AsyncMock(return_value={"ok": True})
        )


def _entry(*, options: dict | None = None) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title="Theater Tesseract",
        data={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
        options=options or {},
    )


async def test_config_entry_setup_creates_entities(hass, monkeypatch):
    """A real HA config-entry setup forwards platforms and creates entities."""
    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert hass.states.get("sensor.theater_tesseract_playback_source") is not None
    assert (
        hass.states.get("binary_sensor.theater_tesseract_playback_playing") is not None
    )
    assert (
        hass.states.get("switch.theater_tesseract_input_hdmi_video_layer") is not None
    )
    entity_registry = er.async_get(hass)
    source_entity = entity_registry.async_get(
        "sensor.theater_tesseract_playback_source"
    )
    input_entity = entity_registry.async_get(
        "sensor.theater_tesseract_input_resolution"
    )
    hdmi_switch = entity_registry.async_get(
        "switch.theater_tesseract_input_hdmi_video_layer"
    )
    allm_entity = entity_registry.async_get(
        "binary_sensor.theater_tesseract_input_allm"
    )
    assert source_entity.entity_category is None
    # Functional prefixes make the Device page navigable without changing IDs.
    assert source_entity.unique_id == f"{entry.entry_id}_source"
    assert hass.states.get("sensor.theater_tesseract_playback_source").attributes[
        "friendly_name"
    ] == "Theater Tesseract Playback Source"
    assert hass.states.get("sensor.theater_tesseract_input_resolution").attributes[
        "friendly_name"
    ] == "Theater Tesseract Input Resolution"
    assert hass.states.get("sensor.theater_tesseract_output_hdmi_mode").attributes[
        "friendly_name"
    ] == "Theater Tesseract Output HDMI Mode"
    assert hass.states.get("sensor.theater_tesseract_tone_mapping_peak").attributes[
        "friendly_name"
    ] == "Theater Tesseract Tone Mapping Peak"
    assert hass.states.get(
        "number.theater_tesseract_tone_mapping_adjustment_brightness"
    ).attributes["friendly_name"] == (
        "Theater Tesseract Tone Mapping Adjustment Brightness"
    )
    navigation_up = entity_registry.async_get("button.theater_tesseract_navigation_up")
    assert navigation_up is not None
    assert navigation_up.entity_category is None
    assert hass.states.get("button.theater_tesseract_navigation_up").attributes[
        "friendly_name"
    ] == "Theater Tesseract Navigation Up"
    assert input_entity.entity_category == EntityCategory.DIAGNOSTIC
    assert hdmi_switch.entity_category is None
    assert hdmi_switch.unique_id == f"{entry.entry_id}_hdmi_input"
    assert hass.states.get(
        "switch.theater_tesseract_input_hdmi_video_layer"
    ).attributes["friendly_name"] == "Theater Tesseract Input HDMI Video Layer"
    assert allm_entity.entity_category == EntityCategory.DIAGNOSTIC
    assert (
        hass.states.get("sensor.theater_tesseract_input_resolution").state
        == "3840x2160"
    )
    picture_delay = hass.states.get(
        "sensor.theater_tesseract_synchronization_picture_delay"
    )
    assert picture_delay.state == "151.6"
    assert picture_delay.attributes["target_delay_ms"] == 151.6
    assert picture_delay.attributes["configured_hdmi_lookahead_frames"] == 1
    assert picture_delay.attributes["runtime_ahead_frames"] == 2
    assert (
        hass.states.get(
            "sensor.theater_tesseract_synchronization_audio_match_delay"
        ).state == "0.0"
    )
    assert (
        hass.states.get("sensor.theater_tesseract_tone_mapping_peak").state == "151.0"
    )
    assert (
        hass.states.get("sensor.theater_tesseract_tone_mapping_scene_cuts").state
        == "2"
    )
    assert (
        hass.states.get(
            "sensor.theater_tesseract_tone_mapping_detected_vertical_bars"
        ).state
        == "3.89"
    )

    retained_bars = hass.states.get(
        "sensor.theater_tesseract_tone_mapping_detected_vertical_bars"
    )
    assert retained_bars.attributes["retained_shape_reason"] == "film"
    assert retained_bars.attributes["retained_cut_fraction"] == 0.12
    assert retained_bars.attributes["retained_cut_most_fraction"] == 0.2
    assert retained_bars.attributes["retained_seen_vertical"] == 0.1
    assert retained_bars.attributes["retained_seen_horizontal"] == 0.02
    assert hass.states.get("sensor.theater_tesseract_input_decoder").state == "HEVC"
    assert (
        hass.states.get("number.theater_tesseract_tone_mapping_sdr_target_nits").state
        == "100.0"
    )
    hdr_target = hass.states.get(
        "number.theater_tesseract_tone_mapping_hdr_target_nits"
    )
    assert hdr_target.state == "unavailable"
    assert (
        hass.states.get("number.theater_tesseract_tone_mapping_clip_nits").state
        == "4000.0"
    )
    assert hass.states.get("number.theater_tesseract_tone_mapping_punch").state == "4.0"
    assert (
        hass.states.get(
            "number.theater_tesseract_tone_mapping_lookahead_frames"
        ).state == "2.0"
    )
    assert (
        hass.states.get(
            "number.theater_tesseract_synchronization_hdmi_lookahead_frames"
        ).state
        == "1.0"
    )
    black_floor = hass.states.get(
        "sensor.theater_tesseract_tone_mapping_black_floor_estimate"
    )
    assert black_floor.state == "0.0088"
    assert black_floor.attributes["watched"] == 1591
    assert (
        hass.states.get("sensor.theater_tesseract_tone_mapping_raw_peak").state
        == "147.0"
    )
    assert (
        hass.states.get(
            "sensor.theater_tesseract_tone_mapping_average_highlights"
        ).state
        == "119.7"
    )
    assert (
        hass.states.get("sensor.theater_tesseract_tone_mapping_scene_target").state
        == "110.0"
    )
    assert (
        hass.states.get("sensor.theater_tesseract_tone_mapping_target_raw").state
        == "125.0"
    )
    assert (
        hass.states.get("sensor.theater_tesseract_tone_mapping_cluster_peak").state
        == "142.0"
    )
    assert (
        hass.states.get("sensor.theater_tesseract_tone_mapping_dtm_reason").state
        == "unknown"
    )
    assert (
        hass.states.get("binary_sensor.theater_tesseract_tone_mapping_dtm_held").state
        == "off"
    )
    assert hass.states.get("button.theater_tesseract_recall_dtm_preset_1") is not None
    assert (
        hass.states.get("button.theater_tesseract_recall_dtm_preset_1")
        .attributes["preset_name"]
        == "Cinema"
    )
    assert (
        hass.states.get("select.theater_tesseract_profiles_film_profile").state
        == "Cinema"
    )
    scene_button = er.async_get(hass).async_get(
        "button.theater_tesseract_scenes_run_scene_movie_night"
    )
    assert scene_button is not None
    assert scene_button.entity_category is None
    for entity_id in (
        "button.theater_tesseract_recall_dtm_preset_1",
        "button.theater_tesseract_recall_dtm_preset_2",
        "button.theater_tesseract_recall_dtm_preset_3",
    ):
        entity = er.async_get(hass).async_get(entity_id)
        assert entity is not None
        assert entity.entity_category is None

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.theater_tesseract_scenes_run_scene_movie_night"},
        blocking=True,
    )
    assert (
        hass.states.get("select.theater_tesseract_profiles_game_profile").state
        == "No preset"
    )


async def test_output_configuration_selects_write_and_read_back(
    hass, monkeypatch
):
    """Output selectors write documented values and expose device readback."""
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    status = {
        "params": {"out_hdr": 0, "out_rate": 1, "hdmi_range": 0},
    }

    async def apply_params(params):
        status["params"].update(params)
        return {"ok": True}

    monkeypatch.setattr(
        TesseractVPApi, "get_status", AsyncMock(return_value=status)
    )
    monkeypatch.setattr(
        TesseractVPApi, "set_params", AsyncMock(side_effect=apply_params)
    )
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    for entity_id in (
        "select.theater_tesseract_output_hdr_mode",
        "select.theater_tesseract_output_frame_rate",
        "select.theater_tesseract_hdmi_input_range",
    ):
        entity = registry.async_get(entity_id)
        assert entity is not None
        assert entity.entity_category == EntityCategory.CONFIG

    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": "select.theater_tesseract_output_hdr_mode",
            "option": "HDR10",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": "select.theater_tesseract_output_frame_rate",
            "option": "Application default",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": "select.theater_tesseract_hdmi_input_range",
            "option": "Full",
        },
        blocking=True,
    )

    assert hass.states.get(
        "select.theater_tesseract_output_hdr_mode"
    ).state == "HDR10"
    assert hass.states.get(
        "select.theater_tesseract_output_frame_rate"
    ).state == "Application default"
    assert hass.states.get(
        "select.theater_tesseract_hdmi_input_range"
    ).state == "Full"
    assert TesseractVPApi.set_params.await_args_list == [
        call({"out_hdr": 1}),
        call({"out_rate": 0}),
        call({"hdmi_range": 2}),
    ]
    assert hass.states.get(
        "select.theater_tesseract_output_frame_rate"
    ).attributes["options"] == ["Application default", "Match film"]

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": "select.theater_tesseract_output_frame_rate",
                "option": "120",
            },
            blocking=True,
        )
    assert TesseractVPApi.set_params.await_count == 3


async def test_output_select_does_not_optimistically_change_on_write_error(
    hass, monkeypatch
):
    """A failed write leaves the selected state at the last device readback."""
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.tesseract_vp.api import TesseractVPApi, TesseractVPError

    await _patch_api(monkeypatch)
    monkeypatch.setattr(
        TesseractVPApi,
        "set_params",
        AsyncMock(side_effect=TesseractVPError("device rejected setting")),
    )
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "select",
            "select_option",
            {
                "entity_id": "select.theater_tesseract_output_hdr_mode",
                "option": "HDR10",
            },
            blocking=True,
        )

    assert hass.states.get(
        "select.theater_tesseract_output_hdr_mode"
    ).state == "SDR"
    TesseractVPApi.set_params.assert_awaited_once_with({"out_hdr": 1})



async def test_hdr_target_nits_availability_tracks_output_mode(hass, monkeypatch):
    """HDR target is editable only for output modes that use its target peak."""
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_id = "number.theater_tesseract_tone_mapping_hdr_target_nits"
    coordinator = hass.data[DOMAIN][entry.entry_id]
    entity = hass.data["entity_components"]["number"].get_entity(entity_id)

    # SDR output: the API reports zero by default, but the control is inactive.
    assert hass.states.get(entity_id).state == "unavailable"
    assert entity.available is False
    with pytest.raises(HomeAssistantError, match="only be changed"):
        await entity.async_set_native_value(500)
    TesseractVPApi.set_params.assert_not_awaited()

    for mode, should_be_available in ((1, True), (2, False), (3, True), (0, False)):
        data = dict(coordinator.data)
        status = dict(data["status"])
        params = dict(status["params"])
        params["out_hdr"] = mode
        status["params"] = params
        data["status"] = status
        coordinator.async_set_updated_data(data)
        await hass.async_block_till_done()

        assert entity.available is should_be_available
        assert (
            hass.states.get(entity_id).state != "unavailable"
        ) is should_be_available

        if should_be_available:
            await entity.async_set_native_value(500)
            TesseractVPApi.set_params.assert_awaited_with({"target_nits_hdr": 500})
            TesseractVPApi.set_params.reset_mock()
        else:
            with pytest.raises(HomeAssistantError, match="only be changed"):
                await entity.async_set_native_value(500)
            TesseractVPApi.set_params.assert_not_awaited()

    # An unknown output mode is not assumed to use the HDR target.
    data = dict(coordinator.data)
    status = dict(data["status"])
    params = dict(status["params"])
    params["out_hdr"] = 99
    status["params"] = params
    data["status"] = status
    coordinator.async_set_updated_data(data)
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "unavailable"


async def test_config_entry_unloads_cleanly(hass, monkeypatch):
    """Unloading removes platforms and the coordinator from integration data."""
    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert entry.entry_id not in hass.data[DOMAIN]


async def test_config_flow_accepts_valid_device(hass, monkeypatch):
    """The user config flow validates the API and creates a config entry."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    monkeypatch.setattr(
        TesseractVPApi,
        "get_name",
        AsyncMock(return_value={"name": "Tesseract"}),
    )
    monkeypatch.setattr(
        TesseractVPApi, "get_events", AsyncMock(return_value=_event_payload())
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    assert result["type"] == "form"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
    )

    assert result["type"] == "create_entry"
    assert result["title"] == "Tesseract"
    assert result["data"][CONF_HOST] == "192.0.2.20"


async def test_config_flow_uses_host_title_when_name_endpoint_fails(
    hass, monkeypatch
):
    """A failed optional name lookup does not block a usable device entry."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    monkeypatch.setattr(
        TesseractVPApi,
        "get_name",
        AsyncMock(side_effect=TesseractVPConnectionError("name endpoint unavailable")),
    )
    monkeypatch.setattr(
        TesseractVPApi, "get_events", AsyncMock(return_value=_event_payload())
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
    )

    assert result["type"] == "create_entry"
    assert result["title"] == "Tesseract VP (192.0.2.20)"


@pytest.mark.parametrize("device", [{"name": ""}, {"name": "   "}, {}])
async def test_config_flow_uses_host_title_when_name_is_empty_or_missing(
    hass, monkeypatch, device
):
    """Missing or empty name metadata uses the existing host-based fallback."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    monkeypatch.setattr(
        TesseractVPApi, "get_name", AsyncMock(return_value=device)
    )
    monkeypatch.setattr(
        TesseractVPApi, "get_events", AsyncMock(return_value=_event_payload())
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
    )

    assert result["type"] == "create_entry"
    assert result["title"] == "Tesseract VP (192.0.2.20)"


async def test_config_flow_accepts_unavailable_event_history_collection(
    hass, monkeypatch
):
    """Valid state and cursor permit setup when retained history is malformed."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    monkeypatch.setattr(
        TesseractVPApi, "get_name", AsyncMock(return_value={"name": "Tesseract"})
    )
    payload = _event_payload()
    payload["events"] = None
    monkeypatch.setattr(
        TesseractVPApi, "get_events", AsyncMock(return_value=payload)
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
    )

    assert result["type"] == "create_entry"


async def test_config_flow_still_requires_event_endpoint(hass, monkeypatch):
    """An unavailable event snapshot remains a real connectivity failure."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    monkeypatch.setattr(
        TesseractVPApi, "get_name", AsyncMock(return_value={"name": "Tesseract"})
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_events",
        AsyncMock(side_effect=TesseractVPConnectionError("events unavailable")),
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
    )

    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_config_flow_reports_invalid_event_payload(hass, monkeypatch):
    """An invalid event cursor is rejected rather than creating an entry."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    monkeypatch.setattr(
        TesseractVPApi,
        "get_name",
        AsyncMock(return_value={"name": "Tesseract"}),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_events",
        AsyncMock(return_value={"last": "bad"}),
    )

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
    )

    assert result["type"] == "form"
    assert result["errors"] == {"base": "cannot_connect"}


async def test_services_resolve_device_and_call_api(hass, monkeypatch):
    """Automation services resolve a real HA device and invoke the API."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    device = next(
        device
        for device in dr.async_get(hass).devices.values()
        if (DOMAIN, entry.entry_id) in device.identifiers
    )
    await hass.services.async_call(
        DOMAIN,
        "run_scene",
        {"device_id": device.id, "name": "Movie night"},
        blocking=True,
    )

    TesseractVPApi.run_scene.assert_awaited_once_with("Movie night")

    await hass.services.async_call(
        DOMAIN,
        "load_preset",
        {"device_id": device.id, "name": "Cinema"},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        "load_dtm_preset",
        {"device_id": device.id, "slot": 2},
        blocking=True,
    )
    await hass.services.async_call(
        DOMAIN,
        "set_profile",
        {"device_id": device.id, "kind": "film", "preset": "Cinema"},
        blocking=True,
    )
    TesseractVPApi.load_preset.assert_awaited_once_with("Cinema")
    TesseractVPApi.load_dtm_preset.assert_awaited_once_with(2)
    TesseractVPApi.set_profile.assert_awaited_once_with("film", "Cinema")


async def test_services_raise_home_assistant_errors_for_api_failures(
    hass, monkeypatch
):
    """Every existing write service surfaces a useful API failure."""
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.tesseract_vp.api import TesseractVPApi, TesseractVPError

    await _patch_api(monkeypatch)
    failure = TesseractVPError("device rejected request")
    for method in ("run_scene", "load_preset", "load_dtm_preset", "set_profile"):
        monkeypatch.setattr(TesseractVPApi, method, AsyncMock(side_effect=failure))

    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    device = dr.async_get(hass).async_get_device({(DOMAIN, entry.entry_id)})
    assert device is not None

    calls = (
        ("run_scene", {"device_id": device.id, "name": "Movie night"}),
        ("load_preset", {"device_id": device.id, "name": "Cinema"}),
        ("load_dtm_preset", {"device_id": device.id, "slot": 1}),
        (
            "set_profile",
            {"device_id": device.id, "kind": "film", "preset": "Cinema"},
        ),
    )
    for service, data in calls:
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN, service, data, blocking=True
            )


async def test_hdmi_switch_calls_device(hass, monkeypatch):
    """The exposed HDMI switch invokes the API when toggled."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "switch",
        "turn_off",
        {"entity_id": "switch.theater_tesseract_input_hdmi_video_layer"},
        blocking=True,
    )

    TesseractVPApi.set_hdmi.assert_awaited_once_with(False)

async def test_target_nits_number_writes_and_reads_back(hass, monkeypatch):
    """Target-nits number controls write documented params and refresh status."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "number",
        "set_value",
        {
            "entity_id": "number.theater_tesseract_tone_mapping_sdr_target_nits",
            "value": 150,
        },
        blocking=True,
    )

    TesseractVPApi.set_params.assert_awaited_once_with({"target_nits": 150})


async def test_tone_mapping_numbers_write_documented_integer_parameters(
    hass, monkeypatch
):
    """Additional tone-mapping controls write exact numeric API parameters."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "number",
        "set_value",
        {
            "entity_id": "number.theater_tesseract_tone_mapping_punch",
            "value": 6,
        },
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {
            "entity_id": "number.theater_tesseract_tone_mapping_clip_nits",
            "value": 3500,
        },
        blocking=True,
    )

    assert TesseractVPApi.set_params.await_args_list[0].args == ({"punch": 6},)
    assert TesseractVPApi.set_params.await_args_list[1].args == ({"clip_nits": 3500},)


async def test_dtm_preset_button_recalls_slot_without_claiming_active_slot(
    hass, monkeypatch
):
    """DTM preset buttons recall a slot and expose its name, not active state."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "button",
        "press",
        {"entity_id": "button.theater_tesseract_recall_dtm_preset_2"},
        blocking=True,
    )

    TesseractVPApi.load_dtm_preset.assert_awaited_once_with(2)
    state = hass.states.get("button.theater_tesseract_recall_dtm_preset_2")
    assert state is not None
    assert state.attributes["preset_name"] == "Bright"
    assert state.attributes["friendly_name"].endswith(
        "Tone Mapping Recall DTM Preset 2: Bright"
    )
    assert "active" not in state.attributes

    coordinator = hass.data[DOMAIN][entry.entry_id]
    updated_data = dict(coordinator.data)
    updated_data["dtm_presets"] = {
        "slots": [
            {"slot": 1, "name": "Cinema"},
            {"slot": 2, "name": "Daylight"},
            {"slot": 3, "name": "Reference"},
        ]
    }
    coordinator.async_set_updated_data(updated_data)
    await hass.async_block_till_done()
    updated_state = hass.states.get("button.theater_tesseract_recall_dtm_preset_2")
    assert updated_state.attributes["preset_name"] == "Daylight"
    assert updated_state.attributes["friendly_name"].endswith(
        "Recall DTM Preset 2: Daylight"
    )


async def test_source_profile_select_updates_and_clears_mapping(hass, monkeypatch):
    """Profile selects use saved preset options and truthful API readback."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    TesseractVPApi.get_profiles.side_effect = [
        {
            "kind": "film",
            "map": {
                "game": "Bright",
                "hdmi": "",
                "film": "Cinema",
                "video": "",
                "sdr": "",
            },
        },
        {
            "kind": "film",
            "map": {"game": "", "hdmi": "", "film": "Cinema", "video": "", "sdr": ""},
        },
    ]

    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": "select.theater_tesseract_profiles_game_profile",
            "option": "Bright",
        },
        blocking=True,
    )

    assert (
        hass.states.get("select.theater_tesseract_profiles_game_profile").state
        == "Bright"
    )
    TesseractVPApi.set_profile.assert_awaited_once_with("game", "Bright")

    await hass.services.async_call(
        "select",
        "select_option",
        {
            "entity_id": "select.theater_tesseract_profiles_game_profile",
            "option": "No preset",
        },
        blocking=True,
    )

    assert (
        hass.states.get("select.theater_tesseract_profiles_game_profile").state
        == "No preset"
    )
    assert TesseractVPApi.set_profile.await_count == 2
    assert TesseractVPApi.set_profile.await_args_list[1].args == ("game", "")


async def test_device_problem_sensor_health_lifecycle(hass, monkeypatch):
    """Unknown health becomes healthy/problem as valid API snapshots arrive."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    monkeypatch.setattr(
        TesseractVPApi,
        "get_health",
        AsyncMock(
            side_effect=[
                TesseractVPConnectionError("temporary connection error"),
                {"problems": []},
                {"problems": ["Example device problem"]},
                {"problems": []},
            ]
        ),
    )
    entry = _entry()
    entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_id = "binary_sensor.theater_tesseract_device_health_problem"
    assert hass.states.get(entity_id).state == "unknown"

    coordinator = hass.data[DOMAIN][entry.entry_id]
    for expected_state in ("off", "on", "off"):
        coordinator._last_health = None
        await coordinator.async_refresh()
        await hass.async_block_till_done()
        assert hass.states.get(entity_id).state == expected_state




async def test_webhook_registration_preserves_other_urls_and_removes_only_own(
    hass, monkeypatch
):
    """Explicit webhook management never overwrites unrelated destinations."""
    await _patch_api(monkeypatch)
    entry = _entry(
        options={
            "webhook_host": "192.0.2.50",
            "webhook_port": 8123,
            "webhook_id": "random-test-webhook-id",
        }
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][entry.entry_id]
    assert coordinator.webhook_url == (
        "http://192.0.2.50:8123/api/webhook/random-test-webhook-id"
    )
    api = coordinator.api
    urls = ["http://192.0.2.99:8123/api/webhook/other"]

    async def get_urls():
        return {"urls": list(urls)}

    async def set_urls(new_urls):
        urls[:] = new_urls.splitlines() if isinstance(new_urls, str) else new_urls
        return {"ok": True}

    api.get_webhooks.side_effect = get_urls
    api.set_webhooks.side_effect = set_urls

    async def deliver_test(url):
        coordinator.async_handle_webhook({"type": "test"})
        return {"ok": True, "sent": True, "status": 200}

    api.test_webhook.side_effect = deliver_test
    device = dr.async_get(hass).async_get_device({(DOMAIN, entry.entry_id)})
    assert device is not None

    from homeassistant.exceptions import HomeAssistantError

    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            DOMAIN, "test_webhook", {"device_id": device.id}, blocking=True
        )

    await hass.services.async_call(
        DOMAIN, "register_webhook", {"device_id": device.id}, blocking=True
    )
    assert urls == [
        "http://192.0.2.99:8123/api/webhook/other",
        coordinator.webhook_url,
    ]

    await hass.services.async_call(
        DOMAIN, "test_webhook", {"device_id": device.id}, blocking=True
    )
    assert coordinator._webhook_receipt_count == 1
    assert coordinator.update_interval.total_seconds() == 2
    coordinator.async_stop_webhook_tasks()

    await hass.services.async_call(
        DOMAIN, "unregister_webhook", {"device_id": device.id}, blocking=True
    )
    assert urls == ["http://192.0.2.99:8123/api/webhook/other"]
    assert coordinator.update_interval.total_seconds() == 2



async def test_webhook_services_require_endpoint_configuration(hass, monkeypatch):
    """Webhook management never writes to the Cube without a configured URL."""
    from homeassistant.exceptions import HomeAssistantError

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    device = dr.async_get(hass).async_get_device({(DOMAIN, entry.entry_id)})
    assert device is not None

    for service in ("register_webhook", "unregister_webhook", "test_webhook"):
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                DOMAIN,
                service,
                {"device_id": device.id},
                blocking=True,
            )



async def test_options_flow_creates_random_local_webhook_id(hass):
    """Webhook endpoint options require an IPv4 address and persist a random ID."""
    entry = _entry()
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    assert result["type"] == "form"
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"webhook_host": "192.0.2.50", "webhook_port": 8123},
    )

    assert result["type"] == "create_entry"
    assert result["data"]["webhook_host"] == "192.0.2.50"
    assert result["data"]["webhook_port"] == 8123
    assert isinstance(result["data"]["webhook_id"], str)
    assert len(result["data"]["webhook_id"]) >= 24
    assert result["data"]["webhook_url"] == (
        "http://192.0.2.50:8123/api/webhook/"
        + result["data"]["webhook_id"]
    )


async def test_options_flow_rejects_non_ipv4_webhook_host(hass):
    """The Cube webhook target must use a literal IPv4 address."""
    entry = _entry()
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"webhook_host": "homeassistant.local", "webhook_port": 8123},
    )

    assert result["type"] == "form"
    assert result["errors"] == {"webhook_host": "invalid_ip"}



async def test_saved_scene_buttons_reconcile_add_rename_delete_and_invalid_data(
    hass, monkeypatch
):
    """Scene buttons track valid inventory changes and safely ignore bad data."""
    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    original_id = "button.theater_tesseract_scenes_run_scene_movie_night"
    assert hass.states.get(original_id) is not None

    coordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "scenes": {
                "saved": True,
                "scenes": [
                    {"name": "Movie night", "steps": []},
                    {"name": "Intermission", "steps": []},
                    {"name": " Intermission ", "steps": ["duplicate"]},
                    {"steps": []},
                    None,
                    {"name": ""},
                    {"name": "   "},
                    {"name": 42},
                ],
            },
        }
    )
    await hass.async_block_till_done()
    added_id = "button.theater_tesseract_scenes_run_scene_intermission"
    assert hass.states.get(added_id) is not None

    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "scenes": {"saved": True, "scenes": [{"name": "Cinema", "steps": []}]},
        }
    )
    await hass.async_block_till_done()
    renamed_id = "button.theater_tesseract_scenes_run_scene_cinema"
    assert hass.states.get(renamed_id) is not None
    assert hass.states.get(original_id) is None
    assert hass.states.get(added_id) is None
    assert registry.async_get(original_id) is None
    assert registry.async_get(added_id) is None

    # A malformed top-level snapshot must not be interpreted as deletion.
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "scenes": {"saved": True, "scenes": None},
        }
    )
    await hass.async_block_till_done()
    assert hass.states.get(renamed_id) is not None

    # A valid empty inventory is distinct from malformed top-level data.
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "scenes": {"saved": True, "scenes": []},
        }
    )
    await hass.async_block_till_done()
    assert hass.states.get(renamed_id) is None
    assert registry.async_get(renamed_id) is None


async def test_saved_scene_inventory_recovers_after_invalid_initial_entries(
    hass, monkeypatch
):
    """A later valid scene inventory creates buttons after bad initial entries."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    monkeypatch.setattr(
        TesseractVPApi,
        "get_scenes",
        AsyncMock(
            return_value={
                "saved": True,
                "scenes": [None, {"steps": []}, {"name": "  "}],
            }
        ),
    )
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    scene_id = "button.theater_tesseract_scenes_run_scene_later_scene"
    assert hass.states.get(scene_id) is None

    coordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "scenes": {
                "saved": True,
                "scenes": [{"name": "Later scene", "steps": []}],
            },
        }
    )
    await hass.async_block_till_done()
    assert hass.states.get(scene_id) is not None


async def test_scene_status_sensor_exposes_running_and_last_run_details(
    hass, monkeypatch
):
    """Scene status is read-only diagnostic data with compact attributes."""
    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_id = "sensor.theater_tesseract_scenes_status"
    state = hass.states.get(entity_id)
    assert state is not None
    assert state.state == "unknown"
    registry = er.async_get(hass)
    assert registry.async_get(entity_id).entity_category == EntityCategory.DIAGNOSTIC

    coordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "scenes": {"saved": True, "scenes": [], "running": None, "last": {}},
        }
    )
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "Idle"
    coordinator.async_set_updated_data(
        {
            **coordinator.data,
            "scenes": {
                "saved": True,
                "scenes": [
                    {"name": "Movie night", "steps": []},
                    {"name": "Off", "steps": []},
                ],
                "running": "Movie night",
                "last": {
                    "name": "Off",
                    "ok": False,
                    "msg": "CEC device unavailable",
                    "ago": 12,
                },
            },
        }
    )
    await hass.async_block_till_done()

    state = hass.states.get(entity_id)
    assert state.state == "Running"
    assert state.attributes["running_scene"] == "Movie night"
    assert state.attributes["last_run_name"] == "Off"
    assert state.attributes["last_run_success"] is False
    assert state.attributes["last_run_message"] == "CEC device unavailable"
    assert state.attributes["last_run_ago_seconds"] == 12
    assert state.attributes["saved_scene_count"] == 2


async def test_unsaved_default_scenes_do_not_create_saved_scene_buttons(
    hass, monkeypatch
):
    """The Cube's fallback scenes are not presented as user-saved scenes."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    monkeypatch.setattr(
        TesseractVPApi,
        "get_scenes",
        AsyncMock(
            return_value={
                "saved": False,
                "scenes": [{"name": "Movie night", "steps": []}],
            }
        ),
    )
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    assert (
        hass.states.get("button.theater_tesseract_scenes_run_scene_movie_night")
        is None
    )



async def test_disabling_webhook_endpoint_removes_cube_registration(hass):
    """Disabling the local listener first removes its old Cube URL."""
    saved_url = "http://192.0.2.50:8123/api/webhook/saved-id"
    api = SimpleNamespace(
        get_webhooks=AsyncMock(
            side_effect=[
                {"urls": [saved_url, "http://other/"]},
                {"urls": ["http://other/"]},
            ]
        ),
        set_webhooks=AsyncMock(return_value={"ok": True}),
    )
    entry = _entry(
        options={
            "webhook_host": "192.0.2.50",
            "webhook_port": 8123,
            "webhook_id": "saved-id",
            "webhook_url": saved_url,
        }
    )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = SimpleNamespace(
        webhook_url=saved_url, api=api
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"webhook_host": "", "webhook_port": 8123},
    )

    assert result["type"] == "create_entry"
    assert result["data"]["webhook_url"] is None
    api.set_webhooks.assert_awaited_once_with(["http://other/"])



def _make_test_edid(name: str) -> str:
    """Build a minimal EDID block with a monitor-name descriptor for parser tests."""
    raw = bytearray(256)
    raw[8:10] = (0x4C2D).to_bytes(2, "big")  # SAM vendor ID
    descriptor = bytearray(18)
    descriptor[:5] = b"\x00\x00\x00\xfc\x00"
    encoded = name.encode("ascii")[:13]
    descriptor[5 : 5 + len(encoded)] = encoded
    raw[54:72] = descriptor
    return raw.hex()


async def test_pjlink_and_edid_diagnostic_entities_and_recovery(hass, monkeypatch):
    """The new read-only diagnostics are categorized, compact, and recover."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    pjlink_payload = {
        "ready": True,
        "last": {"command": "POWR ?", "reply": "0", "ms": 42},
        "error": "",
        "black": {"state": 2, "mutes": 1, "skipped": 3},
    }
    edid_payload = {
        "mode": 1,
        "applied": 1,
        "msg": "",
        "avr": _make_test_edid("DRAGON"),
        "now": _make_test_edid("Cube VP"),
        "src": "builder",
        "label": "Builder",
        "len": 256,
        "delay": "told",
        "delay_ms": 120,
        "delay_display_ms": 100,
    }
    monkeypatch.setattr(
        TesseractVPApi,
        "get_pjlink",
        AsyncMock(side_effect=[
            TesseractVPConnectionError("PJLink temporarily unavailable"),
            pjlink_payload,
        ]),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_edid",
        AsyncMock(side_effect=[
            TesseractVPConnectionError("EDID temporarily unavailable"),
            edid_payload,
        ]),
    )

    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    pjlink_id = "sensor.theater_tesseract_pjlink_status"
    edid_id = "sensor.theater_tesseract_edid_status"
    assert hass.states.get(pjlink_id).state == "unknown"
    assert hass.states.get(edid_id).state == "unknown"

    registry = er.async_get(hass)
    assert registry.async_get(pjlink_id).entity_category == EntityCategory.DIAGNOSTIC
    assert registry.async_get(edid_id).entity_category == EntityCategory.DIAGNOSTIC

    coordinator = hass.data[DOMAIN][entry.entry_id]
    coordinator._last_pjlink = None
    coordinator._last_edid = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    pjlink = hass.states.get(pjlink_id)
    assert pjlink.state == "Ready"
    assert pjlink.attributes["last_command"] == "POWR ?"
    assert pjlink.attributes["last_reply"] == "0"
    assert pjlink.attributes["last_response_ms"] == 42
    assert pjlink.attributes["full_black_state"] == "Picture off now"
    assert pjlink.attributes["full_black_mutes"] == 1
    assert pjlink.attributes["full_black_skipped"] == 3

    edid = hass.states.get(edid_id)
    assert edid.state == "Applied"
    assert edid.attributes["selected_mode"] == 1
    assert edid.attributes["source"] == "builder"
    assert edid.attributes["label"] == "Builder"
    assert edid.attributes["builder_identity"] == "Cube VP"
    assert edid.attributes["receiver_identity"] == "DRAGON"
    assert edid.attributes["generated_edid_length_bytes"] == 256
    assert edid.attributes["cec_delay_status"] == "told"
    assert edid.attributes["cec_delay_ms"] == 120
    assert edid.attributes["cec_delay_display_ms"] == 100
    assert "now" not in edid.attributes
    assert "avr" not in edid.attributes
    assert _make_test_edid("Cube VP") not in str(edid.attributes)

    malformed_data = dict(coordinator.data)
    malformed_data["pjlink"] = {
        "ready": "indeterminate",
        "last": [],
        "error": 42,
        "black": "invalid",
    }
    malformed_data["edid"] = {
        "mode": [],
        "applied": "indeterminate",
        "src": [],
        "label": None,
        "now": "not-hex",
        "avr": {},
        "len": "invalid",
        "delay": 12,
        "delay_ms": "invalid",
        "delay_display_ms": None,
    }
    coordinator.async_set_updated_data(malformed_data)
    await hass.async_block_till_done()
    assert hass.states.get(pjlink_id).state == "unknown"
    assert hass.states.get(edid_id).state == "unknown"
    assert hass.states.get(pjlink_id).attributes["last_response_ms"] is None
    assert hass.states.get(pjlink_id).attributes["full_black_state"] is None
    assert hass.states.get(edid_id).attributes["builder_identity"] is None
    assert hass.states.get(edid_id).attributes["receiver_identity"] is None
    assert hass.states.get(edid_id).attributes["generated_edid_length_bytes"] is None


async def test_uc_parity_aspect_ratio_and_picture_controls(hass, monkeypatch):
    """Aspect override and UC picture sliders write exact API parameters."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    status = {
        "params": {"aspect_force": 0, "bright_adj": 1.0, "hl_adj": 2.0},
        "limits": {"bright_adj": [-5, 5], "hl_adj": [-5, 5]},
    }
    monkeypatch.setattr(TesseractVPApi, "get_status", AsyncMock(return_value=status))
    monkeypatch.setattr(
        TesseractVPApi, "set_params", AsyncMock(return_value={"ok": True})
    )
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "select", "select_option",
        {
            "entity_id": "select.theater_tesseract_picture_aspect_ratio_override",
            "option": "2.39",
        },
        blocking=True,
    )
    await hass.services.async_call(
        "number", "set_value",
        {
            "entity_id": "number.theater_tesseract_tone_mapping_adjustment_brightness",
            "value": 2,
        },
        blocking=True,
    )
    await hass.services.async_call(
        "number", "set_value",
        {
            "entity_id": "number.theater_tesseract_tone_mapping_adjustment_highlights",
            "value": -1,
        },
        blocking=True,
    )
    assert TesseractVPApi.set_params.await_args_list == [
        call({"aspect_force": 2.39}), call({"bright_adj": 2.0}), call({"hl_adj": 1.0})
    ]


async def test_mixed_film_controls_and_aspect_shape_buttons(hass, monkeypatch):
    """Mixed-film selectors read/write documented values and shape buttons act."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    status = {"params": {"mixed": 0, "mixed_keep": 2}}
    monkeypatch.setattr(TesseractVPApi, "get_status", AsyncMock(return_value=status))
    monkeypatch.setattr(
        TesseractVPApi, "set_params", AsyncMock(return_value={"ok": True})
    )
    monkeypatch.setattr(
        TesseractVPApi, "set_aspect_shape", AsyncMock(return_value={"ok": True})
    )
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    handling_id = "select.theater_tesseract_playback_mixed_film_handling"
    keep_id = "select.theater_tesseract_playback_mixed_film_keep_preference"
    assert hass.states.get(handling_id).state == "Follow"
    assert hass.states.get(keep_id).state == "Longest Shown"
    registry = er.async_get(hass)
    assert registry.async_get(handling_id).entity_category == EntityCategory.CONFIG
    assert registry.async_get(keep_id).entity_category == EntityCategory.CONFIG

    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": handling_id, "option": "Settle Down"},
        blocking=True,
    )
    await hass.services.async_call(
        "select", "select_option",
        {"entity_id": keep_id, "option": "Tallest"},
        blocking=True,
    )
    assert TesseractVPApi.set_params.await_args_list == [
        call({"mixed": 1}), call({"mixed_keep": 1})
    ]

    for action in ("follow", "lock", "toggle"):
        entity_suffix = "toggle_lock" if action == "toggle" else action
        entity_id = f"button.theater_tesseract_playback_aspect_{entity_suffix}"
        assert hass.states.get(entity_id) is not None
        assert registry.async_get(entity_id).entity_category is None
        await hass.services.async_call(
            "button", "press", {"entity_id": entity_id}, blocking=True
        )
    assert TesseractVPApi.set_aspect_shape.await_args_list == [
        call("follow"), call("lock"), call("toggle")
    ]


async def test_native_osd_and_navigation_buttons(hass, monkeypatch):
    """OSD visibility is read before toggling; navigation uses documented keys."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    monkeypatch.setattr(
        TesseractVPApi, "get_status",
        AsyncMock(return_value={"osd": 0, "params": {}, "limits": {}}),
    )
    monkeypatch.setattr(
        TesseractVPApi, "set_osd", AsyncMock(return_value={"ok": True})
    )
    monkeypatch.setattr(
        TesseractVPApi, "send_key", AsyncMock(return_value={"ok": True})
    )
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    await hass.services.async_call(
        "button", "press",
        {"entity_id": "button.theater_tesseract_navigation_osd"}, blocking=True
    )
    await hass.services.async_call(
        "button", "press",
        {"entity_id": "button.theater_tesseract_navigation_up"}, blocking=True
    )
    await hass.services.async_call(
        "button", "press",
        {"entity_id": "button.theater_tesseract_navigation_select"}, blocking=True
    )
    TesseractVPApi.set_osd.assert_awaited_once_with(True)
    assert TesseractVPApi.send_key.await_args_list == [call(19), call(23)]


async def test_osd_button_refuses_unknown_visibility(hass, monkeypatch):
    """OSD toggle never guesses when the status response omits visibility."""
    from homeassistant.exceptions import HomeAssistantError

    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    monkeypatch.setattr(
        TesseractVPApi, "get_status", AsyncMock(return_value={"params": {}})
    )
    monkeypatch.setattr(TesseractVPApi, "set_osd", AsyncMock(return_value={"ok": True}))
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "button", "press",
            {"entity_id": "button.theater_tesseract_navigation_osd"}, blocking=True
        )
    TesseractVPApi.set_osd.assert_not_awaited()

async def test_signal_sensor_recovers_after_malformed_field(hass, monkeypatch):
    """A malformed signal field becomes unknown and recovers on the next poll."""
    from custom_components.tesseract_vp.api import TesseractVPApi

    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    entity_id = "sensor.theater_tesseract_input_decoder"
    assert hass.states.get(entity_id).state == "HEVC"

    TesseractVPApi.get_info.side_effect = [
        {
            "input": {"width": 3840, "height": 2160, "decoder": []},
            "output": {"width": 3840, "height": 2160, "signal": "HDR10"},
        },
        {
            "input": {"width": 3840, "height": 2160, "decoder": "AV1"},
            "output": {"width": 3840, "signal": "HDR10"},
        },
    ]
    coordinator = hass.data[DOMAIN][entry.entry_id]

    coordinator._last_info = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "unknown"
    assert hass.states.get("sensor.theater_tesseract_input_resolution").state == (
        "3840x2160"
    )
    assert hass.states.get("sensor.theater_tesseract_output_signal").state == "HDR10"

    coordinator._last_info = None
    await coordinator.async_refresh()
    await hass.async_block_till_done()
    assert hass.states.get(entity_id).state == "AV1"


async def test_selectors_expose_unsupported_scalar_values_safely(hass, monkeypatch):
    """Unknown selector values are diagnostic only, never writable options."""
    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    selector_ids = {
        "out_hdr": "select.theater_tesseract_output_hdr_mode",
        "out_rate": "select.theater_tesseract_output_frame_rate",
        "hdmi_range": "select.theater_tesseract_hdmi_input_range",
        "aspect_force": "select.theater_tesseract_picture_aspect_ratio_override",
        "mixed": "select.theater_tesseract_playback_mixed_film_handling",
        "mixed_keep": "select.theater_tesseract_playback_mixed_film_keep_preference",
    }
    for entity_id in selector_ids.values():
        assert hass.states.get(entity_id) is not None
        assert "unsupported_value" not in hass.states.get(entity_id).attributes

    coordinator = hass.data[DOMAIN][entry.entry_id]
    data = dict(coordinator.data)
    status = dict(data["status"])
    params = dict(status["params"])
    params.update({
        "out_hdr": 10**1000,
        "out_rate": "future-mode",
        "hdmi_range": [1],
        "aspect_force": 2.5,
        "mixed": 7,
    })
    params.pop("mixed_keep", None)
    status["params"] = params
    data["status"] = status
    coordinator.async_set_updated_data(data)
    await hass.async_block_till_done()

    for key in ("out_hdr", "out_rate", "aspect_force", "mixed"):
        state = hass.states.get(selector_ids[key])
        assert state.state == "unknown"
    assert hass.states.get(selector_ids["out_hdr"]).attributes[
        "unsupported_value"
    ] == 10**1000
    assert hass.states.get(selector_ids["out_rate"]).attributes[
        "unsupported_value"
    ] == "future-mode"
    assert hass.states.get(selector_ids["aspect_force"]).attributes[
        "unsupported_value"
    ] == 2.5
    assert hass.states.get(selector_ids["mixed"]).attributes[
        "unsupported_value"
    ] == 7

    # Compound malformed payloads and absent parameters are not copied to HA.
    for key in ("hdmi_range", "mixed_keep"):
        state = hass.states.get(selector_ids[key])
        assert state.state == "unknown"
        assert "unsupported_value" not in state.attributes

    # An unsupported device value must never expand the advertised write choices.
    assert hass.states.get(selector_ids["out_rate"]).attributes["options"] == [
        "Application default",
        "Match film",
    ]

    # Boolean values are malformed API data, not meaningful diagnostic scalars.
    params["mixed_keep"] = True
    status["params"] = params
    data["status"] = status
    coordinator.async_set_updated_data(data)
    await hass.async_block_till_done()
    state = hass.states.get(selector_ids["mixed_keep"])
    assert state.state == "unknown"
    assert "unsupported_value" not in state.attributes


@pytest.mark.parametrize("value", [10**1000, -(10**1000)])
def test_numeric_rejects_integers_outside_float_range(value):
    """Unrepresentably large API integers are treated as invalid values."""
    assert _numeric(value) is None


async def test_reconfigure_updates_address_without_replacing_entry(
    hass, monkeypatch
):
    """Reconfigure changes host/port and unique ID while retaining entry ID."""
    await _patch_api(monkeypatch)
    entry = _entry()
    entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        entry, unique_id="192.0.2.20:8090"
    )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "reconfigure", "entry_id": entry.entry_id},
    )
    assert result["type"] == "form"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={CONF_HOST: "192.0.2.21", CONF_PORT: 8091},
    )

    assert result["type"] == "abort"
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == "192.0.2.21"
    assert entry.data[CONF_PORT] == 8091
    assert entry.unique_id == "192.0.2.21:8091"
    assert entry.entry_id in hass.data[DOMAIN]


async def test_changing_webhook_host_does_not_register_unlisted_old_url(hass):
    """A saved but unregistered URL must not cause a new Cube registration."""
    old_url = "http://192.0.2.50:8123/api/webhook/saved-id"
    new_url = "http://192.0.2.51:8123/api/webhook/saved-id"
    other_url = "http://other/"
    api = SimpleNamespace(
        get_webhooks=AsyncMock(return_value={"urls": [other_url]}),
        set_webhooks=AsyncMock(),
    )
    entry = _entry(
        options={
            "webhook_host": "192.0.2.50",
            "webhook_port": 8123,
            "webhook_id": "saved-id",
            "webhook_url": old_url,
        }
    )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = SimpleNamespace(
        webhook_url=old_url, api=api
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"webhook_host": "192.0.2.51", "webhook_port": 8123},
    )

    assert result["type"] == "create_entry"
    assert result["data"]["webhook_url"] == new_url
    assert api.get_webhooks.await_count == 2
    api.set_webhooks.assert_not_awaited()


async def test_changing_webhook_host_explains_cube_unavailable(hass):
    """Webhook changes fail clearly when remote registration cannot be verified."""
    from custom_components.tesseract_vp.api import TesseractVPConnectionError

    old_url = "http://192.0.2.50:8123/api/webhook/saved-id"
    api = SimpleNamespace(
        get_webhooks=AsyncMock(
            side_effect=TesseractVPConnectionError("connection refused")
        ),
        set_webhooks=AsyncMock(),
    )
    entry = _entry(
        options={
            "webhook_host": "192.0.2.50",
            "webhook_port": 8123,
            "webhook_id": "saved-id",
            "webhook_url": old_url,
        }
    )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = SimpleNamespace(
        webhook_url=old_url, api=api
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"webhook_host": "", "webhook_port": 8123},
    )

    assert result["type"] == "form"
    assert result["errors"] == {"base": "webhook_update_failed"}
    api.set_webhooks.assert_not_awaited()


async def test_changing_webhook_host_replaces_cube_registration(hass):
    """Changing the HA webhook address replaces only this integration URL."""
    old_url = "http://192.0.2.50:8123/api/webhook/saved-id"
    new_url = "http://192.0.2.51:8123/api/webhook/saved-id"
    other_url = "http://other/"
    api = SimpleNamespace(
        get_webhooks=AsyncMock(
            side_effect=[
                {"urls": [old_url, other_url]},
                {"urls": [other_url, new_url]},
            ]
        ),
        set_webhooks=AsyncMock(return_value={"ok": True}),
    )
    entry = _entry(
        options={
            "webhook_host": "192.0.2.50",
            "webhook_port": 8123,
            "webhook_id": "saved-id",
            "webhook_url": old_url,
        }
    )
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = SimpleNamespace(
        webhook_url=old_url, api=api
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={"webhook_host": "192.0.2.51", "webhook_port": 8123},
    )

    assert result["type"] == "create_entry"
    assert result["data"]["webhook_url"] == new_url
    api.set_webhooks.assert_awaited_once_with([other_url, new_url])
