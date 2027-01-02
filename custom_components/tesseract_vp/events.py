"""Validation and cursor-gap detection for Tesseract event responses."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

EVENT_STATE_FIELDS = (
    "source",
    "playing",
    "hdr",
    "output",
    "aspect",
    "dtm",
    "res",
    "fps",
    "allm",
    "paused",
    "watching",
)


@dataclass(frozen=True)
class TesseractEventBatch:
    """One validated response from GET /api/events."""

    last: int
    state: dict[str, Any]
    events: tuple[dict[str, Any], ...]
    gap_detected: bool = False


def parse_event_batch(
    payload: Any, previous_cursor: int | None = None
) -> TesseractEventBatch:
    """Validate the response and detect gaps in the retained event window."""
    if not isinstance(payload, dict):
        raise ValueError("Tesseract events response must be a JSON object")

    last = payload.get("last")
    if isinstance(last, bool) or not isinstance(last, int) or last < 0:
        raise ValueError(
            "Tesseract events response 'last' must be a non-negative integer"
        )

    raw_events = payload.get("events")
    history_valid = isinstance(raw_events, list)
    if not history_valid:
        # The current-state snapshot and cursor remain useful even when the
        # retained-history collection is absent or malformed.
        raw_events = []

    # Validate the state snapshot independently from retained history. A
    # malformed history entry or collection makes the whole history batch
    # unsafe to dispatch, but must not discard an otherwise usable snapshot.
    state = payload.get("state")
    if not isinstance(state, dict):
        raise ValueError("Tesseract event response 'state' must be a JSON object")
    for field in EVENT_STATE_FIELDS:
        value = state.get(field)
        if value is not None and (
            isinstance(value, bool) or not isinstance(value, (str, int, float))
        ):
            raise ValueError(
                f"Tesseract event state field '{field}' must be a scalar value"
            )

    events: list[dict[str, Any]] = []
    event_ids: list[int] = []
    for event in raw_events:
        if not isinstance(event, dict):
            history_valid = False
            continue
        event_id = event.get("id")
        if isinstance(event_id, bool) or not isinstance(event_id, int) or event_id < 0:
            history_valid = False
            continue
        if event_id > last or (event_ids and event_id <= event_ids[-1]):
            history_valid = False
            continue
        event_ids.append(event_id)
        events.append(dict(event))

    # Never dispatch a partial or internally inconsistent history window.
    if not history_valid:
        events = []
        event_ids = []

    gap_detected = not history_valid
    if previous_cursor is not None:
        if (
            isinstance(previous_cursor, bool)
            or not isinstance(previous_cursor, int)
            or previous_cursor < 0
        ):
            raise ValueError(
                "Previous Tesseract event cursor must be a non-negative integer"
            )
        new_ids = [event_id for event_id in event_ids if event_id > previous_cursor]
        if last < previous_cursor:
            gap_detected = True
        elif last > previous_cursor:
            gap_detected = (
                not new_ids
                or new_ids[0] != previous_cursor + 1
                or new_ids[-1] != last
                or any(
                    right != left + 1
                    for left, right in zip(new_ids, new_ids[1:], strict=False)
                )
            )

    return TesseractEventBatch(
        last=last,
        state=dict(state),
        events=tuple(events),
        gap_detected=gap_detected,
    )
