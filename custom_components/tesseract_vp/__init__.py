"""Tesseract VP integration setup."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import TesseractVPApi
from .const import DOMAIN, PLATFORMS
from .coordinator import TesseractVPCoordinator
from .services import async_setup_services

type TesseractVPConfigEntry = ConfigEntry[TesseractVPCoordinator]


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
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(
    hass: HomeAssistant, entry: TesseractVPConfigEntry
) -> bool:
    """Unload a configured Tesseract VP."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok
