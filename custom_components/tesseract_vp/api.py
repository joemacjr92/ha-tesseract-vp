"""Async API client for Tesseract VP."""
from __future__ import annotations

import asyncio
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout


class TesseractVPError(Exception):
    """Base exception for Tesseract VP API errors."""


class TesseractVPConnectionError(TesseractVPError):
    """The Tesseract VP device could not be reached."""


class TesseractVPApi:
    """Small async client; all requests use Home Assistant's shared session."""

    def __init__(
        self, host: str, port: int, session: ClientSession, timeout: int = 8
    ) -> None:
        self.base_url = f"http://{host}:{port}"
        self._session = session
        self._timeout = ClientTimeout(total=timeout)
        self._request_lock = asyncio.Lock()

    async def _request(
        self, method: str, path: str, *, params: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Perform one serialized JSON API request."""
        async with self._request_lock:
            try:
                async with self._session.request(
                    method,
                    f"{self.base_url}{path}",
                    params=params,
                    timeout=self._timeout,
                ) as response:
                    response.raise_for_status()
                    payload = await response.json(content_type=None)
            except (ClientError, asyncio.TimeoutError, ValueError) as err:
                raise TesseractVPConnectionError(str(err)) from err

        if not isinstance(payload, dict):
            raise TesseractVPError(f"Expected a JSON object from {path}")
        if payload.get("ok") is False:
            raise TesseractVPError(
                str(payload.get("error") or payload.get("msg") or "API request failed")
            )
        return payload

    async def get_name(self) -> dict[str, Any]:
        return await self._request("GET", "/api/name")

    async def get_events(self, since: int) -> dict[str, Any]:
        return await self._request("GET", "/api/events", params={"since": since})

    async def get_info(self) -> dict[str, Any]:
        return await self._request("GET", "/api/info")

    async def get_hdmi(self) -> dict[str, Any]:
        return await self._request("GET", "/api/hdmi")

    async def get_health(self) -> dict[str, Any]:
        return await self._request("GET", "/api/health")

    async def set_hdmi(self, enabled: bool) -> dict[str, Any]:
        return await self._request(
            "POST", "/api/hdmi", params={"on": "1" if enabled else "0"}
        )
