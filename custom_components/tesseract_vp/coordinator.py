"""Event-driven state coordinator for Tesseract VP."""
from __future__ import annotations

import logging
from datetime import datetime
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
        self._last_info: datetime | None = None
        self._last_hdmi: datetime | None = None
        self._last_health: datetime | None = None

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch events and selectively refresh ancillary API data."""
        now = datetime.now().astimezone()
        try:
            batch = await self.api.get_events(self._last_event_id)
            state = batch.get("state") or {}
            events = batch.get("events") or []
            last = int(batch.get("last", self._last_event_id))

            gap_detected = False
            if self._last_event_id and events:
                first_id = int(events[0].get("id", self._last_event_id + 1))
                gap_detected = first_id > self._last_event_id + 1
                if gap_detected:
                    _LOGGER.warning(
                        "Missed Tesseract VP event history for %s (cursor %s, "
                        "oldest returned %s); current state has been resynchronized",
                        self.entry_id,
                        self._last_event_id,
                        first_id,
                    )

            # The first request supplies a state snapshot and may include the
            # previous 64 events. Do not replay those historical events into HA.
            if not self._first_refresh:
                for event in events:
                    event_id = int(event.get("id", 0))
                    if event_id > self._last_event_id:
                        self.hass.bus.async_fire(
                            f"{DOMAIN}_event",
                            {"entry_id": self.entry_id, "event": event},
                        )

            self._last_event_id = max(self._last_event_id, last)
            self._first_refresh = False

            previous = self.data or {}
            data: dict[str, Any] = {
                "state": state,
                "last": self._last_event_id,
                "gap_detected": gap_detected,
            }

            if (
                self._last_info is None
                or (now - self._last_info).total_seconds()
                >= INFO_REFRESH_INTERVAL.total_seconds()
            ):
                data["info"] = await self.api.get_info()
                self._last_info = now
            else:
                data["info"] = previous.get("info", {})

            if (
                self._last_hdmi is None
                or (now - self._last_hdmi).total_seconds()
                >= HDMI_REFRESH_INTERVAL.total_seconds()
            ):
                data["hdmi"] = await self.api.get_hdmi()
                self._last_hdmi = now
            else:
                data["hdmi"] = previous.get("hdmi", {})

            if (
                self._last_health is None
                or (now - self._last_health).total_seconds()
                >= HEALTH_REFRESH_INTERVAL.total_seconds()
            ):
                data["health"] = await self.api.get_health()
                self._last_health = now
            else:
                data["health"] = previous.get("health", {})

            return data
        except (TesseractVPError, TypeError, ValueError) as err:
            raise UpdateFailed(f"Error communicating with Tesseract VP: {err}") from err
