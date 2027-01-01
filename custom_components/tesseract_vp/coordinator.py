"""Event-driven state coordinator for Tesseract VP."""
from __future__ import annotations

import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import TesseractVPApi, TesseractVPError
from .const import (
    DOMAIN,
    EVENT_POLL_INTERVAL,
    HDMI_REFRESH_INTERVAL,
    HEALTH_REFRESH_INTERVAL,
    INFO_REFRESH_INTERVAL,
)
from .signal_parser import parse_info

_LOGGER = logging.getLogger(__name__)


class TesseractVPCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Poll the event cursor and refresh slower-changing detail endpoints."""

    def __init__(
        self, hass: HomeAssistant, api: TesseractVPApi, entry_id: str, device_name: str
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry_id}",
            update_interval=EVENT_POLL_INTERVAL,
        )
        self.api = api
        self.entry_id = entry_id
        self.device_name = device_name
        self._last_event_id = 0
        self._first_refresh = True
        self._last_info: float | None = None
        self._last_hdmi: float | None = None
        self._last_health: float | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch events and selectively refresh ancillary API data."""
        now = time.monotonic()
        try:
            batch = await self.api.get_events(self._last_event_id)
            state = batch.get("state") or {}
            events = batch.get("events") or []
            last = int(batch.get("last", self._last_event_id))
            previous = self.data or {}

            # A reset cursor indicates that the Cube restarted. Its current
            # snapshot is authoritative; don't replay the retained old events.
            device_restarted = last < self._last_event_id
            new_events = [
                event
                for event in events
                if int(event.get("id", 0)) > self._last_event_id
            ]
            gap_detected = device_restarted
            if not self._first_refresh and last > self._last_event_id:
                new_ids = [int(event["id"]) for event in new_events]
                gap_detected = (
                    device_restarted
                    or not new_ids
                    or new_ids[0] != self._last_event_id + 1
                    or new_ids[-1] != last
                    or any(
                        right != left + 1
                        for left, right in zip(new_ids, new_ids[1:], strict=False)
                    )
                )
            if gap_detected:
                _LOGGER.warning(
                    "Tesseract VP event history gap or cursor reset for %s "
                    "(previous cursor %s, current cursor %s); "
                    "using current state snapshot",
                    self.entry_id,
                    self._last_event_id,
                    last,
                )

            # The initial request may contain the device's retained 64 events.
            # A reset cursor also establishes a new event history baseline.
            if not self._first_refresh and not device_restarted:
                for event in new_events:
                    self.hass.bus.async_fire(
                        f"{DOMAIN}_event",
                        {"entry_id": self.entry_id, "event": event},
                    )

            self._last_event_id = last
            self._first_refresh = False

            data: dict[str, Any] = {
                "state": state,
                "last": self._last_event_id,
                "gap_detected": gap_detected,
                "info": previous.get("info", {}),
                "signal": previous.get("signal"),
                "hdmi": previous.get("hdmi", {}),
                "health": previous.get("health", {}),
            }

            # These endpoints are supplementary. A failure must not make the
            # event-backed playback entities unavailable.
            if (
                self._last_info is None
                or now - self._last_info >= INFO_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_info = now
                try:
                    info = await self.api.get_info()
                    data["info"] = info
                    data["signal"] = parse_info(info)
                except (TesseractVPError, ValueError) as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP signal information for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                self._last_hdmi is None
                or now - self._last_hdmi >= HDMI_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_hdmi = now
                try:
                    data["hdmi"] = await self.api.get_hdmi()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP HDMI state for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                self._last_health is None
                or now - self._last_health >= HEALTH_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_health = now
                try:
                    data["health"] = await self.api.get_health()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP health for %s: %s",
                        self.entry_id,
                        err,
                    )

            return data
        except (TesseractVPError, TypeError, ValueError) as err:
            raise UpdateFailed(f"Error communicating with Tesseract VP: {err}") from err
