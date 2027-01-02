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


def test_event_batch_rejects_non_increasing_event_ids():
    with pytest.raises(ValueError, match="strictly increasing"):
        parse_event_batch(_payload(2, [2, 1]))


def test_event_batch_rejects_invalid_state_values():
    payload = _payload(0, [])
    payload["state"]["playing"] = []
    with pytest.raises(ValueError, match="playing"):
        parse_event_batch(payload)
