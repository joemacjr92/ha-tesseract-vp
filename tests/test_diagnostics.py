"""Diagnostics tests for privacy-sensitive device and media paths."""
from __future__ import annotations

import pytest
from homeassistant.const import CONF_HOST, CONF_PORT
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tesseract_vp.const import DOMAIN
from custom_components.tesseract_vp.diagnostics import (
    async_get_config_entry_diagnostics,
)
from tests.test_home_assistant import _patch_api

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


async def test_diagnostics_redact_host_and_media_file_paths(hass, monkeypatch):
    """Diagnostics omit the configured host and API-reported media paths."""
    await _patch_api(monkeypatch)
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
