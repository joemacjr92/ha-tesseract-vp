"""Tests for the Tesseract VP HTTP client."""
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest

_API_PATH = Path(__file__).parents[1] / "custom_components/tesseract_vp/api.py"
_SPEC = spec_from_file_location("tesseract_api", _API_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_API = module_from_spec(_SPEC)
_SPEC.loader.exec_module(_API)
TesseractVPApi = _API.TesseractVPApi
TesseractVPError = _API.TesseractVPError
TesseractVPConnectionError = _API.TesseractVPConnectionError


class FakeResponse:
    """Minimal async response context manager."""

    def __init__(self, payload):
        self.payload = payload

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        return None

    def raise_for_status(self):
        return None

    async def json(self, content_type=None):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


class FakeSession:
    """Capture requests made by the API client."""

    def __init__(self, payload):
        self.payload = payload
        self.calls = []

    def request(self, method, url, *, params, data, timeout):
        self.calls.append((method, url, params, data))
        return FakeResponse(self.payload)


@pytest.mark.asyncio
async def test_events_request_uses_cursor_query():
    session = FakeSession({"last": 18, "state": {"playing": "yes"}, "events": []})
    api = TesseractVPApi("192.0.2.10", 8090, session)

    result = await api.get_events(17)

    assert result["last"] == 18
    assert session.calls == [
        ("GET", "http://192.0.2.10:8090/api/events", {"since": 17}, None)
    ]


@pytest.mark.asyncio
async def test_status_and_match_use_read_only_get_requests():
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.get_status()
    await api.get_match()

    assert session.calls == [
        ("GET", "http://cube.local:8090/api/status", None, None),
        ("GET", "http://cube.local:8090/api/match", None, None),
    ]


@pytest.mark.asyncio
async def test_dtm_presets_uses_read_only_get_request():
    session = FakeSession({"slots": [{"slot": 1, "name": "Cinema"}]})
    api = TesseractVPApi("cube.local", 8090, session)

    result = await api.get_dtm_presets()

    assert result["slots"][0]["name"] == "Cinema"
    assert session.calls == [
        ("GET", "http://cube.local:8090/api/dtm-presets", None, None)
    ]


@pytest.mark.asyncio
async def test_presets_and_profiles_use_read_only_get_requests():
    session = FakeSession({"presets": [{"name": "Cinema", "params": {}}]})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.get_presets()
    await api.get_profiles()

    assert session.calls == [
        ("GET", "http://cube.local:8090/api/presets", None, None),
        ("GET", "http://cube.local:8090/api/profiles", None, None),
    ]


@pytest.mark.asyncio
async def test_set_profile_posts_documented_form_fields():
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.set_profile("film", "Cinema")
    await api.set_profile("sdr", "")

    assert session.calls == [
        (
            "POST",
            "http://cube.local:8090/api/profiles",
            None,
            {"kind": "film", "preset": "Cinema"},
        ),
        (
            "POST",
            "http://cube.local:8090/api/profiles",
            None,
            {"kind": "sdr", "preset": ""},
        ),
    ]


@pytest.mark.asyncio
async def test_set_params_posts_form_encoded_parameter_values():
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.set_params({"target_nits": 150, "target_nits_hdr": 190})

    assert session.calls == [
        (
            "POST",
            "http://cube.local:8090/api/params",
            None,
            {"target_nits": "150", "target_nits_hdr": "190"},
        )
    ]


@pytest.mark.asyncio
async def test_hdmi_switch_posts_on_parameter():
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.set_hdmi(False)

    assert session.calls == [
        ("POST", "http://cube.local:8090/api/hdmi", {"on": "0"}, None)
    ]


@pytest.mark.asyncio
async def test_load_preset_uses_form_body():
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.load_preset("Cinema")

    assert session.calls == [
        ("POST", "http://cube.local:8090/api/presets", None,
         {"action": "load", "name": "Cinema"})
    ]


@pytest.mark.asyncio
async def test_run_scene_uses_query_parameter():
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.run_scene("Movie night")

    assert session.calls == [
        ("POST", "http://cube.local:8090/api/scenes", {"run": "Movie night"}, None)
    ]


@pytest.mark.asyncio
async def test_get_scenes_uses_read_only_request():
    session = FakeSession({"saved": True, "scenes": [{"name": "Movie night"}]})
    api = TesseractVPApi("cube.local", 8090, session)

    result = await api.get_scenes()

    assert result["scenes"][0]["name"] == "Movie night"
    assert session.calls == [
        ("GET", "http://cube.local:8090/api/scenes", None, None)
    ]


@pytest.mark.asyncio
async def test_webhook_list_posts_complete_newline_delimited_body():
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.get_webhooks()
    await api.set_webhooks([
        "http://192.0.2.5:8123/api/webhook/first",
        "http://192.0.2.6:8123/api/webhook/second",
    ])
    await api.test_webhook("http://192.0.2.5:8123/api/webhook/first")

    assert session.calls == [
        ("GET", "http://cube.local:8090/api/webhooks", None, None),
        (
            "POST",
            "http://cube.local:8090/api/webhooks",
            None,
            "http://192.0.2.5:8123/api/webhook/first\n"
            "http://192.0.2.6:8123/api/webhook/second",
        ),
        (
            "POST",
            "http://cube.local:8090/api/webhooks",
            {"try": "1"},
            "http://192.0.2.5:8123/api/webhook/first",
        ),
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", [["unexpected", "array"], "unexpected", 42, None])
async def test_rejects_non_object_json_response(payload):
    session = FakeSession(payload)
    api = TesseractVPApi("cube.local", 8090, session)

    with pytest.raises(TesseractVPError, match="Expected a JSON object"):
        await api.get_name()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("payload", "message"),
    [
        ({"ok": False, "error": "invalid setting"}, "invalid setting"),
        ({"ok": False, "msg": "request rejected"}, "request rejected"),
        ({"ok": False}, "API request failed"),
    ],
)
async def test_explicit_api_failure_raises_with_documented_message(payload, message):
    session = FakeSession(payload)
    api = TesseractVPApi("cube.local", 8090, session)

    with pytest.raises(TesseractVPError, match=message):
        await api.get_name()


@pytest.mark.asyncio
async def test_malformed_json_response_raises_connection_error():
    session = FakeSession(ValueError("invalid JSON"))
    api = TesseractVPApi("cube.local", 8090, session)

    with pytest.raises(TesseractVPConnectionError, match="invalid JSON"):
        await api.get_name()


@pytest.mark.asyncio
async def test_successful_object_response_is_returned_unchanged():
    payload = {"ok": True, "name": "Tesseract VP"}
    session = FakeSession(payload)
    api = TesseractVPApi("cube.local", 8090, session)

    result = await api.get_name()

    assert result == payload
    assert result is payload


@pytest.mark.asyncio
async def test_pjlink_and_edid_use_read_only_get_requests():
    """PJLink and EDID diagnostics use GET only; no device commands are sent."""
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    await api.get_pjlink()
    await api.get_edid()

    assert session.calls == [
        ("GET", "http://cube.local:8090/api/pjlink", None, None),
        ("GET", "http://cube.local:8090/api/edid", None, None),
    ]



@pytest.mark.asyncio
async def test_aspect_shape_posts_only_documented_actions():
    """Shape follow/lock/toggle use the documented /api/aspect query."""
    session = FakeSession({"ok": True})
    api = TesseractVPApi("cube.local", 8090, session)

    for action in ("follow", "lock", "toggle"):
        await api.set_aspect_shape(action)

    assert session.calls == [
        ("POST", "http://cube.local:8090/api/aspect", {"shape": action}, None)
        for action in ("follow", "lock", "toggle")
    ]

    with pytest.raises(ValueError):
        await api.set_aspect_shape("unexpected")
