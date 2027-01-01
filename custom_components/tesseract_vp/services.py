"""Home Assistant services for Tesseract VP."""
# ruff: noqa: I001  # Keep the voluptuous import grouped with HA service schemas.
from __future__ import annotations

import voluptuous as vol

from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr

from .api import TesseractVPError
from .const import DOMAIN


def _get_coordinator(hass: HomeAssistant, device_id: str):
    """Resolve a registered Tesseract device to its config-entry coordinator."""
    device = dr.async_get(hass).async_get(device_id)
    if device is None:
        raise HomeAssistantError("The selected Tesseract VP device was not found")

    for entry_id in device.config_entries:
        coordinator = hass.data.get(DOMAIN, {}).get(entry_id)
        if coordinator is not None:
            return coordinator

    raise HomeAssistantError(
        "The selected Tesseract VP device is not currently loaded"
    )


def _raise_service_error(action: str, err: TesseractVPError) -> None:
    """Convert API failures into a useful Home Assistant service error."""
    raise HomeAssistantError(f"Tesseract VP could not {action}: {err}") from err


async def async_setup_services(hass: HomeAssistant) -> None:
    """Register device-targeted scene and preset services."""
    if hass.services.has_service(DOMAIN, "run_scene"):
        return

    async def run_scene(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data["device_id"])
        try:
            await coordinator.api.run_scene(call.data["name"])
        except TesseractVPError as err:
            _raise_service_error("run the requested scene", err)

    async def load_preset(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data["device_id"])
        try:
            await coordinator.api.load_preset(call.data["name"])
        except TesseractVPError as err:
            _raise_service_error("load the requested preset", err)

    async def load_dtm_preset(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data["device_id"])
        try:
            await coordinator.api.load_dtm_preset(call.data["slot"])
        except TesseractVPError as err:
            _raise_service_error("load the requested DTM preset", err)

    async def set_profile(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data["device_id"])
        try:
            await coordinator.api.set_profile(
                call.data["kind"], call.data["preset"]
            )
        except TesseractVPError as err:
            _raise_service_error("update the source profile", err)

    hass.services.async_register(
        DOMAIN,
        "run_scene",
        run_scene,
        schema=vol.Schema(
            {
                vol.Required("device_id"): cv.string,
                vol.Required("name"): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "load_preset",
        load_preset,
        schema=vol.Schema(
            {
                vol.Required("device_id"): cv.string,
                vol.Required("name"): cv.string,
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "load_dtm_preset",
        load_dtm_preset,
        schema=vol.Schema(
            {
                vol.Required("device_id"): cv.string,
                vol.Required("slot"): vol.All(vol.Coerce(int), vol.Range(min=1, max=3)),
            }
        ),
    )
    hass.services.async_register(
        DOMAIN,
        "set_profile",
        set_profile,
        schema=vol.Schema(
            {
                vol.Required("device_id"): cv.string,
                vol.Required("kind"): vol.In(
                    ["game", "hdmi", "film", "video", "sdr"]
                ),
                vol.Required("preset"): cv.string,
            }
        ),
    )
