"""Config flow for Tesseract VP."""
# ruff: noqa: I001  # Home Assistant and voluptuous imports are intentionally grouped.
from __future__ import annotations

import ipaddress
import logging
import secrets

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TesseractVPApi, TesseractVPError
from .const import DEFAULT_PORT, DOMAIN
from .events import parse_event_batch

_LOGGER = logging.getLogger(__name__)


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

    async def async_step_reconfigure(self, user_input=None):
        """Allow the device address to change without replacing the HA device."""
        config_entry = self._get_reconfigure_entry()
        errors = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = user_input[CONF_PORT]
            new_unique_id = f"{host}:{port}"
            duplicate = next(
                (
                    entry
                    for entry in self.hass.config_entries.async_entries(DOMAIN)
                    if entry.entry_id != config_entry.entry_id
                    and entry.unique_id == new_unique_id
                ),
                None,
            )
            if duplicate is not None:
                errors["base"] = "already_configured"
            else:
                api = TesseractVPApi(
                    host, port, async_get_clientsession(self.hass)
                )
                try:
                    try:
                        device = await api.get_name()
                    except TesseractVPError:
                        device = {}
                    parse_event_batch(await api.get_events(0))
                except (TesseractVPError, ValueError):
                    errors["base"] = "cannot_connect"
                else:
                    coordinator = self.hass.data.get(DOMAIN, {}).get(
                        config_entry.entry_id
                    )
                    old_host = config_entry.data.get(CONF_HOST)
                    old_port = config_entry.data.get(CONF_PORT)
                    old_url = coordinator.webhook_url if coordinator else None
                    if old_url and (host != old_host or port != old_port):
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
                        except TesseractVPError as err:
                            # Reconfiguration should not be blocked by an
                            # offline old Cube; the obsolete URL is then a
                            # best-effort cleanup item for the user.
                            _LOGGER.warning(
                                "Unable to remove the old Tesseract VP webhook "
                                "during reconfiguration of %s: %s",
                                config_entry.entry_id,
                                err,
                            )
                    if not errors:
                        device_name = (
                            device.get("name") if isinstance(device, dict) else None
                        )
                        if not isinstance(device_name, str) or not device_name.strip():
                            device_name = None
                        title = str(device_name or f"Tesseract VP ({host})")
                        self.hass.config_entries.async_update_entry(
                            config_entry,
                            data={
                                **config_entry.data,
                                CONF_HOST: host,
                                CONF_PORT: port,
                            },
                            title=title,
                            unique_id=new_unique_id,
                        )
                        await self.hass.config_entries.async_reload(
                            config_entry.entry_id
                        )
                        return self.async_abort(reason="reconfigure_successful")

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_HOST, default=config_entry.data[CONF_HOST]
                ): str,
                vol.Optional(
                    CONF_PORT, default=config_entry.data[CONF_PORT]
                ): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
            }
        )
        return self.async_show_form(
            step_id="reconfigure", data_schema=schema, errors=errors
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
