"""Home Assistant-local webhook endpoint for Tesseract VP events."""
from __future__ import annotations

from aiohttp import web
from homeassistant.components import webhook
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .coordinator import TesseractVPCoordinator


def async_register_endpoint(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: TesseractVPCoordinator,
) -> str | None:
    """Register a local-only endpoint; this never changes the Cube URL list."""
    host = entry.options.get("webhook_host")
    port = entry.options.get("webhook_port", 8123)
    webhook_id = entry.options.get("webhook_id")
    if not host or not webhook_id:
        coordinator.webhook_url = entry.options.get("webhook_url")
        coordinator.webhook_endpoint_enabled = False
        return None

    async def handle(_hass: HomeAssistant, _webhook_id: str, request) -> web.Response:
        """Acknowledge promptly and schedule a coalesced coordinator refresh."""
        try:
            event = await request.json()
        except (ValueError, web.HTTPException):
            return web.Response(status=400, text="Invalid JSON")
        if not isinstance(event, dict):
            return web.Response(status=400, text="Expected an event object")
        coordinator.async_handle_webhook(event)
        return web.Response(status=200, text="OK")

    webhook.async_register(
        hass,
        "tesseract_vp",
        "Tesseract VP events",
        webhook_id,
        handle,
        allowed_methods=["POST"],
        local_only=True,
    )
    url = f"http://{host}:{port}/api/webhook/{webhook_id}"
    coordinator.webhook_url = url
    coordinator.webhook_endpoint_enabled = True
    return url


def async_unregister_endpoint(
    hass: HomeAssistant, entry: ConfigEntry
) -> None:
    """Remove the local endpoint on config-entry unload."""
    webhook_id = entry.options.get("webhook_id")
    if webhook_id:
        webhook.async_unregister(hass, webhook_id)
