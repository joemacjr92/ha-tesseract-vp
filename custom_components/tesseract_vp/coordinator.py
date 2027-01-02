"""Event-driven state coordinator for Tesseract VP."""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any

from homeassistant.core import HomeAssistant, callback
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
        self._webhook_refresh_cancel = None
        self._picture_delay_signature: tuple[Any, ...] | None = None
        self._last_picture_delay_refresh: float | None = None
        self._picture_delay_refresh_requested = False
        # Protect action-triggered readbacks from polls that began earlier.
        self._data_generations = {
            "status": 0, "picture_delay": 0, "profiles": 0,
            "hdmi": 0, "scenes": 0,
        }
        self._endpoint_failures = {
            endpoint: 0
            for endpoint in (
                "info", "hdmi", "status", "match", "dtm_presets",
                "presets", "profiles", "scenes", "health", "pjlink", "edid",
            )
        }
        self._endpoint_failure_threshold = 3

    def is_endpoint_available(self, endpoint: str) -> bool:
        """Return whether an endpoint has fewer than three consecutive failures."""
        return (
            self._endpoint_failures.get(endpoint, 0)
            < self._endpoint_failure_threshold
        )

    def _record_endpoint_success(self, endpoint: str) -> None:
        """Clear an endpoint's consecutive-failure count after a good read."""
        self._endpoint_failures[endpoint] = 0

    def _record_endpoint_failure(self, endpoint: str) -> None:
        """Count one failed read for the named endpoint."""
        self._endpoint_failures[endpoint] = self._endpoint_failures.get(endpoint, 0) + 1

    @property
    def webhook_receipt_count(self) -> int:
        """Number of valid webhook deliveries received by this endpoint."""
        return self._webhook_receipt_count

    def async_handle_webhook(self, event: dict[str, Any]) -> None:
        """Record a webhook receipt and coalesce its follow-up refresh."""
        event_type = event.get("type")
        event_id = event.get("id")
        # The /api/webhooks?try=1 diagnostic delivery uses the documented
        # rule-action shape rather than the event-history shape.
        is_rule_delivery = (
            isinstance(event.get("rule"), (str, int))
            and not isinstance(event.get("rule"), bool)
            and isinstance(event.get("cube"), str)
            and isinstance(event.get("state"), dict)
        )
        if event_type is None and is_rule_delivery:
            event_type = "rule"
        if not isinstance(event_type, str):
            return
        if event_type not in {"test", "rule"} and (
            isinstance(event_id, bool) or not isinstance(event_id, int)
        ):
            return
        if event_type == "rule" and not is_rule_delivery and (
            isinstance(event_id, bool) or not isinstance(event_id, int)
        ):
            return
        self._webhook_receipt_count += 1
        # Tesseract's webhook payload reports playback/picture-state changes,
        # not the measured HDMI lag itself. Use it to request an authoritative
        # paired /api/hdmi + /api/status refresh.
        if event_type != "test":
            self._picture_delay_refresh_requested = True
        if self._webhook_refresh_cancel is not None:
            self._webhook_refresh_cancel()
        @callback
        def _schedule_refresh(_now) -> None:
            """Schedule the refresh from Home Assistant's event-loop thread."""
            self._webhook_refresh_cancel = None
            self.hass.async_create_task(self.async_request_refresh())

        self._webhook_refresh_cancel = async_call_later(
            self.hass, 0.2, _schedule_refresh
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
        self._data_generations["status"] += 1
        self._data_generations["picture_delay"] += 1
        try:
            status = await self.api.get_status()
        except TesseractVPError:
            self._record_endpoint_failure("status")
            raise
        self._record_endpoint_success("status")
        data = dict(self.data or {})
        data["status"] = status
        self.async_set_updated_data(data)
        return status

    async def async_refresh_profiles(self) -> dict[str, Any]:
        """Refresh source-profile assignments immediately after a change."""
        self._data_generations["profiles"] += 1
        try:
            profiles = await self.api.get_profiles()
        except TesseractVPError:
            self._record_endpoint_failure("profiles")
            raise
        self._record_endpoint_success("profiles")
        data = dict(self.data or {})
        data["profiles"] = profiles
        self.async_set_updated_data(data)
        return profiles

    async def async_refresh_hdmi(self) -> dict[str, Any]:
        """Refresh HDMI switch state after a successful HDMI action."""
        self._data_generations["hdmi"] += 1
        try:
            hdmi = await self.api.get_hdmi()
        except TesseractVPError:
            self._record_endpoint_failure("hdmi")
            raise
        self._record_endpoint_success("hdmi")
        data = dict(self.data or {})
        data["hdmi"] = hdmi
        self.async_set_updated_data(data)
        return hdmi

    async def async_refresh_action_state(
        self,
        *,
        refresh_hdmi: bool = False,
        refresh_scenes: bool = False,
        refresh_profiles: bool = False,
    ) -> None:
        """Refresh relevant readback after a successful user action.

        The action itself has already succeeded. Readback failures are logged
        and left for the normal polling cycle rather than misreporting the
        action as failed.
        """
        try:
            await self.async_refresh_status()
        except TesseractVPError as err:
            _LOGGER.warning(
                "Action succeeded for %s, but status readback failed: %s",
                self.entry_id,
                err,
            )
        if refresh_hdmi:
            try:
                await self.async_refresh_hdmi()
            except TesseractVPError as err:
                _LOGGER.warning(
                    "HDMI action succeeded for %s, but HDMI readback failed: %s",
                    self.entry_id,
                    err,
                )
        if refresh_scenes:
            self._data_generations["scenes"] += 1
            try:
                scenes = await self.api.get_scenes()
            except TesseractVPError as err:
                self._record_endpoint_failure("scenes")
                _LOGGER.warning(
                    "Scene action succeeded for %s, but scene readback failed: %s",
                    self.entry_id,
                    err,
                )
            else:
                self._record_endpoint_success("scenes")
                data = dict(self.data or {})
                data["scenes"] = scenes
                self.async_set_updated_data(data)
        if refresh_profiles:
            try:
                await self.async_refresh_profiles()
            except TesseractVPError as err:
                _LOGGER.warning(
                    "Profile action succeeded for %s, but profile readback failed: %s",
                    self.entry_id,
                    err,
                )

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch events and selectively refresh ancillary API data."""
        now = time.monotonic()
        poll_generations = dict(self._data_generations)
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
            if not self._first_refresh and not device_restarted and not gap_detected:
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
            signature_changed = signature != self._picture_delay_signature
            if signature_changed:
                self._picture_delay_signature = signature

            refresh_picture_delay = (
                signature_changed
                or self._picture_delay_refresh_requested
                or self._last_picture_delay_refresh is None
                or now - self._last_picture_delay_refresh
                >= HDMI_REFRESH_INTERVAL.total_seconds()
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

            refreshed_keys: set[str] = set()

            # The live lag value and its diagnostic context are published as
            # one snapshot. Refresh it on input changes, webhook notifications,
            # and the regular HDMI refresh cadence. Webhooks are a fast trigger;
            # the periodic pair remains the fallback if a webhook is missed.
            if refresh_picture_delay:
                self._picture_delay_refresh_requested = False
                self._last_picture_delay_refresh = now
                data["picture_delay"] = None
                refreshed_keys.add("picture_delay")
                try:
                    paired_hdmi = await self.api.get_hdmi()
                except TesseractVPError as err:
                    self._record_endpoint_failure("hdmi")
                    _LOGGER.warning(
                        "Unable to read paired Tesseract VP picture delay for %s: %s",
                        self.entry_id,
                        err,
                    )
                else:
                    self._record_endpoint_success("hdmi")
                    data["hdmi"] = paired_hdmi
                    refreshed_keys.add("hdmi")
                    try:
                        paired_status = await self.api.get_status()
                    except TesseractVPError as err:
                        self._record_endpoint_failure("status")
                        _LOGGER.warning(
                            "Unable to read paired Tesseract VP status for %s: %s",
                            self.entry_id,
                            err,
                        )
                    else:
                        self._record_endpoint_success("status")
                        data["status"] = paired_status
                        refreshed_keys.add("status")
                        # The measured HDMI lag is valid independently of the
                        # delay controller's state (for example, "held" or
                        # "settling"). Do not gate publication on that state.
                        data["picture_delay"] = {
                            "hdmi": paired_hdmi,
                            "status": paired_status,
                            "signature": signature,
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
                    self._record_endpoint_success("info")
                    refreshed_keys.update({"info", "signal"})
                except (TesseractVPError, ValueError) as err:
                    self._record_endpoint_failure("info")
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP signal information for %s: %s",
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
                    self._record_endpoint_success("match")
                    refreshed_keys.add("match")
                except TesseractVPError as err:
                    self._record_endpoint_failure("match")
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
                    self._record_endpoint_success("dtm_presets")
                    refreshed_keys.add("dtm_presets")
                except TesseractVPError as err:
                    self._record_endpoint_failure("dtm_presets")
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
                    self._record_endpoint_success("presets")
                    refreshed_keys.add("presets")
                except TesseractVPError as err:
                    self._record_endpoint_failure("presets")
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP saved presets for %s: %s",
                        self.entry_id,
                        err,
                    )
                try:
                    data["profiles"] = await self.api.get_profiles()
                    self._record_endpoint_success("profiles")
                    refreshed_keys.add("profiles")
                except TesseractVPError as err:
                    self._record_endpoint_failure("profiles")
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
                    self._record_endpoint_success("scenes")
                    refreshed_keys.add("scenes")
                except TesseractVPError as err:
                    self._record_endpoint_failure("scenes")
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP saved scenes for %s: %s",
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
                    self._record_endpoint_success("health")
                    refreshed_keys.add("health")
                except TesseractVPError as err:
                    self._record_endpoint_failure("health")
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
                    self._record_endpoint_success("pjlink")
                    refreshed_keys.add("pjlink")
                except TesseractVPError as err:
                    self._record_endpoint_failure("pjlink")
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
                    self._record_endpoint_success("edid")
                    refreshed_keys.add("edid")
                except TesseractVPError as err:
                    self._record_endpoint_failure("edid")
                    _LOGGER.warning(
                        "Unable to refresh Tesseract VP EDID diagnostics for %s: %s",
                        self.entry_id,
                        err,
                    )

            # Merge refreshed fields into the latest published snapshot. The
            # generation check prevents an older poll from replacing a newer
            # action-triggered readback that completed while this poll awaited IO.
            latest_data = dict(self.data or {})
            for key, value in data.items():
                latest_data.setdefault(key, value)
            latest_data.update(
                {
                    "state": state,
                    "last": self._last_event_id,
                    "gap_detected": gap_detected,
                }
            )
            for key in refreshed_keys:
                if self._data_generations.get(key, 0) == poll_generations.get(key, 0):
                    latest_data[key] = data[key]
            return latest_data
        except (TesseractVPError, TypeError, ValueError) as err:
            raise UpdateFailed(f"Error communicating with Tesseract VP: {err}") from err
