# Handoff: Home Assistant Tesseract VP Integration

**Repository:** joemacjr92/ha-tesseract-vp  
**Working branch:** feature-validation  
**Current phase:** Priority 1 monitoring expansion implemented; CI passed; live HA validation pending  
**Last confirmed implementation commit before this handoff update:** 5c99579b212c6b4202d9bbfce15742157b3a07ac  
**Latest successful CI run for Priority 1 code:** [53178073572](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53178073572) — pytest (29 passed), JSON validation, and Ruff.

- [Working branch](https://github.com/joemacjr92/ha-tesseract-vp/tree/feature-validation)
- [Handoff document](https://github.com/joemacjr92/ha-tesseract-vp/blob/feature-validation/docs/HANDOFF.md)

## 1. Goal and scope

Build and validate a native Home Assistant integration for Tesseract VP, initially focused on playback state, input/output signal information, automation-friendly entities, and a small set of useful controls.

The user approved Priority 1 monitoring expansion. The implementation now adds read-only processing status and audio-match polling, Picture Delay as a primary sensor, and selected signal/processing telemetry. Keep all work on `feature-validation`; do not merge, tag, or release without separate approval.

## 2. Repository and branch guardrails

- Continue development and validation on `feature-validation`.
- Treat the GitHub remote as authoritative.
- Keep `main` release-ready; do not merge or promote changes without explicit approval.
- Do not create a PR, merge, tag, publish, or release without explicit user approval.
- Do not make changes to the separate Unfolded Circle integration repository, `joemacjr92/uc-intg-tesseract`, unless explicitly requested.
- Make only the agreed changes. Do not broaden scope or make unrelated automation/configuration changes.

## 3. Implemented integration

The implementation under `custom_components/tesseract_vp` includes:

- Config flow for host and port (default 8090).
- Serialized async API client using Home Assistant's shared aiohttp session.
- Coordinator and event polling, including cursor handling/recovery.
- Playback sensors and expanded input/output signal sensors, including decoder, FEL, processing, output refresh rate, VIC, TMDS clock, trim, PQ sink and output mapping.
- Picture Delay sensor from `/api/hdmi` `lag_us / 1000`, with target delay, status delay, buffering/look-ahead, timing/lock, lip-sync, input format and HDCP details as attributes.
- Audio Match Delay sensor from read-only `/api/match` `ms`, with path, rate, sound format, measured flag, own delay, range, ready and test-playing attributes.
- Selected `/api/status` sensors: tone-mapping curve peak, scene-cut count, detected vertical bars and detected horizontal bars.
- Playback/status binary sensors.
- HDMI input switch.
- Automation services for scenes, presets, DTM presets, and profiles.
- Diagnostics with host and media-path redaction.
- Automated tests for API behavior, events, helpers, signal parsing, HA setup/config flow, coordinator behavior, services, HDMI switch, and diagnostics.

The coordinator polls `/api/events?since=N` every two seconds. Supplementary refreshes cover `/api/info` (30 s), `/api/hdmi` (15 s), `/api/status` (30 s), `/api/match` (30 s), and `/api/health` (60 s). All supplementary endpoint failures preserve the last successful snapshot and do not take event-backed playback entities offline.

The integration does not modify Tesseract webhooks, rules, profiles, scenes, or settings during setup. In particular, do not automatically write to `/api/webhooks`, which replaces the complete webhook URL list.

## 4. Automated validation

The latest successful GitHub Actions run covering the Priority 1 code is [53178073572](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53178073572):

- 29 automated tests passed.
- Ruff lint passed.
- JSON validation passed.

The tests include Home Assistant-level tests using mocked API responses. They verify integration behavior under controlled conditions, but they do not prove compatibility with every live firmware response or actual device behavior.

## 5. Live Home Assistant installation and testing

### Installation

The user is running Home Assistant OS and accessed its configuration share from Windows using:

```text
\\homeassistant\config
```

The integration was copied from the `feature-validation` branch into:

```text
/config/custom_components/tesseract_vp/
```

The user confirmed the folder layout, restarted Home Assistant, added **Tesseract VP** through Settings → Devices & services, and confirmed the integration connected and created entities, including the HDMI input switch.

### Confirmed live playback and event behavior

The user tested the integration while playing Xfinity content on a Fire TV Cube.

- Playback and signal sensors populated with live values.
- Pausing/stopping the stream caused the relevant frame-rate and input-signal values to drop/clear, and playback-related entities changed.
- Resuming playback restored the live signal and playback values.
- The user listened for `tesseract_vp_event` in Developer Tools → Events and confirmed that events arrive in Home Assistant.
- A real event was observed with `type: playing`, `value: 'no'`, `was: 'yes'`, and a nested state object. The nested state showed `playing: 'no'` while `watching: 'yes'`. Do not assume these flags are equivalent.
- The event included `entry_id` and the original event payload, as intended.

One observed paused/stopped-stream state had `paused: no` while `playing: no` and `watching: no`. The integration currently reflects the API's explicit `paused` value; it does not infer a paused state from lack of video. Treat the semantics as an item to validate, not as a confirmed defect.

### Current Tesseract VP address

The user corrected the device address during the HDMI test. The current address confirmed in this session is:

```text
10.0.0.12
```

Use port 8090 unless the user says it has changed. Do not reuse the older address `10.0.0.21`.

### HDMI switch test — behavior observed; follow-up deferred

The switch entity exists in Home Assistant. The code currently:

- Reads `coordinator.data["hdmi"]["on"]` using the shared boolean parser.
- Sends `POST /api/hdmi?on=1` or `POST /api/hdmi?on=0`.
- Requests a coordinator refresh after the command.

The user tested turning the HA switch On. The direct `GET http://10.0.0.12:8090/api/hdmi` response briefly changed to:

- `"on": 1`
- `"decoding": 1`
- `"stable": 1`
- `"hdr": "SDR"`
- `"timing": "genlock"`

A subsequent response returned to:

- `"on": 0`
- `"decoding": 0`
- `"stable": 0`

The app field remained `com.xfinity.cloudtvr.tenfoot`, and the player field was `tesseract`.

This proves the API command can temporarily change the reported state; it does not yet establish why the state returns to Off. A possible foreground/player-state dependency was discussed, but has not been independently verified against the exact firmware documentation or tested. **The user explicitly deferred further investigation of this HDMI behavior. Do not pursue it unless the user brings it back into scope.**

Do not label HDMI control as fully validated. Record it as a known, deferred behavior.

## 6. Previous validation plan (superseded)

The original live-validation plan below has been superseded by the user's explicit approval of the Priority 1 monitoring expansion. Do not treat its instruction to avoid feature expansion as current; the approved Priority 1 work is now implemented. Remaining next steps are CI verification and controlled live Home Assistant validation.

Historical plan:

1. **Review the current remote state.** Confirm the current `feature-validation` HEAD, inspect the latest `docs/HANDOFF.md`, README, integration files, tests, and CI results. Do not rely blindly on the commit identifiers in this document if the remote has advanced.
2. **Complete a live entity and diagnostics review.** Review actual entity IDs, names, states, attributes, availability, and HA logs. Identify any concrete mismatch between expected and observed behavior before proposing code changes.
3. **Validate the read-only data paths.** Compare actual `/api/events`, `/api/info`, and `/api/health` payloads with the implementation and parser assumptions. Preserve user privacy; do not request secrets or expose unnecessary device details.
4. **Validate automation services.** Plan controlled live checks of each existing service (scene, named preset, DTM preset, profile), one at a time, only after confirming the exact API behavior and the user's approval for each potentially disruptive test.
5. **Decide on remaining hardening.** Based on observed evidence, prioritize fixes and add regression tests. Do not invent defects or change behavior based solely on assumptions.
6. **Review readiness and documentation.** Once live validation is complete, summarize what is proven, what remains unverified, and what should be deferred. Ask before any PR, merge, tag, or release.

The HDMI switch behavior described above is explicitly deferred and is not part of the immediate next-step sequence unless the user reopens it.

## 7. Priority 1 monitoring expansion (implemented; validation pending)

The user approved the Priority 1 monitoring scope, emphasizing Picture Delay as the key value. Changes are on `feature-validation` only.

### New read-only API methods and polling
- Added `GET /api/status` and `GET /api/match` methods to the serialized API client.
- Coordinator polls `/api/status` and `/api/match` every 30 seconds. Existing `/api/hdmi` cadence remains 15 seconds.
- Last successful snapshots are retained if an ancillary endpoint fails.
- No POST/write calls were added for status or audio match.

### New and expanded entities
- **Picture delay**: `/api/hdmi` `lag_us` converted to milliseconds; this is the primary value because it matches the Tesseract UI's displayed Picture delay. Attributes include `/api/status` target/current delay, frames, held frames, runtime ahead, configured HDMI look-ahead (`params.hdmi_ahead`), timing/lock, lip-sync, input format and HDCP details.
- **Audio match delay**: `/api/match` `ms`, with path/rate/sound/measured/range and test state attributes. This is a distinct audio-match value, not picture delay or HTP-1 applied delay.
- **Processing telemetry**: tone-mapping curve peak, scene cuts, detected vertical bars and detected horizontal bars.
- **Signal detail**: input decoder/FEL/processing and output refresh rate/VIC/TMDS clock/trim/PQ sink/mapping.

The supplied live `/api/status` snapshot confirmed the mapping distinction: `params.hdmi_ahead = 1` is the configured HDMI look-ahead value, while `hdmi_delay.ahead = 2` is the runtime ahead value. Do not label them as the same measurement. The live `/api/hdmi` `lag_us = 151586` matched the UI's displayed picture delay of approximately 151.5 ms. A captured `/api/status` snapshot reported `hdmi_delay.us = 149773` and `target_us = 151625`; these are retained as supporting attributes, not substituted for the primary Picture delay state.

### Validation status
- Automated tests were expanded for API GET paths, coordinator polling, and Home Assistant entity states/attributes.
- GitHub Actions run 53178073572 completed successfully: 29 tests passed, Ruff passed, and JSON validation passed. This run covered all Priority 1 code and tests; the later handoff-only edit does not change runtime code.
- Live HA installation and entity validation are still pending for this expansion. The previous integration is already installed; the user will need to copy the updated integration files from `feature-validation` and restart HA before the new entities appear.
- Existing HDMI switch behavior remains deferred and untouched.
- HTP-1 automations remain out of scope; the integration only exposes Tesseract VP telemetry.

## 8. Relevant user environment and automation context

- Home Assistant OS is installed and accessible through the Windows Samba share.
- Tesseract VP current address confirmed in this session: `10.0.0.12:8090`.
- The user's home-theater chain includes an HTP-1 and Sony VPL-XW5000ES projector.
- The user already has a Tesseract webhook automation named **Tesseract VP Video Format**. Do not replace or modify it as part of integration validation.
- The Sony projector picture-mode automation should use `sensor.htp_1_video_hdr_status` as its HDR source of truth rather than the Symphony VP transfer/EOTF sensor, which can switch briefly.
- Do not make unrelated changes to existing Home Assistant automations while validating this integration.

## 9. Working style and mandatory approval gate

- Inspect the current remote repository, handoff, documentation, code, and tests before making recommendations.
- The remote is authoritative.
- Be concise, technically specific, and evidence-based.
- Proceed one step at a time during hands-on troubleshooting; wait for the user's result before giving the next action.
- Do not ask the user to repeat information already available here.
- Distinguish automated/mock test coverage from actual live Home Assistant and Tesseract VP validation.
- Diagnose from actual code, logs, API responses, and documentation before proposing code changes.
- Do not infer live-device success from passing CI.
- Do not investigate the deferred HDMI foreground/player behavior unless the user asks.
- Do not add CEC, IR, lens memory, aspect-ratio controls, or broader processing settings unless the user changes priorities.
- **Approval gate:** In the next chat, first inspect and summarize the current state, then present a prioritized next-step plan and ask for approval. Do not execute the plan, edit files, change Home Assistant, run live control tests, or otherwise move forward until the user explicitly agrees to the proposed next step.
- Even after approval, approval applies only to the agreed step; ask again before materially expanding scope or making repository-level changes such as PRs, merges, tags, or releases.

## 10. Current status summary

The native integration is installed and running in the user's actual Home Assistant OS environment. Live playback/signal sensor updates and delivery of `tesseract_vp_event` have been confirmed. Priority 1 monitoring expansion has now been implemented on `feature-validation`, adding Picture Delay, Audio Match Delay, selected processing telemetry, and expanded signal sensors. CI for the Priority 1 code is passing (29 tests, Ruff, JSON validation). Live HA installation and entity validation remain pending. The HDMI switch behavior remains deferred and untouched. No HTP-1 automation changes, PR, merge, tag, or release have been made.
