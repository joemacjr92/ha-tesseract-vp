"""Tesseract VP integration setup."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TesseractVPApi, TesseractVPError
from .const import DOMAIN, PLATFORMS
from .coordinator import TesseractVPCoordinator
from .services import async_setup_services
from .webhooks import async_register_endpoint, async_unregister_endpoint

_LOGGER = logging.getLogger(__name__)

type TesseractVPConfigEntry = ConfigEntry[TesseractVPCoordinator]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


async def async_migrate_entry(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> bool:
    """Remove the retired action-only complete-preset selector."""
    if entry.version < 2:
        registry = er.async_get(hass)
        legacy_unique_id = f"{entry.entry_id}_load_preset"
        entity_id = registry.async_get_entity_id(
            "select", DOMAIN, legacy_unique_id
        )
        if entity_id is not None:
            registry.async_remove(entity_id)
        hass.config_entries.async_update_entry(entry, version=2)
    return True


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up the integration and register integration services."""
    await async_setup_services(hass)
    return True


async def async_setup_entry(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> bool:
    """Set up a configured Tesseract VP."""
    api = TesseractVPApi(
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        async_get_clientsession(hass),
    )
    coordinator = TesseractVPCoordinator(
        hass, api, entry.entry_id, entry.title
    )
    await coordinator.async_config_entry_first_refresh()
    async_register_endpoint(hass, entry, coordinator)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> None:
    """Reload after optional webhook endpoint settings change."""
    await hass.config_entries.async_reload(entry.entry_id)


async def _async_remove_registered_webhook(
    api: TesseractVPApi, url: str, entry_id: str
) -> None:
    """Remove only this integration's URL from the Cube."""
    try:
        current = await api.get_webhooks()
        urls = current.get("urls", [])
        if not isinstance(urls, list) or not all(
            isinstance(item, str) for item in urls
        ):
            _LOGGER.warning(
                "Cannot safely clean up the previous Tesseract VP webhook for %s: "
                "the Cube returned an invalid URL list",
                entry_id,
            )
            return
        remaining = [item for item in urls if item != url]
        if remaining != urls:
            await api.set_webhooks(remaining)
    except TesseractVPError as err:
        # Unload must remain possible when the Cube is offline. The stale URL
        # is reported so it can be removed manually or on a later setup.
        _LOGGER.warning(
            "Unable to remove the previous Tesseract VP webhook URL for %s: %s",
            entry_id,
            err,
        )


async def async_unload_entry(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> bool:
    """Unload a configured Tesseract VP."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator = hass.data[DOMAIN].pop(entry.entry_id)
        coordinator.async_stop_webhook_tasks()
        async_unregister_endpoint(hass, entry)
    return unload_ok


async def async_remove_entry(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> None:
    """Remove the remote webhook only when the config entry is deleted."""
    url = entry.options.get("webhook_url")
    if not url:
        return
    api = TesseractVPApi(
        entry.data[CONF_HOST],
        entry.data[CONF_PORT],
        async_get_clientsession(hass),
    )
    await _async_remove_registered_webhook(api, url, entry.entry_id)
