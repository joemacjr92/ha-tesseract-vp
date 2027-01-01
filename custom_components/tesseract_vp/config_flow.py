"""Config flow for Tesseract VP."""
# ruff: noqa: I001  # Home Assistant and voluptuous imports are intentionally grouped.
from __future__ import annotations

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TesseractVPApi, TesseractVPError
from .const import DEFAULT_PORT, DOMAIN
from .events import parse_event_batch


class TesseractVPConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Tesseract VP."""

    VERSION = 1

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            api = TesseractVPApi(
                host, port, async_get_clientsession(self.hass)
            )
            try:
                device = await api.get_name()
                parse_event_batch(await api.get_events(0))
            except (TesseractVPError, ValueError):
                errors["base"] = "cannot_connect"
            else:
                await self.async_set_unique_id(f"{host}:{port}")
                self._abort_if_unique_id_configured()
                title = str(device.get("name") or f"Tesseract VP ({host})")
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
