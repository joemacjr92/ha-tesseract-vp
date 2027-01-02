"""Tests for Tesseract event response validation and cursor recovery."""
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

_EVENTS_PATH = Path(__file__).parents[1] / "custom_components/tesseract_vp/events.py"
_SPEC = spec_from_file_location("tesseract_events", _EVENTS_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_EVENTS = module_from_spec(_SPEC)
sys.modules[_SPEC.name] = _EVENTS
_SPEC.loader.exec_module(_EVENTS)
parse_event_batch = _EVENTS.parse_event_batch


def _payload(last, event_ids):
    return {
        "last": last,
        "state": {"source": "org.xbmc.kodi", "playing": "yes", "hdr": "HDR10"},
        "events": [
            {"id": event_id, "type": "playing", "value": "yes"}
            for event_id in event_ids
        ],
    }


def test_event_batch_parses_current_state_and_events():
    batch = parse_event_batch(_payload(3, [1, 2, 3]), previous_cursor=0)

    assert batch.last == 3
    assert batch.state["hdr"] == "HDR10"
    assert [event["id"] for event in batch.events] == [1, 2, 3]
    assert batch.gap_detected is False


def test_event_batch_detects_retention_gap():
    batch = parse_event_batch(_payload(70, [7, 8, 9]), previous_cursor=5)

    assert batch.gap_detected is True


def test_event_batch_detects_cursor_reset():
    batch = parse_event_batch(_payload(2, [1, 2]), previous_cursor=40)

    assert batch.gap_detected is True


def test_event_batch_suppresses_non_increasing_event_ids():
    batch = parse_event_batch(_payload(2, [2, 1]), previous_cursor=0)

    assert batch.state["playing"] == "yes"
    assert batch.events == ()
    assert batch.gap_detected is True


def test_event_batch_rejects_invalid_state_values():
    payload = _payload(0, [])
    payload["state"]["playing"] = []
    with pytest.raises(ValueError, match="playing"):
        parse_event_batch(payload)



@pytest.mark.parametrize(
    "bad_event",
    [
        None,
        {"type": "playing"},
        {"id": -1, "type": "playing"},
        {"id": True, "type": "playing"},
        {"id": "2", "type": "playing"},
    ],
)
def test_malformed_history_does_not_discard_valid_state(bad_event):
    payload = _payload(3, [1, 2, 3])
    payload["events"][1] = bad_event

    batch = parse_event_batch(payload, previous_cursor=0)

    assert batch.state["playing"] == "yes"
    assert batch.last == 3
    assert batch.events == ()
    assert batch.gap_detected is True


@pytest.mark.parametrize("event_ids", [[1, 1], [2, 1], [1, 4]])
def test_inconsistent_history_is_suppressed_without_rejecting_state(event_ids):
    batch = parse_event_batch(_payload(3, event_ids), previous_cursor=0)

    assert batch.state["playing"] == "yes"
    assert batch.last == 3
    assert batch.events == ()
    assert batch.gap_detected is True


def test_unknown_event_type_with_valid_id_is_preserved():
    payload = _payload(1, [1])
    payload["events"][0]["type"] = "future_event_type"

    batch = parse_event_batch(payload, previous_cursor=0)

    assert batch.events[0]["type"] == "future_event_type"
    assert batch.gap_detected is False



@pytest.mark.parametrize("bad_events", [None, "not-a-list", {}])
def test_missing_or_invalid_history_collection_preserves_state(bad_events):
    """An unusable history collection is a gap, not a fatal snapshot error."""
    payload = _payload(4, [1, 2, 3, 4])
    payload["events"] = bad_events

    batch = parse_event_batch(payload, previous_cursor=0)

    assert batch.last == 4
    assert batch.state["playing"] == "yes"
    assert batch.events == ()
    assert batch.gap_detected is True


def test_missing_history_collection_can_recover_on_next_valid_batch():
    """After advancing the cursor over bad history, valid events resume."""
    payload = _payload(4, [1, 2, 3, 4])
    payload.pop("events")
    unusable = parse_event_batch(payload, previous_cursor=0)

    recovered = parse_event_batch(_payload(6, [5, 6]), previous_cursor=unusable.last)

    assert unusable.last == 4
    assert unusable.events == ()
    assert unusable.gap_detected is True
    assert [event["id"] for event in recovered.events] == [5, 6]
    assert recovered.gap_detected is False
