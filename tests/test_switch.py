"""HDMI switch action tests."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from homeassistant.exceptions import HomeAssistantError

from custom_components.tesseract_vp.api import TesseractVPConnectionError
from custom_components.tesseract_vp.coordinator import TesseractVPCoordinator
from custom_components.tesseract_vp.switch import TesseractHDMISwitch


@pytest.mark.parametrize(
    ("method_name", "enabled"),
    [("async_turn_on", True), ("async_turn_off", False)],
)
async def test_hdmi_switch_translates_api_errors(hass, method_name, enabled):
    """The switch exposes API failures as HomeAssistantError."""
    api = SimpleNamespace(
        base_url="http://192.0.2.20:8090",
        set_hdmi=AsyncMock(
            side_effect=TesseractVPConnectionError("connection refused")
        )
    )
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    switch = TesseractHDMISwitch(coordinator, "entry-id")

    with pytest.raises(HomeAssistantError, match="Unable to"):
        await getattr(switch, method_name)()

    api.set_hdmi.assert_awaited_once_with(enabled)


@pytest.mark.parametrize(
    ("method_name", "enabled"),
    [("async_turn_on", True), ("async_turn_off", False)],
)
async def test_hdmi_switch_refreshes_state_after_success(hass, method_name, enabled):
    """A successful HDMI write refreshes its readback without a full poll."""
    api = SimpleNamespace(
        base_url="http://192.0.2.20:8090", set_hdmi=AsyncMock()
    )
    coordinator = TesseractVPCoordinator(hass, api, "entry-id", "Test Tesseract")
    coordinator.async_refresh_action_state = AsyncMock()
    switch = TesseractHDMISwitch(coordinator, "entry-id")

    await getattr(switch, method_name)()

    api.set_hdmi.assert_awaited_once_with(enabled)
    coordinator.async_refresh_action_state.assert_awaited_once_with(
        refresh_hdmi=True
    )
