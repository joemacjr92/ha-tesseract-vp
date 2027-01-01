# Handoff: Tesseract VP Home Assistant Integration

**Repository:** joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation`  
**Current phase:** Initial-release monitoring implementation live-verified; Device Problem health-state correction implemented and CI-validated; feature expansion planning underway.  
**Current branch HEAD before this handoff update:** `611aabdea620dc391197a9ec81040d4d5575a123`  
**Latest successful CI run:** [Run #92 — 53181741427](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53181741427)

- [Working branch](https://github.com/joemacjr92/ha-tesseract-vp/tree/feature-validation)
- [Handoff document](https://github.com/joemacjr92/ha-tesseract-vp/blob/feature-validation/docs/HANDOFF.md)

## 1. Project goal and scope

Build a reliable native Home Assistant integration for Tesseract VP. The immediate goal is a useful, well-documented initial release covering playback state, input/output signal information, processing telemetry, and carefully selected controls/services.

This project is focused on the Home Assistant integration itself.

**Out of scope:** HTP-1 integration or automation work, changes to existing Home Assistant automations, and work on the separate Unfolded Circle integration. Do not add CEC, IR, lens memory, aspect-ratio controls, calibration/LUT features, or other broad controls unless the user explicitly changes scope.

## 2. Repository and branch guardrails

- Work only on `feature-validation` for development and validation.
- GitHub remote is authoritative.
- Keep `main` release-ready and untouched until the user explicitly approves promotion.
- Do not create a PR, merge, tag, publish, or release without separate explicit approval.
- Do not change the separate repository `joemacjr92/uc-intg-tesseract`.
- Do not edit the user's Home Assistant configuration or automations as part of integration development.
- Make only the agreed changes. Ask before materially expanding scope.

## 3. Current implementation

The integration package is `custom_components/tesseract_vp`.

### Configuration and connectivity

- UI config flow accepts host and port (default 8090), checks the device name and validates an initial event response, and prevents duplicate host/port entries.
- Async API client uses Home Assistant's shared aiohttp session.
- API requests are serialized because Tesseract VP handles one request at a time.
- Event coordinator polls `/api/events?since=N` every 2 seconds and refreshes supplementary endpoints independently.
- Supplementary refresh intervals: `/api/info` 30 s, `/api/hdmi` 15 s, `/api/status` 30 s, `/api/match` 30 s, `/api/health` 60 s.
- Supplementary endpoint failures retain the last successful snapshots and do not take event-backed playback entities offline.
- Initial event history is not replayed into Home Assistant. Cursor gaps and resets are detected and logged; current state is used to resynchronize.
- Home Assistant event bus event: `tesseract_vp_event`, with `entry_id` and the original event object.

### Entity inventory

Current code defines **32 sensors, 6 binary sensors, and 1 switch** per configured device.

**Playback/event sensors (6):** Source, HDR format, Output mode, Aspect ratio, Source resolution, Frame rate.

**Input/output signal sensors (20):** Input resolution, input frame rate, codec, decoder, FEL, processing, HDR format, colour and gamut; HDMI output mode, output format, signal, colour, gamut, refresh rate, VIC, TMDS clock, trim, PQ sink and output mapping.

**Processing/HDMI telemetry sensors (6):** Picture delay, Audio match delay, Tone mapping peak, Scene cuts, Detected vertical bars, Detected horizontal bars.

**Binary sensors (6):** Playing, Paused, Watching, ALLM, Dynamic tone mapping, Device problem.

**Switch (1):** HDMI input.

### Controls and services

- HDMI input switch uses `GET /api/hdmi` for state and `POST /api/hdmi?on=1|0` for control.
- `tesseract_vp.run_scene`
- `tesseract_vp.load_preset`
- `tesseract_vp.load_dtm_preset`
- `tesseract_vp.set_profile`

Services target a configured Tesseract VP device. They invoke API write/control operations; do not run live service calls without explicit user approval.

Setup does not write to Tesseract webhooks, rules, profiles, scenes, or settings. In particular, never automatically call `POST /api/webhooks`, because it replaces the entire configured webhook URL list.

### Diagnostics and metadata

- Diagnostics include coordinator and entry data and redact the configured host and media-file paths.
- Integration manifest currently reports version `0.1.0`.
- `hacs.json` declares Home Assistant `2025.1.0`.
- Config flow translations are present in `strings.json` and `translations/en.json`.

## 4. Live Home Assistant validation — confirmed

The user installed the current `feature-validation` integration into Home Assistant OS using the Samba configuration share:

```text
\\homeassistant\config\custom_components\tesseract_vp
```

The integration was restarted, loaded, and created its entities successfully. This was a live installation of the current Priority 1 implementation.

### Live entity verification

- Playback and signal entities populated.
- The user confirmed that playback/signal state changes update as content changes.
- The user observed `tesseract_vp_event` events arriving in Home Assistant Developer Tools.
- Processing telemetry and new signal entities populated with live values.
- Picture Delay showed **151.6 ms**, matching Tesseract's UI and the supplied `/api/hdmi` `lag_us` value (151586 µs, or 151.586 ms).
- Audio Match Delay showed **0.0 ms** with `path=hdmi`, `rate=24`, `sound=truehd`, `measured=true`, `ready=true`, and a 0–300 ms range.

### Picture Delay attributes confirmed live

- `target_delay_ms: 151.6`
- `status_delay_ms: 151.6`
- `delay_frames: 3.64`
- `held_frames: 2`
- `runtime_ahead_frames: 2`
- `configured_hdmi_lookahead_frames: 1`
- `configured_ahead_frames: 2`
- `timing: genlock`
- `lock: locked`
- `lip_sync: 1`

Important distinction: `configured_hdmi_lookahead_frames` comes from `params.hdmi_ahead`; `runtime_ahead_frames` comes from `hdmi_delay.ahead`. Do not conflate configured HDMI look-ahead with runtime buffering.

### Audio Match Delay attributes confirmed live

- `path: hdmi`
- `rate: 24`
- `sound: truehd`
- `measured: true`
- `own_ms: 0`
- `minimum_ms: 0`
- `maximum_ms: 300`
- `ahead: false`
- `ready: true`
- `test_playing: false`

This is Tesseract's own audio-match value. Keep it as integration telemetry; do not turn this project into HTP-1 automation work.

### Playback flag semantics

A real event was observed with `playing: no` while `watching: yes`. Another stopped/paused state showed `paused: no` while `playing: no` and `watching: no`. Do not assume `playing`, `paused`, and `watching` are interchangeable. Preserve the API's explicit values unless Tesseract's API contract establishes different semantics.

### Current Tesseract VP address

The current device address confirmed in this project is `10.0.0.12:8090`. Do not reuse older addresses such as `10.0.0.21`.

### HDMI switch — explicitly deferred

The switch entity exists and invokes the API, but the user's previous live test showed the reported HDMI state briefly change and then return to Off. The cause and expected firmware behavior were not established. The user explicitly deferred further investigation.

Do not investigate or modify this behavior unless the user brings it back into scope. Do not describe the switch as fully live-validated. Its inclusion in the initial release remains a scope decision.

## 5. Automated validation

The current branch head before this handoff update is `611aabdea620dc391197a9ec81040d4d5575a123`. GitHub Actions run [#92](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53181741427) completed successfully. Ruff, pytest, and JSON validation all passed on the latest commit.

The validation workflow currently runs:
- Ruff lint.
- Pytest using mocked Home Assistant/API behavior.
- JSON syntax validation for the integration manifest and translation files.

The latest successful run includes the new Device Problem lifecycle test. Coverage includes API request construction, event parsing/cursor recovery, coordinator behavior, signal parsing, HA setup/config flow/entities, service invocation, switch invocation, diagnostics redaction, and the health-state lifecycle.

Automated tests are not a substitute for live device validation. CI currently does not run Home Assistant Hassfest or HACS validation.

## 6. Initial-release audit findings

The current implementation was reviewed across the API client, config flow, coordinator, entity platforms, services, diagnostics, tests, README, manifest, HACS metadata, and CI workflow.

These findings have been updated as work is completed. The Device Problem correction is implemented; the remaining items below are still proposed work unless explicitly approved.

### A. Device Problem sensor — corrected and validated

The Device Problem sensor previously treated missing health data as an empty problem list, incorrectly reporting healthy when the first `/api/health` request failed.

**Implemented on `feature-validation`:** `is_on` now returns `None` when the health payload or its `problems` list is missing or malformed. A valid empty list remains Off/healthy; a nonempty list remains On/problem detected. Existing entity identity, attributes, and supplementary-endpoint failure behavior are preserved.

Added an HA-level lifecycle test covering initial health failure (Unknown), recovery (Off), a reported problem (On), and clearing the problem (Off). The integration and event-backed playback entities remain available during supplementary health failures.

### B. Review entity value semantics and metadata

The live entity list included an Input frame rate of `0.0 fps` while other signal information was populated. This may be the API's intended value, but the meaning should be confirmed before deciding whether zero means a real measurement or no signal.

Review:
- Unknown/missing values versus numeric zero.
- Units and precision.
- State classes/device classes where appropriate.
- Entity names, icons, unique IDs, and attributes.
- Whether high-detail telemetry belongs in primary entity state or attributes.

Do not change entity IDs casually after users may have built automations around them.

### C. Complete service testing and API contract review

All four services are implemented, but current Home Assistant-level service testing demonstrates `run_scene`; API unit tests cover request construction for some methods, not the complete service lifecycle and error paths.

**Recommendation:** add HA-level tests for each service, invalid parameters, device resolution failures, API errors, and the empty-preset profile-clearing case. Confirm each endpoint and HTTP method against authoritative Tesseract API documentation before calling it release-ready. Do not issue live write operations without user approval.

### D. HDMI switch release decision

The switch's live behavior remains inconclusive and investigation is deferred. Decide whether it should be excluded/disabled for the initial release or retained with clearly documented limitations. Do not silently claim it is reliable.

### E. README needs correction

The README documents `run_scene`, `load_preset`, `load_dtm_preset`, and `set_profile`, but its limitations section also says scenes and profiles are not exposed as services. Reconcile this contradiction and make the feature/limitation list accurate.

### F. Release metadata and validation are incomplete

- Manifest version is currently `0.1.0`.
- The only workflow currently present is `.github/workflows/validate.yml`; there is no dedicated release workflow.
- CI runs Ruff, pytest, and JSON parsing, but not Hassfest or HACS validation.
- README describes early development and gives a development-copy installation path; user-facing installation/configuration and supported-version documentation need a release-quality review.
- Review the config flow and integration metadata against current Home Assistant conventions, including the declared minimum supported Home Assistant version.

Do not add a release workflow, change versions, tag, or publish without explicit approval.

## 7. Proposed initial-release roadmap

This is a proposed plan, not authorization to implement every item. Confirm the next task with the user before editing runtime code.

1. **Resolve release scope.** Agree which sensors, binary sensors, switch, and four services belong in the initial release. Explicitly decide the HDMI switch's status without reopening its deferred investigation unless the user authorizes that.
2. **Fix correctness issues.** Device Problem's unknown-versus-healthy behavior is fixed and covered by an HA lifecycle test. Next confirm the meaning of zero and unavailable signal values. Review entity units, precision, naming, attributes, and state/device classes.
3. **Complete service coverage.** Confirm API contracts from authoritative documentation and add HA-level tests for all services and failure paths. Keep live write tests approval-gated.
4. **Harden coordinator and API behavior.** Review reconnects, event gaps/resets, stale supplementary data, endpoint failure/recovery, malformed responses, and polling behavior. Make evidence-based changes only.
5. **Home Assistant compatibility validation.** Run current Hassfest and HACS validation, verify minimum supported HA version and manifest/translations/diagnostics/config flow conventions, and add these checks to CI if appropriate.
6. **Documentation.** Correct README feature/limitations statements and document installation, configuration, entities, attributes, services, event behavior, privacy/diagnostics, and known limitations.
7. **Release preparation.** Agree on initial version, release packaging, changelog, and automation. Only after explicit approval prepare any PR, merge, tag, or publication.

## 8. Newly requested feature interests — investigation and planning

The user has asked to expand the native HA integration, with particular interest in DTM Preset selection and adjusting peak nits. This is a new feature direction; inspect the live API contract and current device behavior before implementation. Do not change runtime code until the specific implementation plan is approved.

### DTM Preset selection

- The integration already exposes `tesseract_vp.load_dtm_preset` as a service. It accepts slots 1–3 and calls `GET /api/preset?dtm=N`.
- It does not currently expose a Home Assistant select entity for choosing a DTM preset.
- Proposed direction: investigate `/api/dtm-presets` for current slot labels and `/api/preset?dtm=N` for loading, then consider a per-device Select entity whose options and displayed current selection reflect the API. Confirm the read endpoint, response schema, slot semantics, and refresh behavior against the actual installed Tesseract version before coding.

### Peak nits adjustment

- The integration currently reads `/api/status`; the Tone mapping peak sensor reports the live `curve_peak` and exposes `peak.nits` plus `peak.key` as attributes. It is read-only today.
- The Tesseract VP control-page simulator in the upstream repository shows `target_nits` and `target_nits_hdr` in `/api/status` parameters, with limits, and applies parameter updates through `POST /api/params` using form-encoded values. This is useful implementation evidence, but the release `API.md` and actual device version must be checked before treating it as the authoritative write contract.
- Important distinction: the live measured/curve peak is telemetry; target peak brightness is a user setting. Do not conflate them. HDR and SDR targets may be separate (`target_nits` and `target_nits_hdr`), and the UI may use 0 as an inheritance/automatic value for the HDR-specific target. Confirm exact semantics and valid bounds on the installed firmware.
- Proposed direction: expose a writable HA Number entity (or a clearly named pair if separate SDR/HDR targets are needed), backed by the documented parameter API, and refresh/read back the setting so HA remains synchronized. Do not issue live write operations during development without explicit approval.

### Suggested feature sequence

1. Confirm the actual API contract for DTM preset listing/loading and target-nits read/write, using the installed device's `API.md` and read-only responses.
2. Agree on the HA representation: DTM Preset Select, Peak Nits Number (and whether HDR/SDR need separate controls).
3. Implement only the approved entities/services, preserve existing entity IDs, and add mocked API plus HA lifecycle tests.
4. After CI passes, perform user-directed live read/write validation with explicit approval before changing Tesseract settings.

## 9. Explicitly out of scope / do not change

- HTP-1 automation, HTP-1 integration, or receiver lip-sync behavior.
- Existing Home Assistant automations or YAML.
- The separate Unfolded Circle integration.
- Deferred HDMI switch investigation unless the user explicitly reopens it.
- CEC, IR, lens memory, aspect-ratio controls, calibration/LUT features, and unrelated advanced controls.
- Tesseract webhooks, rules, profiles, scenes, or settings during integration setup.

## 10. Working style and approval gate

- Inspect current remote code and documentation before proposing code changes; remote GitHub is authoritative.
- Be concise, technically specific, and evidence-based. Do not speculate when source code, API documentation, tests, or live responses can establish the answer.
- For hands-on Home Assistant troubleshooting, the user prefers clear, efficient steps and does not want unnecessary one-step pacing when several safe instructions can be given together.
- Preserve existing entity IDs where possible.
- Distinguish automated/mock coverage from actual live Home Assistant/Tesseract validation.
- Ask before live tests that change Tesseract settings or state.
- Ask before repository changes outside the currently agreed task.
- No PR, merge, tag, release, or edits to `main` without explicit separate approval.
- At the start of a new chat, read this handoff and inspect the current remote branch/CI state before acting. Present the next recommended task and wait for approval before implementing it.

## 11. Current status summary

The integration is installed and running in the user's actual Home Assistant OS environment. The Priority 1 monitoring expansion has been live-verified: Picture Delay matches Tesseract's UI, Audio Match Delay reports its metadata, and processing/signal entities populate. Playback event delivery and playback/signal updates have also been observed live.

The initial-release code audit is complete. The Device Problem sensor correction is implemented on `feature-validation`, covered by a Home Assistant lifecycle test, and validated by successful CI run #92. Live Home Assistant verification of this corrected health lifecycle has not yet been performed.

The user has now requested feature expansion, particularly DTM Preset selection and Peak Nits adjustment. The current DTM preset load service already exists, but there is no Select entity; peak telemetry is read-only and the target-nits setting is not yet exposed. The next step is to verify the exact API contract and propose a tightly scoped implementation. Do not modify runtime code until the user approves that plan.

No Home Assistant configuration changes, PR, merge, tag, or release were made. `main` remains untouched.
