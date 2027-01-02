"""Event-driven state coordinator for Tesseract VP."""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import TesseractVPApi, TesseractVPError
from .const import (
    DOMAIN,
    DTM_PRESETS_REFRESH_INTERVAL,
    EDID_REFRESH_INTERVAL,
    EVENT_POLL_INTERVAL,
    HDMI_REFRESH_INTERVAL,
    HEALTH_REFRESH_INTERVAL,
    INFO_REFRESH_INTERVAL,
    MATCH_REFRESH_INTERVAL,
    PJLINK_REFRESH_INTERVAL,
    PRESET_DATA_REFRESH_INTERVAL,
    STATUS_REFRESH_INTERVAL,
)
from .events import parse_event_batch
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
        self._last_status: float | None = None
        self._last_match: float | None = None
        self._last_health: float | None = None
        self._last_pjlink: float | None = None
        self._last_edid: float | None = None
        self._last_dtm_presets: float | None = None
        self._last_preset_data: float | None = None
        self._last_scenes: float | None = None
        self.webhook_url: str | None = None
        self.webhook_endpoint_enabled = False
        self._webhook_receipt_count = 0
        self._webhook_announced_ids: set[int] = set()
        self._webhook_last_receipt: float | None = None
        self._webhook_confirmed = False
        self._last_webhook_check: float | None = None
        self._webhook_refresh_cancel = None
        self._picture_delay_signature: tuple[Any, ...] | None = None
        self._picture_delay_retry_until: float | None = None

    def _set_event_poll_interval(self, seconds: int) -> None:
        """Change the coordinator's event polling cadence."""
        from datetime import timedelta

        self.update_interval = timedelta(seconds=seconds)
        reschedule = getattr(self, "_schedule_refresh", None)
        if callable(reschedule):
            reschedule()

    def async_handle_webhook(self, event: dict[str, Any]) -> None:
        """Record a webhook receipt and coalesce its follow-up refresh."""
        event_type = event.get("type")
        event_id = event.get("id")
        if not isinstance(event_type, str):
            return
        if event_type != "test" and (
            isinstance(event_id, bool) or not isinstance(event_id, int)
        ):
            return
        self._webhook_receipt_count += 1
        self._webhook_last_receipt = time.monotonic()
        if (
            isinstance(event_id, int)
            and not isinstance(event_id, bool)
            and event_id > self._last_event_id
        ):
            self._webhook_announced_ids.add(event_id)
        self._webhook_confirmed = True
        self._set_event_poll_interval(15)
        if self._webhook_refresh_cancel is not None:
            self._webhook_refresh_cancel()
        self._webhook_refresh_cancel = async_call_later(
            self.hass,
            0.2,
            lambda _now: self.hass.async_create_task(self.async_request_refresh()),
        )

    async def async_wait_for_webhook(self, previous_count: int, timeout: float) -> bool:
        """Wait briefly for a real endpoint receipt, not merely a Cube HTTP 200."""
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if self._webhook_receipt_count > previous_count:
                return True
            await asyncio.sleep(0.05)
        return self._webhook_receipt_count > previous_count

    def async_stop_webhook_tasks(self) -> None:
        """Cancel a queued webhook refresh during unload."""
        if self._webhook_refresh_cancel is not None:
            self._webhook_refresh_cancel()
            self._webhook_refresh_cancel = None

    async def async_refresh_status(self) -> dict[str, Any]:
        """Refresh status immediately after a user-initiated setting change."""
        try:
            status = await self.api.get_status()
        except TesseractVPError:
            self._last_status = None
            raise
        data = dict(self.data or {})
        data["status"] = status
        self._last_status = time.monotonic()
        self.async_set_updated_data(data)
        return status

    async def async_refresh_profiles(self) -> dict[str, Any]:
        """Refresh source-profile assignments immediately after a change."""
        profiles = await self.api.get_profiles()
        data = dict(self.data or {})
        data["profiles"] = profiles
        self.async_set_updated_data(data)
        return profiles

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch events and selectively refresh ancillary API data."""
        now = time.monotonic()
        try:
            previous_cursor = self._last_event_id
            batch = parse_event_batch(
                await self.api.get_events(previous_cursor),
                previous_cursor=None if self._first_refresh else previous_cursor,
            )
            state = batch.state
            events = batch.events
            last = batch.last
            device_restarted = last < previous_cursor
            gap_detected = batch.gap_detected

            new_events = [event for event in events if event["id"] > previous_cursor]
            scene_event = any(event.get("type") == "scene" for event in new_events)
            if self._webhook_confirmed and new_events:
                unannounced = any(
                    event["id"] not in self._webhook_announced_ids
                    for event in new_events
                )
                if (
                    unannounced
                    and self._webhook_last_receipt is not None
                    and now - self._webhook_last_receipt > 3.0
                ):
                    _LOGGER.warning(
                        "Tesseract VP webhook delivery appears incomplete for %s; "
                        "restoring two-second event polling",
                        self.entry_id,
                    )
                    self._webhook_confirmed = False
                    self._set_event_poll_interval(2)
            self._webhook_announced_ids.difference_update(
                event["id"] for event in new_events
            )

            if gap_detected:
                _LOGGER.warning(
                    "Tesseract VP event history gap or cursor reset for %s "
                    "(previous cursor %s, current cursor %s); "
                    "using current state snapshot",
                    self.entry_id,
                    previous_cursor,
                    last,
                )

            # The initial request may contain retained events. A reset cursor
            # establishes a new history baseline rather than replaying old events.
            if not self._first_refresh and not device_restarted:
                for event in events:
                    if event["id"] > previous_cursor:
                        self.hass.bus.async_fire(
                            f"{DOMAIN}_event",
                            {"entry_id": self.entry_id, "event": event},
                        )

            self._last_event_id = last
            self._first_refresh = False

            previous = self.data or {}
            signature = tuple(state.get(key) for key in ("source", "fps", "res", "hdr"))
            if signature != self._picture_delay_signature:
                self._picture_delay_signature = signature
                self._picture_delay_retry_until = now + 20.0
            retry_picture_delay = (
                self._picture_delay_retry_until is not None
                and now <= self._picture_delay_retry_until
            )
            data: dict[str, Any] = {
                "state": state,
                "last": self._last_event_id,
                "gap_detected": gap_detected,
                "info": previous.get("info", {}),
                "signal": previous.get("signal"),
                "hdmi": previous.get("hdmi", {}),
                "status": previous.get("status", {}),
                "picture_delay": previous.get("picture_delay"),
                "match": previous.get("match", {}),
                "health": previous.get("health", {}),
                "pjlink": previous.get("pjlink"),
                "edid": previous.get("edid"),
                "dtm_presets": previous.get("dtm_presets", {}),
                "presets": previous.get("presets", {}),
                "profiles": previous.get("profiles", {}),
                "scenes": previous.get("scenes", {}),
            }

            # Picture delay is meaningful only when /api/hdmi and /api/status
            # describe the same settled input mode. Never carry a stale pair
            # across a source-format transition or a failed paired read.
            if retry_picture_delay:
                data["picture_delay"] = None
                try:
                    paired_hdmi = await self.api.get_hdmi()
                    paired_status = await self.api.get_status()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to read paired Tesseract VP picture delay for %s: %s",
                        self.entry_id,
                        err,
                    )
                else:
                    data["hdmi"] = paired_hdmi
                    data["status"] = paired_status
                    self._last_hdmi = now
                    self._last_status = now
                    delay = paired_status.get("hdmi_delay", {})
                    if isinstance(delay, dict) and delay.get("state") == "held":
                        data["picture_delay"] = {
                            "hdmi": paired_hdmi,
                            "status": paired_status,
                            "signature": signature,
                        }
                        self._picture_delay_retry_until = None
                    elif now >= (self._picture_delay_retry_until or now):
                        self._picture_delay_retry_until = None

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
                    data["picture_delay"] = None
                    if (
                        self._picture_delay_retry_until is None
                        or now > self._picture_delay_retry_until
                    ):
                        self._picture_delay_retry_until = now + 20.0
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP HDMI state for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                self._last_status is None
                or now - self._last_status >= STATUS_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_status = now
                try:
                    data["status"] = await self.api.get_status()
                except TesseractVPError as err:
                    data["picture_delay"] = None
                    if (
                        self._picture_delay_retry_until is None
                        or now > self._picture_delay_retry_until
                    ):
                        self._picture_delay_retry_until = now + 20.0
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP processing status for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                self._last_match is None
                or now - self._last_match >= MATCH_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_match = now
                try:
                    data["match"] = await self.api.get_match()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP audio match for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                self._last_dtm_presets is None
                or now - self._last_dtm_presets
                >= DTM_PRESETS_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_dtm_presets = now
                try:
                    data["dtm_presets"] = await self.api.get_dtm_presets()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP DTM presets for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                self._last_preset_data is None
                or now - self._last_preset_data
                >= PRESET_DATA_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_preset_data = now
                try:
                    data["presets"] = await self.api.get_presets()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP saved presets for %s: %s",
                        self.entry_id,
                        err,
                    )
                try:
                    data["profiles"] = await self.api.get_profiles()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP source profiles for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                scene_event
                or self._last_scenes is None
                or now - self._last_scenes
                >= PRESET_DATA_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_scenes = now
                try:
                    data["scenes"] = await self.api.get_scenes()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP saved scenes for %s: %s",
                        self.entry_id,
                        err,
                    )

            if (
                self.webhook_url
                and self._webhook_confirmed
                and (
                    self._last_webhook_check is None
                    or now - self._last_webhook_check >= 180
                )
            ):
                self._last_webhook_check = now
                try:
                    webhook_data = await self.api.get_webhooks()
                    urls = webhook_data.get("urls", [])
                    if self.webhook_url not in urls:
                        _LOGGER.warning(
                            "Tesseract VP webhook URL was removed for %s; "
                            "restoring two-second event polling",
                            self.entry_id,
                        )
                        self._webhook_confirmed = False
                        self._set_event_poll_interval(2)
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to verify Tesseract VP webhook registration for %s: %s",
                        self.entry_id,
                        err,
                    )
                    self._webhook_confirmed = False
                    self._set_event_poll_interval(2)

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

            # PJLink GET exposes the Cube's cached projector connection and
            # last-response telemetry; it does not send a PJLink command.
            if (
                self._last_pjlink is None
                or now - self._last_pjlink >= PJLINK_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_pjlink = now
                try:
                    data["pjlink"] = await self.api.get_pjlink()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP PJLink diagnostics for %s: %s",
                        self.entry_id,
                        err,
                    )

            # EDID contains the raw receiver/builder blocks. Cache the compact
            # parsed entity view from this infrequent read; never publish the
            # raw EDID strings as entity attributes.
            if (
                self._last_edid is None
                or now - self._last_edid >= EDID_REFRESH_INTERVAL.total_seconds()
            ):
                self._last_edid = now
                try:
                    data["edid"] = await self.api.get_edid()
                except TesseractVPError as err:
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP EDID diagnostics for %s: %s",
                        self.entry_id,
                        err,
                    )

            return data
        except (TesseractVPError, TypeError, ValueError) as err:
            raise UpdateFailed(f"Error communicating with Tesseract VP: {err}") from err
