"""Webhook registration lifecycle tests."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from custom_components.tesseract_vp.__init__ import _async_remove_registered_webhook
from custom_components.tesseract_vp.api import TesseractVPConnectionError


@pytest.mark.asyncio
async def test_remote_webhook_cleanup_preserves_other_destinations():
    """Removing this integration URL must preserve unrelated webhooks."""
    own_url = "http://192.168.1.20:8123/api/webhook/ours"
    other_url = "http://192.168.1.30:8123/api/webhook/other"
    api = SimpleNamespace(
        get_webhooks=AsyncMock(return_value={"urls": [other_url, own_url]}),
        set_webhooks=AsyncMock(return_value={"ok": True}),
    )

    await _async_remove_registered_webhook(api, own_url, "entry-id")

    api.set_webhooks.assert_awaited_once_with([other_url])


@pytest.mark.asyncio
async def test_remote_webhook_cleanup_is_tolerant_when_cube_is_offline():
    """Entry removal remains possible when the Cube cannot be reached."""
    own_url = "http://192.168.1.20:8123/api/webhook/ours"
    api = SimpleNamespace(
        get_webhooks=AsyncMock(
            side_effect=TesseractVPConnectionError("connection refused")
        ),
        set_webhooks=AsyncMock(),
    )

    await _async_remove_registered_webhook(api, own_url, "entry-id")

    api.set_webhooks.assert_not_awaited()


@pytest.mark.asyncio
async def test_remote_webhook_cleanup_refuses_malformed_url_inventory():
    """An invalid response must not replace the Cube's URL list."""
    own_url = "http://192.168.1.20:8123/api/webhook/ours"
    api = SimpleNamespace(
        get_webhooks=AsyncMock(return_value={"urls": [own_url, 123]}),
        set_webhooks=AsyncMock(),
    )

    await _async_remove_registered_webhook(api, own_url, "entry-id")

    api.set_webhooks.assert_not_awaited()
