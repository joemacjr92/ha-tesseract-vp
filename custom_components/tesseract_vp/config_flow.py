"""Config flow for Tesseract VP."""
# ruff: noqa: I001  # Home Assistant and voluptuous imports are intentionally grouped.
from __future__ import annotations

import ipaddress
import secrets

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TesseractVPApi, TesseractVPError
from .const import DEFAULT_PORT, DOMAIN
from .events import parse_event_batch


class TesseractVPConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tesseract VP."""

    VERSION = 2

    @staticmethod
    def async_get_options_flow(config_entry):
        return TesseractVPOptionsFlow()

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            api = TesseractVPApi(
                host, port, async_get_clientsession(self.hass)
            )
            try:
                # The device name is presentation metadata, not a capability
                # check. A reachable events endpoint is sufficient to identify
                # and initialize a usable integration entry.
                try:
                    device = await api.get_name()
                except TesseractVPError:
                    device = {}
                parse_event_batch(await api.get_events(0))
            except (TesseractVPError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(f"{host}:{port}")
                self._abort_if_unique_id_configured()
                device_name = (
                    device.get("name") if isinstance(device, dict) else None
                )
                if not isinstance(device_name, str) or not device_name.strip():
                    device_name = None
                title = str(device_name or f"Tesseract VP ({host})")
                return self.async_create_entry(
                    title=title,
                    data={CONF_HOST: host, CONF_PORT: port},
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST): str,
                vol.Optional(CONF_PORT, default=DEFAULT_PORT): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
            }
        )
        return self.async_show_form(
            step_id="user", data_schema=schema, errors=errors
        )



class TesseractVPOptionsFlow(config_entries.OptionsFlow):
    """Configure the optional local-only Home Assistant webhook endpoint."""

    async def async_step_init(self, user_input=None):
        errors = {}
        config_entry = self.config_entry
        if user_input is not None:
            host = user_input.get("webhook_host", "").strip()
            port = user_input["webhook_port"]
            if host:
                try:
                    address = ipaddress.ip_address(host)
                    if address.version != 4:
                        raise ValueError("IPv4 address required")
                except ValueError:
                    errors["webhook_host"] = "invalid_ip"
            if not errors:
                webhook_id = config_entry.options.get("webhook_id")
                if host and not webhook_id:
                    webhook_id = secrets.token_urlsafe(24)
                webhook_url = (
                    f"http://{host}:{port}/api/webhook/{webhook_id}"
                    if host
                    else None
                )
                coordinator = self.hass.data.get(DOMAIN, {}).get(
                    config_entry.entry_id
                )
                old_url = coordinator.webhook_url if coordinator else None
                if old_url and old_url != webhook_url:
                    try:
                        current = await coordinator.api.get_webhooks()
                        urls = current.get("urls", [])
                        if not isinstance(urls, list) or not all(
                            isinstance(item, str) for item in urls
                        ):
                            raise TesseractVPError(
                                "Cube returned an invalid webhook URL list"
                            )
                        remaining = [item for item in urls if item != old_url]
                        if remaining != urls:
                            await coordinator.api.set_webhooks(remaining)
                    except TesseractVPError:
                        errors["base"] = "cannot_connect"
                    else:
                        return self.async_create_entry(
                            title="",
                            data={
                                "webhook_host": host,
                                "webhook_port": port,
                                "webhook_id": webhook_id,
                                "webhook_url": webhook_url,
                            },
                        )
                else:
                    return self.async_create_entry(
                        title="",
                        data={
                            "webhook_host": host,
                            "webhook_port": port,
                            "webhook_id": webhook_id,
                            "webhook_url": webhook_url,
                        },
                    )

        schema = vol.Schema(
            {
                vol.Optional(
                    "webhook_host",
                    default=config_entry.options.get("webhook_host", ""),
                ): str,
                vol.Optional(
                    "webhook_port",
                    default=config_entry.options.get("webhook_port", 8123),
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            }
        )
        return self.async_show_form(
            step_id="init", data_schema=schema, errors=errors
        )
