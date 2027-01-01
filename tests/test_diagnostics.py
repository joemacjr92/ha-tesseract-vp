"""Diagnostics tests for privacy-sensitive device and media paths."""
from __future__ import annotations

from unittest.mock import AsyncMock

import pytest
from homeassistant.const import CONF_HOST, CONF_PORT
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tesseract_vp.api import TesseractVPApi
from custom_components.tesseract_vp.const import DOMAIN
from custom_components.tesseract_vp.diagnostics import (
    async_get_config_entry_diagnostics,
)

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_diagnostics_redact_host_and_media_file_paths(hass, monkeypatch):
    """Diagnostics omit the configured host and API-reported media paths."""
    monkeypatch.setattr(
        TesseractVPApi,
        "get_events",
        AsyncMock(
            return_value={
                "last": 1,
                "state": {"source": "org.xbmc.kodi", "playing": "yes"},
                "events": [],
            }
        ),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_info",
        AsyncMock(
            return_value={
                "input": {"width": 3840, "height": 2160},
                "output": {"width": 3840, "height": 2160},
            }
        ),
    )
    monkeypatch.setattr(
        TesseractVPApi, "get_hdmi", AsyncMock(return_value={"on": True})
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_status",
        AsyncMock(return_value={"hdmi_delay": {}, "params": {}}),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_match",
        AsyncMock(return_value={"path": "hdmi", "ms": 0}),
    )
    monkeypatch.setattr(
        TesseractVPApi, "get_health", AsyncMock(return_value={"problems": []})
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_pjlink",
        AsyncMock(return_value={"ready": False, "last": {}, "black": {}}),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_edid",
        AsyncMock(return_value={"mode": 0, "applied": 0, "src": "receiver", "len": 0}),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_dtm_presets",
        AsyncMock(return_value={"slots": []}),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_presets",
        AsyncMock(return_value={"presets": []}),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_profiles",
        AsyncMock(return_value={"kind": "film", "map": {}}),
    )
    monkeypatch.setattr(
        TesseractVPApi,
        "get_scenes",
        AsyncMock(return_value={"saved": True, "scenes": []}),
    )
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Theater Tesseract",
        data={CONF_HOST: "192.0.2.20", CONF_PORT: 8090},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()

    coordinator = hass.data[DOMAIN][entry.entry_id]
    media_path = "/storage/movies/private-title.mkv"
    coordinator.data["info"]["input"]["file"] = media_path
    coordinator.data["signal"].raw_info["input"]["file"] = media_path

    diagnostics = await async_get_config_entry_diagnostics(hass, entry)

    assert diagnostics["entry"]["host"] != "192.0.2.20"
    assert diagnostics["coordinator"]["info"]["input"]["file"] != media_path
    assert (
        diagnostics["coordinator"]["signal"]["raw_info"]["input"]["file"]
        != media_path
    )
