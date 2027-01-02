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
            await coordinator.async_refresh_action_state(refresh_scenes=True)
        except TesseractVPError as err:
            _raise_service_error("run the requested scene", err)

    async def load_preset(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data["device_id"])
        try:
            await coordinator.api.load_preset(call.data["name"])
            await coordinator.async_refresh_action_state()
        except TesseractVPError as err:
            _raise_service_error("load the requested preset", err)

    async def load_dtm_preset(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data["device_id"])
        try:
            await coordinator.api.load_dtm_preset(call.data["slot"])
            await coordinator.async_refresh_action_state()
        except TesseractVPError as err:
            _raise_service_error("load the requested DTM preset", err)

    async def register_webhook(call: ServiceCall) -> None:
        """Append the integration URL without replacing existing destinations."""
        coordinator = _get_coordinator(hass, call.data["device_id"])
        url = coordinator.webhook_url
        if not url or not coordinator.webhook_endpoint_enabled:
            raise HomeAssistantError(
                "Configure the optional Home Assistant webhook host in "
                "the integration options first"
            )
        try:
            current = await coordinator.api.get_webhooks()
            urls = current.get("urls", [])
            if not isinstance(urls, list) or not all(
                isinstance(item, str) for item in urls
            ):
                raise HomeAssistantError(
                    "Tesseract returned an invalid webhook URL list"
                )
            if url not in urls:
                await coordinator.api.set_webhooks([*urls, url])
            verified = await coordinator.api.get_webhooks()
        except TesseractVPError as err:
            _raise_service_error(
                "register the webhook without disturbing other URLs", err
            )
        if url not in verified.get("urls", []):
            raise HomeAssistantError(
                "Tesseract did not confirm the webhook URL after registration"
            )

    async def unregister_webhook(call: ServiceCall) -> None:
        """Remove only this integration's URL, preserving every other destination."""
        coordinator = _get_coordinator(hass, call.data["device_id"])
        url = coordinator.webhook_url
        if not url:
            raise HomeAssistantError("No Home Assistant webhook endpoint is configured")
        try:
            current = await coordinator.api.get_webhooks()
            urls = current.get("urls", [])
            if not isinstance(urls, list) or not all(
                isinstance(item, str) for item in urls
            ):
                raise HomeAssistantError(
                    "Tesseract returned an invalid webhook URL list"
                )
            remaining = [item for item in urls if item != url]
            if remaining != urls:
                await coordinator.api.set_webhooks(remaining)
            verified = await coordinator.api.get_webhooks()
        except TesseractVPError as err:
            _raise_service_error(
                "remove the integration webhook URL", err
            )
        if url in verified.get("urls", []):
            raise HomeAssistantError(
                "Tesseract still reports the integration webhook URL"
            )

    async def test_webhook(call: ServiceCall) -> None:
        """Test one URL and require a receipt at the local HA endpoint."""
        coordinator = _get_coordinator(hass, call.data["device_id"])
        url = coordinator.webhook_url
        if not url or not coordinator.webhook_endpoint_enabled:
            raise HomeAssistantError(
                "No active Home Assistant webhook endpoint is configured"
            )
        try:
            configured = await coordinator.api.get_webhooks()
        except TesseractVPError as err:
            _raise_service_error("verify the webhook registration before testing", err)
        if url not in configured.get("urls", []):
            raise HomeAssistantError(
                "Register this webhook URL on the Cube before testing delivery"
            )
        previous_receipts = coordinator.webhook_receipt_count
        try:
            result = await coordinator.api.test_webhook(url)
        except TesseractVPError as err:
            _raise_service_error("send the one-URL webhook test", err)
        if not await coordinator.async_wait_for_webhook(
            previous_receipts, 1.35
        ):
            detail = (
                result.get("say")
                or result.get("note")
                or "no webhook reached Home Assistant"
            )
            raise HomeAssistantError(
                "The Cube did not deliver the test to this integration "
                f"endpoint: {detail}"
            )

    async def set_profile(call: ServiceCall) -> None:
        coordinator = _get_coordinator(hass, call.data["device_id"])
        try:
            await coordinator.api.set_profile(
                call.data["kind"], call.data["preset"]
            )
            await coordinator.async_refresh_action_state(refresh_profiles=True)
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
        "register_webhook",
        register_webhook,
        schema=vol.Schema({vol.Required("device_id"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        "unregister_webhook",
        unregister_webhook,
        schema=vol.Schema({vol.Required("device_id"): cv.string}),
    )
    hass.services.async_register(
        DOMAIN,
        "test_webhook",
        test_webhook,
        schema=vol.Schema({vol.Required("device_id"): cv.string}),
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
