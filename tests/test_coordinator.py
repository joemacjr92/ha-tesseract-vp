"""Coordinator tests using a Home Assistant event bus and mocked API."""
from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.core import HomeAssistant

from custom_components.tesseract_vp.api import TesseractVPConnectionError
from custom_components.tesseract_vp.const import DOMAIN
from custom_components.tesseract_vp.coordinator import TesseractVPCoordinator

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def _batch(last: int, event_ids: list[int]) -> dict:
    """Create a valid event response."""
    return {
        "last": last,
        "state": {"source": "org.xbmc.kodi", "playing": "yes"},
        "events": [
            {"id": event_id, "type": "playing", "value": "yes"}
            for event_id in event_ids
        ],
    }


def _api(events: list[dict], *, info_error: Exception | None = None):
    """Create an API-shaped mock with deterministic responses."""
    info = {
        "input": {"width": 3840, "height": 2160},
        "output": {"width": 3840, "height": 2160},
    }
    get_info = (
        AsyncMock(side_effect=info_error)
        if info_error is not None
        else AsyncMock(return_value=info)
    )
    return SimpleNamespace(
        get_events=AsyncMock(side_effect=events),
        get_info=get_info,
        get_hdmi=AsyncMock(return_value={"on": True, "lag_us": 151586}),
        get_status=AsyncMock(
            return_value={
                "hdmi_delay": {"us": 149773, "state": "held"},
                "curve_peak": 151,
            }
        ),
        get_match=AsyncMock(
            return_value={"path": "hdmi", "rate": "24", "sound": "eac3", "ms": 0}
        ),
        get_health=AsyncMock(return_value={"problems": []}),
        get_pjlink=AsyncMock(
            return_value={
                "ready": True,
                "last": {"command": "POWR ?", "reply": "0", "ms": 42},
                "error": "",
                "black": {"state": 0, "mutes": 0, "skipped": 0},
            }
        ),
        get_edid=AsyncMock(
            return_value={
                "mode": 1, "applied": 1, "src": "builder", "label": "Builder",
                "now": "00", "avr": "00", "len": 256,
                "delay": "told", "delay_ms": 120, "delay_display_ms": 100,
            }
        ),
        get_dtm_presets=AsyncMock(
            return_value={"slots": [{"slot": 1, "name": "Cinema"}]}
        ),
        get_presets=AsyncMock(
            return_value={"presets": [{"name": "Cinema", "params": {}}]}
        ),
        get_profiles=AsyncMock(
            return_value={"kind": "film", "map": {"film": "Cinema"}}
        ),
        get_scenes=AsyncMock(
            return_value={
                "saved": True,
                "scenes": [{"name": "Movie night", "steps": []}],
            }
        ),
        get_webhooks=AsyncMock(return_value={"urls": []}),
    )


async def test_initial_refresh_does_not_replay_retained_events(hass: HomeAssistant):
    """The initial snapshot advances the cursor without firing old events."""
    api = _api([_batch(3, [1, 2, 3]), _batch(4, [4])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    received = []
    hass.bus.async_listen(
        f"{DOMAIN}_event", lambda event: received.append(event.data)
    )

    await coordinator._async_update_data()
    assert received == []
    assert coordinator._last_event_id == 3

    await coordinator._async_update_data()
    await hass.async_block_till_done()
    assert len(received) == 1
    assert received[0]["entry_id"] == "entry-id"
    assert received[0]["event"]["id"] == 4


async def test_cursor_reset_resynchronizes_without_replaying(hass: HomeAssistant):
    """A device cursor reset establishes a new baseline and uses its snapshot."""
    api = _api([_batch(40, [39, 40]), _batch(2, [1, 2])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    received = []
    hass.bus.async_listen(
        f"{DOMAIN}_event", lambda event: received.append(event.data)
    )

    await coordinator._async_update_data()
    data = await coordinator._async_update_data()

    assert data["last"] == 2
    assert data["gap_detected"] is True
    assert coordinator._last_event_id == 2
    assert received == []


async def test_supplementary_endpoint_failure_keeps_event_state_available(
    hass: HomeAssistant,
):
    """An /api/info failure does not fail the event-backed coordinator update."""
    api = _api(
        [_batch(1, [])],
        info_error=TesseractVPConnectionError("temporary connection error"),
    )
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    data = await coordinator._async_update_data()

    assert data["state"]["playing"] == "yes"
    assert data["signal"] is None
    assert data["hdmi"]["on"] is True
    assert data["status"]["curve_peak"] == 151
    assert data["match"]["ms"] == 0
    assert data["health"]["problems"] == []
    assert data["dtm_presets"]["slots"][0]["name"] == "Cinema"
    assert data["presets"]["presets"][0]["name"] == "Cinema"
    assert data["profiles"]["map"]["film"] == "Cinema"


async def test_scene_event_refreshes_scene_snapshot_immediately(hass: HomeAssistant):
    """A scene event refreshes running/last status without waiting 60 seconds."""
    initial = {
        "saved": True,
        "scenes": [{"name": "Movie night", "steps": []}],
        "running": None,
        "last": {"name": "Off", "ok": True, "msg": "done", "ago": 20},
    }
    updated = {
        **initial,
        "running": "Movie night",
        "last": {"name": "Movie night", "ok": True, "msg": "done", "ago": 0},
    }
    scene_batch = {
        "last": 2,
        "state": {"source": "org.xbmc.kodi", "playing": "yes"},
        "events": [{"id": 2, "type": "scene"}],
    }
    api = _api([_batch(1, []), scene_batch])
    api.get_scenes = AsyncMock(side_effect=[initial, updated])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    assert first["scenes"]["running"] is None
    assert api.get_scenes.await_count == 1
    second = await coordinator._async_update_data()
    assert second["scenes"]["running"] == "Movie night"
    assert api.get_scenes.await_count == 2


async def test_status_and_match_are_refreshed_as_read_only_snapshots(
    hass: HomeAssistant,
):
    """Status and match data are loaded without invoking any write endpoint."""
    api = _api([_batch(1, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    data = await coordinator._async_update_data()

    assert data["hdmi"]["lag_us"] == 151586
    assert data["status"]["hdmi_delay"]["us"] == 149773
    assert data["match"]["path"] == "hdmi"
    api.get_status.assert_awaited_once()
    api.get_match.assert_awaited_once()



async def test_picture_delay_is_published_without_held_controller_state(
    hass: HomeAssistant,
):
    """A valid paired HDMI lag is published even while the delay controller settles."""
    api = _api([_batch(1, [])])
    api.get_status.return_value = {
        "hdmi_delay": {"state": "settling", "us": 149773}
    }
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    data = await coordinator._async_update_data()

    assert data["picture_delay"]["hdmi"]["lag_us"] == 151586
    assert data["picture_delay"]["status"]["hdmi_delay"]["state"] == "settling"

async def test_picture_delay_failed_paired_hdmi_read_is_unavailable(
    hass: HomeAssistant,
):
    """A failed paired HDMI read cannot leave a stale delay value."""
    api = _api([_batch(1, []), _batch(2, [])])
    api.get_hdmi.side_effect = [
        TesseractVPConnectionError("HDMI read failed"),
        {"on": True, "lag_us": 151586},
        {"on": True, "lag_us": 151586},
    ]
    api.get_status.side_effect = [
        {"hdmi_delay": {"state": "held", "us": 149773}},
        {"hdmi_delay": {"state": "held", "us": 149773}},
    ]
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    assert first["picture_delay"] is None
    coordinator._last_picture_delay_refresh = time.monotonic() - 15
    second = await coordinator._async_update_data()
    assert second["picture_delay"] is not None



async def test_webhook_receipts_keep_two_second_polling_and_coalesce_refresh(hass):
    """Normal and test webhooks trigger refreshes without slowing event polling."""
    api = _api([_batch(1, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    coordinator.async_handle_webhook({"id": 9, "type": "playing"})
    assert coordinator._webhook_receipt_count == 1
    assert coordinator.update_interval.total_seconds() == 2
    assert await coordinator.async_wait_for_webhook(0, 0.1)

    coordinator.async_handle_webhook({"type": "test"})
    assert coordinator._webhook_receipt_count == 2
    assert coordinator.update_interval.total_seconds() == 2
    assert await coordinator.async_wait_for_webhook(1, 0.1)
    coordinator.async_stop_webhook_tasks()



async def test_picture_delay_refreshes_during_stable_playback(
    hass: HomeAssistant,
):
    """A stable input still gets a fresh paired snapshot every 15 seconds."""
    api = _api([_batch(1, []), _batch(2, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    coordinator.async_set_updated_data(first)
    api.get_hdmi.return_value = {"on": True, "lag_us": 167000}
    api.get_status.return_value = {
        "hdmi_delay": {"state": "held", "us": 165000},
        "curve_peak": 170,
    }
    coordinator._last_picture_delay_refresh = time.monotonic() - 15

    second = await coordinator._async_update_data()

    assert second["picture_delay"]["hdmi"]["lag_us"] == 167000
    assert second["picture_delay"]["status"]["curve_peak"] == 170
    assert api.get_hdmi.await_count == 2
    assert api.get_status.await_count == 2


async def test_input_signature_change_refreshes_picture_delay_immediately(
    hass: HomeAssistant,
):
    """An input signature change refreshes the pair without waiting 15 seconds."""
    changed = _batch(2, [])
    changed["state"]["fps"] = "23.976"
    api = _api([_batch(1, []), changed])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    coordinator.async_set_updated_data(first)
    api.get_hdmi.return_value = {"on": True, "lag_us": 180000}

    second = await coordinator._async_update_data()

    assert second["picture_delay"]["hdmi"]["lag_us"] == 180000
    assert api.get_hdmi.await_count == 2
    assert api.get_status.await_count == 2


async def test_webhook_triggers_fresh_picture_delay_pair(
    hass: HomeAssistant,
):
    """A webhook causes an immediate pair refresh even when polling is not due."""
    api = _api([_batch(1, []), _batch(2, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    coordinator.async_set_updated_data(first)
    api.get_hdmi.return_value = {"on": True, "lag_us": 172000}
    api.get_status.return_value = {
        "hdmi_delay": {"state": "held", "us": 170000},
        "curve_peak": 175,
    }

    coordinator.async_handle_webhook({"id": 2, "type": "playing"})
    coordinator.async_stop_webhook_tasks()
    second = await coordinator._async_update_data()

    assert second["picture_delay"]["hdmi"]["lag_us"] == 172000
    assert second["picture_delay"]["status"]["curve_peak"] == 175
    assert api.get_hdmi.await_count == 2
    assert api.get_status.await_count == 2


async def test_picture_delay_status_failure_never_publishes_partial_pair(
    hass: HomeAssistant,
):
    """A failed status half of the pair leaves delay unavailable until recovery."""
    api = _api([_batch(1, []), _batch(2, [])])
    api.get_status.side_effect = [
        TesseractVPConnectionError("status read failed"),
        {"hdmi_delay": {"state": "held", "us": 149773}},
        {"hdmi_delay": {"state": "held", "us": 149773}},
    ]
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    assert first["picture_delay"] is None

    coordinator._last_picture_delay_refresh = time.monotonic() - 15
    second = await coordinator._async_update_data()
    assert second["picture_delay"]["status"]["hdmi_delay"]["state"] == "held"




async def test_periodic_hdmi_failure_invalidates_previously_held_picture_delay(
    hass: HomeAssistant,
):
    """A later detail-read failure cannot leave a previously held value current."""
    api = _api([_batch(1, []), _batch(2, []), _batch(2, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    assert first["picture_delay"] is not None

    api.get_hdmi.side_effect = [
        TesseractVPConnectionError("periodic HDMI read failed"),
        {"on": True, "lag_us": 151586},
    ]
    coordinator._last_picture_delay_refresh = time.monotonic() - 15
    second = await coordinator._async_update_data()
    assert second["picture_delay"] is None

    coordinator._last_picture_delay_refresh = time.monotonic() - 15
    third = await coordinator._async_update_data()
    assert third["picture_delay"]["status"]["hdmi_delay"]["state"] == "held"



async def test_periodic_status_failure_invalidates_previously_held_picture_delay(
    hass: HomeAssistant,
):
    """A later status-read failure invalidates the paired delay snapshot."""
    api = _api([_batch(1, []), _batch(2, []), _batch(2, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    first = await coordinator._async_update_data()
    assert first["picture_delay"] is not None

    api.get_status.side_effect = [
        TesseractVPConnectionError("periodic status read failed"),
        {"hdmi_delay": {"state": "held", "us": 149773}},
    ]
    coordinator._last_picture_delay_refresh = time.monotonic() - 15
    second = await coordinator._async_update_data()
    assert second["picture_delay"] is None

    coordinator._last_picture_delay_refresh = time.monotonic() - 15
    third = await coordinator._async_update_data()
    assert third["picture_delay"]["status"]["hdmi_delay"]["state"] == "held"



async def test_pjlink_and_edid_are_cached_and_refreshed_as_supplementary_data(
    hass: HomeAssistant,
):
    """Diagnostics are polled on their own cadence and do not affect event state."""
    api = _api([_batch(1, []), _batch(2, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    coordinator._last_pjlink = -1_000_000
    coordinator._last_edid = -1_000_000

    first = await coordinator._async_update_data()
    assert first["state"]["playing"] == "yes"
    assert first["pjlink"]["ready"] is True
    assert first["edid"]["mode"] == 1
    api.get_pjlink.assert_awaited_once()
    api.get_edid.assert_awaited_once()
    coordinator.async_set_updated_data(first)

    second = await coordinator._async_update_data()
    assert second["pjlink"] == first["pjlink"]
    assert second["edid"] == first["edid"]
    api.get_pjlink.assert_awaited_once()
    api.get_edid.assert_awaited_once()


async def test_pjlink_and_edid_failures_keep_last_good_data_and_recover(
    hass: HomeAssistant,
):
    """A failed supplementary read retains its last snapshot and retries later."""
    api = _api([_batch(1, []), _batch(2, []), _batch(3, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    coordinator._last_pjlink = -1_000_000
    coordinator._last_edid = -1_000_000

    first = await coordinator._async_update_data()
    assert first["pjlink"]["ready"] is True
    assert first["edid"]["mode"] == 1
    coordinator.async_set_updated_data(first)

    api.get_pjlink.side_effect = [
        TesseractVPConnectionError("PJLink temporarily unavailable"),
        {"ready": False, "last": {"ms": 88}, "black": {"state": 2}},
    ]
    api.get_edid.side_effect = [
        TesseractVPConnectionError("EDID temporarily unavailable"),
        {"mode": 2, "applied": 0, "src": "receiver", "len": 256},
    ]

    coordinator._last_pjlink = None
    coordinator._last_edid = None
    failed = await coordinator._async_update_data()
    assert failed["pjlink"] == first["pjlink"]
    assert failed["edid"] == first["edid"]
    coordinator.async_set_updated_data(failed)

    coordinator._last_pjlink = None
    coordinator._last_edid = None
    recovered = await coordinator._async_update_data()
    assert recovered["pjlink"]["ready"] is False
    assert recovered["edid"]["applied"] == 0
    assert recovered["state"]["playing"] == "yes"



async def test_malformed_history_keeps_state_and_resynchronizes_without_dispatch(
    hass: HomeAssistant,
):
    """A malformed retained record cannot block state or leak partial events."""
    malformed = _batch(3, [2, 3])
    malformed["events"].insert(0, None)
    api = _api([_batch(1, []), malformed, _batch(4, [4])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    received = []
    hass.bus.async_listen(
        f"{DOMAIN}_event", lambda event: received.append(event.data)
    )

    await coordinator._async_update_data()
    second = await coordinator._async_update_data()
    await hass.async_block_till_done()

    assert second["state"]["playing"] == "yes"
    assert second["last"] == 3
    assert second["gap_detected"] is True
    assert coordinator._last_event_id == 3
    assert coordinator.update_interval.total_seconds() == 2
    assert received == []

    third = await coordinator._async_update_data()
    await hass.async_block_till_done()
    assert third["last"] == 4
    assert [item["event"]["id"] for item in received] == [4]


async def test_cursor_gap_suppresses_partial_event_dispatch(hass: HomeAssistant):
    """A retention gap uses the snapshot and does not fire partial history."""
    api = _api([_batch(1, []), _batch(70, [7, 8, 9]), _batch(71, [71])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    received = []
    hass.bus.async_listen(
        f"{DOMAIN}_event", lambda event: received.append(event.data)
    )

    await coordinator._async_update_data()
    gap_data = await coordinator._async_update_data()
    await hass.async_block_till_done()

    assert gap_data["state"]["playing"] == "yes"
    assert gap_data["gap_detected"] is True
    assert coordinator._last_event_id == 70
    assert coordinator.update_interval.total_seconds() == 2
    assert received == []

    await coordinator._async_update_data()
    await hass.async_block_till_done()
    assert [item["event"]["id"] for item in received] == [71]


async def test_webhook_timer_executes_refresh_on_event_loop(hass: HomeAssistant):
    """The delayed webhook callback actually schedules a coordinator refresh."""
    api = _api([_batch(1, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    coordinator.async_request_refresh = AsyncMock()

    coordinator.async_handle_webhook({"id": 9, "type": "playing"})
    await asyncio.sleep(0.3)
    await hass.async_block_till_done()

    coordinator.async_request_refresh.assert_awaited_once()
    coordinator.async_stop_webhook_tasks()


async def test_try_webhook_rule_payload_is_counted_and_requests_refresh(
    hass: HomeAssistant,
):
    """The documented rule-action delivery used by ?try=1 is accepted."""
    api = _api([_batch(1, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    coordinator.async_handle_webhook(
        {
            "rule": "Webhook test",
            "cube": "Living room Cube",
            "state": {"source": "org.xbmc.kodi", "playing": "yes"},
        }
    )

    assert coordinator.webhook_receipt_count == 1
    assert coordinator._picture_delay_refresh_requested is True
    coordinator.async_stop_webhook_tasks()


async def test_poll_does_not_overwrite_newer_action_status_readback(
    hass: HomeAssistant,
):
    """A poll begun before a service readback cannot publish its older status."""
    api = _api([_batch(1, [])])
    info_started = asyncio.Event()
    release_info = asyncio.Event()

    async def delayed_info():
        info_started.set()
        await release_info.wait()
        return {
            "input": {"width": 3840, "height": 2160},
            "output": {"width": 3840, "height": 2160},
        }

    api.get_info = AsyncMock(side_effect=delayed_info)
    api.get_status = AsyncMock(
        side_effect=[
            {"curve_peak": 100},
            {"curve_peak": 200},
        ]
    )
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    coordinator.async_set_updated_data({"status": {"curve_peak": 50}})

    poll = hass.async_create_task(coordinator._async_update_data())
    await info_started.wait()
    refreshed = await coordinator.async_refresh_status()
    assert refreshed["curve_peak"] == 200
    release_info.set()
    result = await poll

    assert result["status"]["curve_peak"] == 200


async def test_action_refresh_updates_scene_profile_and_hdmi_snapshots(
    hass: HomeAssistant,
):
    """Successful actions can refresh all affected read-only snapshots."""
    api = _api([_batch(1, [])])
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    coordinator.async_set_updated_data(
        {"status": {}, "hdmi": {}, "scenes": {}, "profiles": {}}
    )
    api.get_status.return_value = {"curve_peak": 220}
    api.get_hdmi.return_value = {"on": False, "lag_us": 150000}
    api.get_scenes.return_value = {"saved": True, "scenes": [{"name": "Updated"}]}
    api.get_profiles.return_value = {"map": {"film": "Updated"}}

    await coordinator.async_refresh_action_state(
        refresh_hdmi=True, refresh_scenes=True, refresh_profiles=True
    )

    assert coordinator.data["status"]["curve_peak"] == 220
    assert coordinator.data["hdmi"]["on"] is False
    assert coordinator.data["scenes"]["scenes"][0]["name"] == "Updated"
    assert coordinator.data["profiles"]["map"]["film"] == "Updated"


async def test_supplementary_endpoint_becomes_unavailable_and_recovers(
    hass: HomeAssistant,
):
    """Three consecutive /api/info failures hide only its dependent entities."""
    api = _api(
        [_batch(index, []) for index in range(1, 5)],
        info_error=TesseractVPConnectionError("temporary info failure"),
    )
    api.get_info.side_effect = [
        TesseractVPConnectionError("info failure 1"),
        TesseractVPConnectionError("info failure 2"),
        TesseractVPConnectionError("info failure 3"),
        {
            "input": {"width": 3840, "height": 2160},
            "output": {"width": 3840, "height": 2160},
        },
    ]
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    for index in range(3):
        coordinator._last_info = None
        await coordinator._async_update_data()
        assert coordinator.is_endpoint_available("info") is (index < 2)

    assert coordinator.is_endpoint_available("match") is True
    assert coordinator.is_endpoint_available("health") is True

    coordinator._last_info = None
    await coordinator._async_update_data()
    assert coordinator.is_endpoint_available("info") is True


async def test_endpoint_failure_counters_are_independent(hass: HomeAssistant):
    """A failed health endpoint does not affect match or playback availability."""
    api = _api([_batch(index, []) for index in range(1, 4)])
    api.get_health.side_effect = [
        TesseractVPConnectionError("health failure"),
        TesseractVPConnectionError("health failure"),
        TesseractVPConnectionError("health failure"),
    ]
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")

    for _ in range(3):
        coordinator._last_health = None
        data = await coordinator._async_update_data()

    assert data["state"]["playing"] == "yes"
    assert coordinator.is_endpoint_available("health") is False
    assert coordinator.is_endpoint_available("match") is True
    assert coordinator.is_endpoint_available("info") is True


async def test_signal_entity_availability_tracks_info_endpoint(
    hass: HomeAssistant,
):
    """The signal entity follows its own endpoint failure counter."""
    from custom_components.tesseract_vp.sensor import TesseractSignalSensor

    api = _api([_batch(index, []) for index in range(1, 4)])
    api.base_url = "http://192.0.2.20:8090"
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    coordinator.async_set_updated_data({"signal": None, "state": {}})
    entity = TesseractSignalSensor(
        coordinator, "entry-id", "input_resolution", "Input Resolution",
        "input", "resolution", None,
    )

    assert entity.available is True
    coordinator._record_endpoint_failure("info")
    coordinator._record_endpoint_failure("info")
    assert entity.available is True
    coordinator._record_endpoint_failure("info")
    assert entity.available is False

    coordinator._record_endpoint_success("info")
    assert entity.available is True
    assert coordinator.is_endpoint_available("match") is True
