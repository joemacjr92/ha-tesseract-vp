"""Config-entry migration tests."""
from __future__ import annotations

from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tesseract_vp import async_migrate_entry
from custom_components.tesseract_vp.const import DOMAIN


async def test_migration_removes_only_retired_load_preset_select(hass):
    """Remove the obsolete selector while preserving source-profile selectors."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Tesseract VP",
        data={"host": "127.0.0.1", "port": 8090},
        version=1,
    )
    entry.add_to_hass(hass)
    registry = er.async_get(hass)

    retired_entity_id = registry.async_get_or_create(
        "select",
        DOMAIN,
        f"{entry.entry_id}_load_preset",
        suggested_object_id="presets_load_preset",
    ).entity_id
    profile_entity_ids = {
        kind: registry.async_get_or_create(
            "select",
            DOMAIN,
            f"{entry.entry_id}_{kind}_profile",
            suggested_object_id=f"profiles_{kind}_profile",
        ).entity_id
        for kind in ("game", "hdmi", "film", "video", "sdr")
    }

    assert await async_migrate_entry(hass, entry)

    assert registry.async_get_entity_id(
        "select", DOMAIN, f"{entry.entry_id}_load_preset"
    ) is None
    for kind, entity_id in profile_entity_ids.items():
        assert registry.async_get_entity_id(
            "select", DOMAIN, f"{entry.entry_id}_{kind}_profile"
        ) == entity_id
    assert entry.version == 2


async def test_migration_is_safe_when_retired_selector_is_absent(hass):
    """Upgrade the config entry without requiring an orphan to exist."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Tesseract VP",
        data={"host": "127.0.0.1", "port": 8090},
        version=1,
    )
    entry.add_to_hass(hass)

    assert await async_migrate_entry(hass, entry)
    assert entry.version == 2
