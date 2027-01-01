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
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        data: dict[str, Any] | str | None = None,
    ) -> dict[str, Any]:
        """Perform one serialized JSON API request."""
        async with self._request_lock:
            try:
                async with self._session.request(
                    method,
                    f"{self.base_url}{path}",
                    params=params,
                    data=data,
                    timeout=self._timeout,
                ) as response:
                    response.raise_for_status()
                    payload = await response.json(content_type=None)
            except (ClientError, TimeoutError, ValueError) as err:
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

    async def get_status(self, *, lite: bool = False) -> dict[str, Any]:
        """Read processing and HDMI timing status without changing settings."""
        params = {"lite": 1} if lite else None
        return await self._request("GET", "/api/status", params=params)

    async def set_osd(self, visible: bool) -> dict[str, Any]:
        """Show or hide the on-screen display."""
        return await self._request(
            "POST", "/api/osd", params={"show": 1 if visible else 0}
        )

    async def send_key(self, code: int) -> dict[str, Any]:
        """Send a documented Android navigation key code."""
        return await self._request("POST", "/api/key", params={"code": code})


    async def set_aspect_shape(self, action: str) -> dict[str, Any]:
        """Set mixed-film aspect retention using a documented shape action."""
        if action not in {"follow", "lock", "toggle"}:
            raise ValueError(f"Unsupported aspect shape action: {action}")
        return await self._request(
            "POST", "/api/aspect", params={"shape": action}
        )

    async def get_match(self) -> dict[str, Any]:
        """Read the current source audio-match delay without changing settings."""
        return await self._request("GET", "/api/match")

    async def get_dtm_presets(self) -> dict[str, Any]:
        """Read the three named DTM-only preset slots."""
        return await self._request("GET", "/api/dtm-presets")

    async def get_presets(self) -> dict[str, Any]:
        """Read the names of saved complete presets."""
        return await self._request("GET", "/api/presets")

    async def get_profiles(self) -> dict[str, Any]:
        """Read source-kind to preset assignments."""
        return await self._request("GET", "/api/profiles")

    async def get_scenes(self) -> dict[str, Any]:
        """Read saved one-tap scenes."""
        return await self._request("GET", "/api/scenes")

    async def set_params(self, params: dict[str, int | float]) -> dict[str, Any]:
        """Update live processing parameters using the documented form body."""
        return await self._request(
            "POST",
            "/api/params",
            data={key: str(value) for key, value in params.items()},
        )

    async def get_webhooks(self) -> dict[str, Any]:
        """Read the complete configured webhook destination list."""
        return await self._request("GET", "/api/webhooks")

    async def set_webhooks(self, urls: list[str]) -> dict[str, Any]:
        """Replace the webhook list with the supplied newline-delimited URLs."""
        return await self._request("POST", "/api/webhooks", data="\n".join(urls))

    async def test_webhook(self, url: str) -> dict[str, Any]:
        """Ask the Cube to call one webhook URL without saving it."""
        return await self._request(
            "POST", "/api/webhooks", params={"try": "1"}, data=url
        )

    async def get_health(self) -> dict[str, Any]:
        return await self._request("GET", "/api/health")

    async def get_pjlink(self) -> dict[str, Any]:
        """Read PJLink projector telemetry without sending a PJLink command."""
        return await self._request("GET", "/api/pjlink")

    async def get_edid(self) -> dict[str, Any]:
        """Read EDID builder and receiver diagnostics without changing EDID."""
        return await self._request("GET", "/api/edid")

    async def set_hdmi(self, enabled: bool) -> dict[str, Any]:
        return await self._request(
            "POST", "/api/hdmi", params={"on": "1" if enabled else "0"}
        )

    async def run_scene(self, name: str) -> dict[str, Any]:
        """Run a saved one-tap scene."""
        return await self._request("POST", "/api/scenes", params={"run": name})

    async def load_preset(self, name: str) -> dict[str, Any]:
        """Load a complete saved preset."""
        return await self._request(
            "POST", "/api/presets", data={"action": "load", "name": name}
        )

    async def load_dtm_preset(self, slot: int) -> dict[str, Any]:
        """Load one of the three DTM-only preset slots."""
        return await self._request("GET", "/api/preset", params={"dtm": slot})

    async def set_profile(self, kind: str, preset: str) -> dict[str, Any]:
        """Assign a saved preset to a source kind."""
        return await self._request(
            "POST", "/api/profiles", data={"kind": kind, "preset": preset}
        )
