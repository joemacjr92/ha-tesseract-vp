# Handoff: Home Assistant Tesseract VP Integration

**Repository:** joemacjr92/ha-tesseract-vp  
**Working branch:** feature-validation  
**Status:** Initial implementation complete; repository CI passes. Not yet tested against the user's live Home Assistant or Tesseract VP device.

- [Working branch](https://github.com/joemacjr92/ha-tesseract-vp/tree/feature-validation)
- [Latest known CI run 53163410513](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53163410513)

## 1. Goal and scope

Build a native Home Assistant integration for Tesseract VP, initially focused on playback state, input/output signal information, automation-friendly entities, and a small set of useful controls.

The initial scope deliberately excludes deep video-processing controls such as calibration, LUT management, waveform/histogram tools, and broad image-processing settings. Validate the base integration against the actual system before expanding functionality.

## 2. Repository and branch guardrails

- Runtime implementation is on feature-validation.
- main remains the initial bootstrap/README branch; the integration has not been merged.
- No PR, merge, tag, or release has been created.
- The separate Unfolded Circle integration repository, joemacjr92/uc-intg-tesseract, was not modified. It is currently published as v0.3.0 and was used as a reference for API behavior and signal parsing.
- Do not merge, tag, publish, or release without explicit user approval.
- Treat the GitHub remote as authoritative.

## 3. Implemented integration

Files under custom_components/tesseract_vp:

- __init__.py, api.py, binary_sensor.py, config_flow.py, const.py
- coordinator.py, diagnostics.py, entity.py, events.py
- manifest.json, sensor.py, services.py, services.yaml
- signal_parser.py, signal_state.py, switch.py
- strings.json, translations/en.json

Other files include README.md, hacs.json, pyproject.toml, requirements_test.txt, .github/workflows/validate.yml, and tests for API behavior, event state/batches, helpers, and signal parsing.

### Configuration flow
- Host and port configuration; default port 8090.
- Uses the shared Home Assistant aiohttp session.
- Verifies the device with /api/name and /api/events?since=0.
- Validates the initial event response.
- Unique ID is based on host and port.

### Coordinator and event handling
- One coordinator per configured device.
- Polls /api/events?since=N every two seconds.
- Initial poll obtains the current snapshot and advances the cursor without replaying retained historical events.
- Handles cursor gaps and cursor reset/recovery, including device restarts.
- Fires Home Assistant bus event tesseract_vp_event with entry_id and the original event.
- Supplementary refresh intervals: /api/info every 30 seconds, /api/hdmi every 15 seconds, /api/health every 60 seconds.
- Supplementary endpoint failures are logged but do not take event-backed playback entities offline.
- Uses time.monotonic() for refresh interval calculations.
- Does not routinely poll /api/status.

### Playback sensors
- Source
- HDR format
- Output mode
- Aspect ratio
- Source resolution
- Frame rate

### Signal sensors parsed from /api/info
Input: resolution, frame rate, codec, HDR format, colour, gamut.  
Output: HDMI output mode, format, signal, colour, gamut.

### Binary sensors
- Playing
- Paused
- Watching
- ALLM
- Dynamic tone mapping
- Device problem, based on the /api/health problems list

### HDMI switch
- Reads state from /api/hdmi.
- Turns HDMI on/off with POST /api/hdmi?on=1|0.
- Requests a coordinator refresh after a command.

### Automation services
Device-selected services:
- tesseract_vp.run_scene
- tesseract_vp.load_preset
- tesseract_vp.load_dtm_preset (slots 1–3)
- tesseract_vp.set_profile (game, hdmi, film, video, sdr)

API methods are in api.py. Service errors are converted to HomeAssistantError.

Not implemented: CEC, IR, lens memory, and aspect-ratio controls.

### Diagnostics and setup safety
Diagnostics include coordinator data, host, port, event cursor, gap state, and available info/health/HDMI data.

The integration does not write webhook destinations, rules, profiles, scenes, or settings during setup. Scene and profile changes are explicit service calls. In particular, it does not automatically call /api/webhooks because that endpoint replaces the entire webhook URL list and could overwrite user-configured destinations.

## 4. API knowledge and design constraints

Implementation was informed by Tesseract VP API documentation discussed around 2026-12-29 and the existing UC integration.

Known API behavior:
- /api/events?since=N provides a monotonically increasing cursor and retained event history (last 64 events).
- /api/info provides input and output signal sections.
- /api/hdmi reports HDMI state; POST /api/hdmi?on=1|0 changes it.
- /api/health provides health/problem information.
- /api/name provides the device name.
- /api/scenes?run=NAME is invoked via POST.
- /api/presets accepts a POST form body such as action=load&name=...
- /api/preset?dtm=N retrieves DTM-only preset slots.
- /api/profiles accepts a POST form body such as kind=...&preset=...
- /api/webhooks replaces the complete webhook URL list; do not write to it automatically.
- /api/status, /api/info, and /api/cec may be more costly. The Cube handles requests serially, so avoid unnecessary frequent polling.

The UC integration's signal_parser.py and signal_state.py were useful references for /api/info parsing.

## 5. Automated validation completed

Latest known successful GitHub Actions run: 53163410513.

All three jobs passed:
- Tests: 17 passed
- Ruff lint
- JSON validation

This is repository-level validation, not a full Home Assistant integration test or live-device test. Current tests mainly cover API behavior, event handling, signal parsing, and helper conversions using stubs/pure parsing tests.

## 6. Next priorities

The next phase is validation and hardening, not feature expansion.

### Priority 1 — Install and smoke-test in Home Assistant
1. Install custom_components/tesseract_vp from feature-validation into the HA custom_components directory.
2. Restart Home Assistant.
3. Add the integration through Settings → Devices & services.
4. Confirm the config flow connects to the actual Tesseract VP host and port.
5. Confirm device/entity creation, entity IDs, names, states, and attributes.
6. Review HA logs for import, setup, coordinator, or entity errors.

This is a development branch, not a released integration.

### Priority 2 — Verify actual API payloads
On the real device, verify:
- /api/events?since=N payload shape, event IDs, and state values.
- Event-backed playback entities update correctly.
- /api/info input/output structure matches parser assumptions.
- /api/hdmi response shape and switch state.
- /api/health response shape, especially the problems list.
- Cursor gap and restart recovery behavior.

If actual responses differ from assumptions, capture them and update the parser and tests to match real firmware behavior.

### Priority 3 — Exercise controls and HA event bus
Test scene execution, named preset loading, DTM slots 1–3, supported profiles, HDMI off/on, and the tesseract_vp_event payload in HA Developer Tools → Events. Confirm service errors are clear and do not leave entities in misleading states.

### Priority 4 — Add Home Assistant-level tests
Consider pytest-homeassistant-custom-component and tests for:
- Integration setup and unload
- Config flow
- Entity creation and unique IDs
- Service registration and selectors
- Device registry lookup used by services.py
- Coordinator behavior under endpoint failures
- Diagnostics output

Review targets, not confirmed defects:
- services.py uses device registry config_entries to locate the coordinator; verify this against the actual HA runtime.
- Verify async_setup_services one-time registration behavior in a real HA lifecycle.
- parse_event_batch expects integer event IDs and scalar string/integer/float state values, rejecting booleans; confirm actual event payloads.
- parse_info expects input and output dictionaries, based on the UC parser.
- The problem binary sensor expects /api/health to expose a problems list.
- TesseractVPApi._request checks for a JSON response with "ok": false; confirm actual error response formats.
- Confirm Watching, Playing, and Paused semantics against actual playback transitions.

## 7. Relevant user environment and automation context

- Tesseract VP is part of a home-theater chain involving an HTP-1 and Sony VPL-XW5000ES projector.
- The user already has a Tesseract webhook automation named Tesseract VP Video Format.
- The Sony projector picture-mode automation should use sensor.htp_1_video_hdr_status as its HDR source of truth, rather than the Symphony VP transfer/EOTF sensor, which can switch briefly.
- The user has a Symphony adaptive lookahead automation driven by HTP-1 sample rate and a Symphony VP picture-delay sensor.
- Do not assume the current Tesseract VP IP address from older conversations; the user has used different addresses.
- Do not make unrelated changes to existing automations while validating this integration.

## 8. Working style

- Inspect the current remote repository and code before proposing changes.
- Be concise, technically specific, and evidence-based.
- Do not ask the user to repeat details already in this handoff.
- Avoid unnecessary diagnostic steps; first determine what can be verified from code, tests, API documentation, or repository tools.
- Do not infer live-device success from passing CI.
- Do not add CEC, IR, lens memory, aspect-ratio controls, or broader processing settings before base validation, unless the user changes priorities.
- Do not modify the separate UC integration.
- Do not merge to main, create a PR, tag, or publish a release without explicit approval.

## 9. Current status

The initial native Home Assistant integration is implemented on feature-validation, with playback/event handling, signal sensors, binary sensors, HDMI control, automation services, diagnostics, and passing repository CI. The critical next step is live Home Assistant and Tesseract VP validation, followed by HA-level tests and hardening.
