# Handoff: Tesseract VP Home Assistant Integration

**Repository:** joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation`  
**Current phase:** Feature validation is complete through the saved-scene lifecycle and Scenes Status work. The user reports GitHub Actions run [#346](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53224335477) passed. The integration manifest is version `0.1.0`, but no release ZIP, tag, GitHub Release, or promotion to `main` has been created. The next phase is a user-led release-scope review: select exactly which features/commits should enter `main`, then prepare the public-facing README and manual-install/release documentation against that approved baseline. HACS remains deferred.  
**Working rule:** `feature-validation` only until the user explicitly approves a promotion plan. GitHub is authoritative; inspect the latest remote branch and CI before further changes. No PR, merge, tag, release, publish, or manual release-workflow dispatch without explicit approval.

### New-chat continuity rule

Do not ask the user to re-fetch or paste the same `/api/status`, `/api/picture`, or `/api/edid` data at the start of every chat. The read-only snapshots and their interpretation are recorded in Section 13 below. Treat those snapshots as the current evidence baseline; ask for a new snapshot only when a specific unresolved question genuinely requires a different device mode or a fresh state. At the start of each session, inspect this handoff and the remote branch/CI state first.

- [Working branch](https://github.com/joemacjr92/ha-tesseract-vp/tree/feature-validation)
- [Handoff document](https://github.com/joemacjr92/ha-tesseract-vp/blob/feature-validation/docs/HANDOFF.md)

## 1. Project goal and scope

Build a reliable native Home Assistant integration for Tesseract VP. The immediate goal is a useful, well-documented initial release covering playback state, input/output signal information, processing telemetry, and carefully selected controls/services.

This project is focused on the Home Assistant integration itself.

**Out of scope:** HTP-1 integration or automation work, changes to existing Home Assistant automations, and work on the separate Unfolded Circle integration. The user has explicitly authorized a broader Tesseract VP feature audit and phased integration expansion. CEC, IR, lens memory, aspect/masking, calibration/LUT, and advanced output controls are candidates for audit—not assumed implementation commitments. Confirm API support and prioritize by usefulness and risk.

## 2. Repository and branch guardrails

- Work only on `feature-validation` for development and validation.
- GitHub remote is authoritative.
- Keep `main` release-ready and untouched until the user explicitly approves promotion.
- Do not create a PR, merge, tag, publish, or release without separate explicit approval.
- Do not change the separate repository `joemacjr92/uc-intg-tesseract`.
- Do not edit the user's Home Assistant configuration or automations as part of integration development.
- The user has authorized broad feature discovery and phased implementation on `feature-validation`; keep work within the audited Tesseract VP integration scope and verify API contracts before adding controls.

## 3. Current implementation

The integration package is `custom_components/tesseract_vp`.

### Configuration and connectivity

- UI config flow accepts host and port (default 8090), checks the device name and validates an initial event response, and prevents duplicate host/port entries.
- Async API client uses Home Assistant's shared aiohttp session.
- API requests are serialized because Tesseract VP handles one request at a time.
- Event coordinator polls `/api/events?since=N` every 2 seconds and refreshes supplementary endpoints independently.
- Supplementary refresh intervals: `/api/info` 30 s, `/api/hdmi` 15 s, `/api/status` 30 s, `/api/match` 30 s, `/api/health` 60 s, PJLink 60 s, EDID 5 min, and DTM/preset/profile metadata 60 s.
- Supplementary endpoint failures retain the last successful snapshots and do not take event-backed playback entities offline.
- Initial event history is not replayed into Home Assistant. Cursor gaps and resets are detected and logged; current state is used to resynchronize.
- Home Assistant event bus event: `tesseract_vp_event`, with `entry_id` and the original event object.

### Entity inventory

Current code defines **41 sensors, 7 binary sensors, 1 switch, 24 Number entities, 13 native/DTM/aspect Button entities plus one per saved scene, and 11 Select entities** per configured device.

**Playback/event sensors (6):** Source, HDR format, Output mode, Aspect ratio, Source resolution, Frame rate.

**Input/output signal sensors (20):** Input resolution, input frame rate, codec, decoder, FEL, processing, HDR format, colour and gamut; HDMI output mode, output format, signal, colour, gamut, refresh rate, VIC, TMDS clock, trim, PQ sink and output mapping.

**Processing/HDMI telemetry sensors (13):** Picture delay, Audio match delay, Tone mapping peak, Raw Peak, Average Highlights, Scene Target, Target Raw, Cluster Peak, DTM Reason, Scene cuts, Detected vertical bars, Detected horizontal bars, Black Floor Estimate.

**Projector/EDID diagnostics (2):** PJLink status and EDID status. PJLink reports Ready/Not ready plus last command, reply, response latency, API error, and full-black state/mute/skip counters. EDID reports Applied/Not applied plus selected mode, source/label, decoded builder and receiver identities, generated EDID length, and CEC delay status/values. Neither entity exposes the raw EDID data or any control operation.

**Binary sensors (7):** Playing, Paused, Watching, ALLM, Dynamic tone mapping, DTM Held, Device problem.

**Switch (1):** HDMI input.

**Number controls (24):** SDR Target Nits, HDR Target Nits, Tone Mapping Clip Nits, Tone Mapping Punch, Lookahead Frames, HDMI Lookahead Frames.

**Buttons (13):** OSD, Up, Down, Left, Right, Select, Back, Recall DTM Preset slots 1–3, and Playback Aspect Follow, Lock, and Toggle Lock. Slot names are read from `/api/dtm-presets`; the API does not report the active slot, so these are action buttons rather than a stateful Select.

**Selects (11):** Five source-profile assignments; Output HDR Mode, Output Frame Rate, HDMI Input Range, Aspect Ratio Override, Mixed Film Handling, and Mixed Film Keep Preference. The standalone complete-preset selector has been removed; full preset recall remains available through the `tesseract_vp.load_preset` service. Configuration Selects write documented values and refresh `/api/status` for readback.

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

PJLink/EDID implementation code and test changes are recorded in the current `feature-validation` commit range beginning at `821ab6cb07798417daad70c626974db93b892ae0`; the current code/test tip before this documentation update is `3551b115ad3c5cac4c88c74571a91aa6cc19ab22`. CI status is summarized below; the final tip has not yet completed an Actions run.

The previous green baseline was GitHub Actions [run #212](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53206284784) on the documentation baseline; all four jobs passed with 58 tests, Ruff, JSON validation, and Hassfest.

The first PJLink/EDID implementation run, [#222](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53207152905), ran against intermediate commit `ee33f8e3945711f6d96045d9f6c2cef686114668` and failed: Ruff reported import/style findings and pytest reported 4 failures (58 passed). Subsequent commits fixed the lint findings, EDID descriptor parsing, coordinator test setup/recovery assertions, and missing diagnostics mocks. The corrected code/test tip is `3551b115ad3c5cac4c88c74571a91aa6cc19ab22`; no completed Actions run is currently associated with that final tip. Do not treat run #222 as the final result; check the next automatic branch validation before promoting or installing.

The active `.github/workflows/validate.yml` runs those four checks. HACS validation is intentionally removed and deferred at the user's direction; do not re-add it or work on repository-level HACS prerequisites unless the user reopens that task.

Automated tests use mocked Home Assistant/API behavior and are not a substitute for live Cube validation. The suite now contains 62 tests by source (58 baseline plus 4 PJLink/EDID tests); the new coverage includes GET request shape, independent refresh/cache cadence, failure retention and recovery, entity values/categories/attributes, EDID name/length decoding, raw-EDID exclusion, malformed payloads, and diagnostics redaction. The final 62-test run remains pending because the latest Actions result is not yet associated with the current code/test tip.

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
- CI now runs Ruff, pytest, JSON parsing, and Hassfest. HACS validation is explicitly deferred and its workflow job is removed.
- README describes early development and gives a development-copy installation path; user-facing installation/configuration and supported-version documentation need a release-quality review.
- Review the config flow and integration metadata against current Home Assistant conventions, including the declared minimum supported Home Assistant version.

Do not add a release workflow, change versions, tag, or publish without explicit approval.

## 7. Proposed initial-release roadmap

This is a proposed plan, not authorization to implement every item. Confirm the next task with the user before editing runtime code.

1. **Resolve release scope.** Agree which sensors, binary sensors, switch, and four services belong in the initial release. Explicitly decide the HDMI switch's status without reopening its deferred investigation unless the user authorizes that.
2. **Fix correctness issues.** Device Problem's unknown-versus-healthy behavior is fixed and covered by an HA lifecycle test. Next confirm the meaning of zero and unavailable signal values. Review entity units, precision, naming, attributes, and state/device classes.
3. **Complete service coverage.** Confirm API contracts from authoritative documentation and add HA-level tests for all services and failure paths. Keep live write tests approval-gated.
4. **Harden coordinator and API behavior.** Review reconnects, event gaps/resets, stale supplementary data, endpoint failure/recovery, malformed responses, and polling behavior. Make evidence-based changes only.
5. **Home Assistant compatibility validation.** Hassfest is active in CI and passing. HACS compliance is deferred by user direction. Continue reviewing minimum supported HA version and manifest/translations/diagnostics/config-flow conventions without reopening HACS work.
6. **Documentation.** Correct README feature/limitations statements and document installation, configuration, entities, attributes, services, event behavior, privacy/diagnostics, and known limitations.
7. **Release preparation.** Agree on initial version, release packaging, changelog, and automation. Only after explicit approval prepare any PR, merge, tag, or publication.

## 8. Expanded feature direction — user-approved scope

The user authorized broad, phased expansion of the native Home Assistant integration. Three implementation batches are complete on `feature-validation`: target-nits/DTM recall, source-profile Selects, and additional tone-mapping/processing controls plus Black Floor Estimate. The current entity inventory is recorded in Section 3.

### HDR target zero — interpretation to validate

The actual device status previously showed `defaults.target_nits_hdr = 0`, while the reported minimum for `target_nits_hdr` was 20. The API reference explains that `peak.key` identifies which target is currently active: `target_nits_hdr` while HDR10 goes out, otherwise `target_nits`. The output-mode documentation distinguishes SDR output, HDR10 output, HDR passthrough, and the special SDR-gamma/JVC mode.

The user's working interpretation is that a zero HDR target may simply be an inactive/default sentinel when HDR output is off or HDR is tone-mapped to SDR, because no HDR output peak is then in use. This is plausible and fits the mode-dependent active-key description, but is not yet confirmed across modes. Keep the current Number entity's minimum and readback behavior unchanged until read-only status snapshots establish the meaning. Do not expose zero as a writable value or relabel it as Auto without evidence.

### Output configuration batch — implemented

The dated installed API reference explicitly documents these `POST /api/params` keys:

- `out_hdr`: 0 SDR, 1 HDR10, 2 HDR passthrough, 3 SDR-gamma picture with HDR films flagged HDR10 (the JVC separate-HDR-mode use case).
- `out_rate`: 0 app default, 1 match the film.
- `hdmi_range`: 0 Auto (follow source AVI flag), 1 Limited, 2 Full.
- `low_latency`: documented setting; verify its exact current type, options, and bounds from the device's `/api/status.params/limits/defaults` before choosing a Home Assistant entity type.
- `out_gamut`: documented setting; verify its exact enum values and bounds from the device before exposing it.

Implemented: Output HDR Mode (`out_hdr`), Output Frame Rate (`out_rate`), and HDMI Input Range (`hdmi_range`) are Configuration Selects. Only documented choices are exposed; each selection is followed by `/api/status` readback. `out_gamut` and `low_latency` remain deferred because their numeric ranges are known but their enum meanings are not documented. Preserve existing entity IDs/categories and do not modify the deferred HDMI input switch.

### Following batches

1. **Completed — PJLink diagnostics:** implemented a read-only Diagnostic sensor using `GET /api/pjlink`. See Section 17 for fields, cadence, error behavior, and tests. No PJLink commands or controls are exposed.
2. **Completed — EDID diagnostics:** implemented a compact read-only Diagnostic sensor using `GET /api/edid`. See Section 17 for decoded identity, generated length, CEC delay metadata, five-minute cadence, and raw-EDID exclusion.
3. **Picture diagnostics:** `/api/picture` can report clipping, crush, and output levels, but the captured snapshot was idle/empty (frame 0 and zero metrics). Obtain/inspect an active-video sample before deciding on a sensor; do not add routine polling based on the idle sample.
4. **CEC summary diagnostics:** `/api/cec` provides a cached snapshot of devices, power states, active route, audio volume/mute, scan age, and capabilities. Consider a single summary sensor with selected attributes before dynamic per-device entities. Do not call `POST /api/cec?do=scan` or other CEC write/control actions without approval.
5. **Calibration/LUT status:** read-only `/api/calib` and `/api/lut-library` expose SDR/HDR 1D/3D LUT metadata and pattern-generator/Resolve state. This is useful specialist diagnostic information, but calibration uploads/toggles remain explicitly approval-gated.
6. **Quality and release hardening:** continue service lifecycle/error tests, entity metadata review, documentation, and approved live HA validation. Hassfest remains in CI; HACS remains on hold. The HDMI input switch behavior remains explicitly deferred.

### Work and safety constraints

- Use `docs/API-nightly-20261229.md` as the installed API contract and inspect current code before assuming a field or method exists.
- Read-only device queries are permitted; no setting/profile writes or other live changes without explicit user approval.
- No calibration/LUT, firmware, webhook replacement, power/sleep, or similarly consequential operations without separate approval.
- Keep work on `feature-validation`. No PR, merge, tag, release, publication, or edits to `main` without explicit approval.
- The next session should assume the updated integration installed and loaded successfully unless the user reports a problem. Do not make installation troubleshooting the default next task.
## 9. Explicitly out of scope / do not change

- HTP-1 integration, HTP-1 automation, or receiver lip-sync behavior.
- Existing Home Assistant automations or YAML.
- The separate Unfolded Circle integration and its repository.
- Deferred HDMI switch investigation unless the user explicitly reopens it.
- Tesseract webhook configuration, especially `POST /api/webhooks`, which replaces the entire configured webhook URL list.
- Live write tests that change Tesseract settings without explicit user approval.
- Calibration/LUT uploads or runs, firmware updates, and other consequential operations without separate explicit approval.

## 10. Working style and approval gate

- Inspect current remote code and documentation before proposing code changes; remote GitHub is authoritative.
- Be concise, technically specific, and evidence-based. Do not speculate when source code, API documentation, tests, or live responses can establish the answer.
- For hands-on Home Assistant troubleshooting, the user prefers clear, efficient steps and does not want unnecessary one-step pacing when several safe instructions can be given together.
- Preserve existing entity IDs where possible.
- Distinguish automated/mock coverage from actual live Home Assistant/Tesseract validation.
- Ask before live tests that change Tesseract settings or state.
- Ask before repository changes outside the currently agreed task.
- No PR, merge, tag, release, or edits to `main` without explicit separate approval.
- At the start of a new chat, read this handoff and inspect the current remote branch/CI state before acting. The user has approved the broad feature-expansion direction; proceed with safe code and test work once the relevant API contracts are verified. Ask only when an unresolved API fact, live write, or consequential action requires user input.

### First feature batch — implementation in progress

Implemented on `feature-validation`:
- Added **SDR Target Nits** and **HDR Target Nits** as configuration-category Number entities. Values come from `/api/status.params`; bounds use device-reported limits when available and the verified installed-device range (20–10,000 nits) as fallback. The control step is 1 nit. The current device status also reports `defaults.target_nits_hdr=0` while the HDR target limit starts at 20; the API documentation does not define what zero means. The entity exposes the reported default and limits as attributes, does not offer zero as a selectable value, and does not label zero as automatic/inherit.
- Added three configuration-category DTM preset recall buttons. Slot names are read from `GET /api/dtm-presets` and exposed as button attributes. The API does not report the active slot, so the integration deliberately avoids a synchronized Select.
- Added serialized form-encoded `POST /api/params` support and immediate status readback after number changes.
- Added periodic DTM slot-name refresh, API tests, coordinator coverage, and HA entity/action tests.
- Kept the measured Tone Mapping Peak sensor unchanged and separate from configured target values.

CI run #96 passed Ruff and JSON validation but exposed one missing mock for the newly polled `/api/dtm-presets` endpoint in the diagnostics lifecycle test. The fixture was updated and CI run #97 passed all three jobs (Ruff, pytest, JSON validation). No live device writes or live HA validation were performed. Next: review CI, then continue with additional documented tone-mapping parameters using the installed API's exact parameter names and device-reported limits/defaults; expand useful processing/output telemetry after that. Do not add undocumented write controls.

### Second feature batch — source-profile selectors

Implemented on `feature-validation`:
- Added native Select entities for Game, HDMI, Film, Video, and SDR source-profile mappings.
- Saved preset names are discovered from `GET /api/presets`; current source-kind mappings are read from `GET /api/profiles`.
- User selections write through the documented `POST /api/profiles` form body. The explicit `No preset` option clears a mapping by sending an empty preset name.
- Added 60-second metadata refresh, immediate profile readback after selection, API/coordinator/HA tests, and README feature/limitation corrections.

CI run #100 exposed missing diagnostics mocks and a profile-readback fixture sequence error. Both were corrected; CI run #101 passed Ruff, pytest, and JSON validation. No live profile changes were sent to the device.

### Third feature batch — additional tone-mapping controls and diagnostics

Implemented on `feature-validation`:
- Added Number entities for Tone Mapping Clip Nits (`clip_nits`, 0–10,000), Tone Mapping Punch (`punch`, 0–10), Lookahead Frames (`ahead_frames`, 0–2), and HDMI Lookahead Frames (`hdmi_ahead`, 0–2). Bounds are read from the actual `/api/status.limits` arrays; these controls use whole-number increments.
- Added a diagnostic Black Floor Estimate sensor with the API's `off` and `watched` values as attributes.
- Expanded HA tests to cover the additional control values, device limits/defaults, and parameter writes. README updated.

CI run #102 caught duplicate fixture keys and run #104 caught one overlong assertion line; both have been corrected in follow-up commits. The current CI run will validate the complete third batch. No live setting writes or device changes were performed.

## 11. Current status summary

The initial monitoring integration remains installed and live-verified in the user's Home Assistant OS environment. Picture Delay matches Tesseract's UI, Audio Match Delay reports its metadata, processing/signal entities populate, and playback event delivery has been observed live.

Three feature batches have now been implemented on `feature-validation`:

1. **Target nits and DTM recall:** SDR/HDR Target Nits Number entities, three DTM preset recall buttons with dynamically discovered slot names, and readback after target changes.
2. **Source profiles:** five Select entities for Game, HDMI, Film, Video, and SDR mappings, with saved-preset options and device readback.
3. **Additional processing controls and telemetry:** Tone Mapping Clip Nits, Tone Mapping Punch, Lookahead Frames, HDMI Lookahead Frames, and a diagnostic Black Floor Estimate sensor.

The existing measured Tone Mapping Peak sensor remains separate from configured target values. Controls use the documented form-encoded API writes and read-only endpoints for state. The device's HDR target default is reported as zero while its limits start at 20. The API says `target_nits_hdr` is the active peak key while HDR10 goes out and `target_nits` otherwise. The user's working interpretation is that zero may indicate the HDR target is inactive in SDR output/tone-map-to-SDR modes; this remains to be checked with read-only snapshots across output modes. The integration continues to expose the reported default/limits as attributes and does not offer zero as a writable value.

Home Assistant organization is implemented with Configuration, Diagnostic, and uncategorized primary entities. The README and Section 12 document the approach and suggested user-managed dashboard sections.

CI run #107 passed all three jobs: Ruff, pytest, and JSON validation. These are automated/mocked tests, not live tests of the new controls. No live setting/profile writes were performed. Hassfest and HACS validation are not currently included in the workflow.

Working assumption: the latest integration is installed and loads successfully unless the user reports otherwise. PJLink and EDID read-only diagnostics are implemented. Next work should evaluate a cached `GET /api/cec` summary without initiating a scan, then obtain an active-video `/api/picture` sample before considering picture diagnostics. Do not repeat installation troubleshooting by default. Live setting writes, webhook actions, CEC controls, and calibration operations remain approval-gated; do not modify dashboards or HA configuration automatically.

No Home Assistant configuration changes, PR, merge, tag, or release were made. `main` remains untouched.

## 12. Home Assistant entity organization

### Entity-category implementation

- Primary playback/event sensors and Playing/Paused/Watching binary sensors remain uncategorized.
- Persistent Number controls and configuration Select controls use Configuration. Navigation, DTM preset recall, scene execution, and aspect follow/lock buttons, plus the HDMI video-layer switch, are uncategorized operational entities.
- Input/output signal sensors, processing/delay telemetry, Black Floor Estimate, ALLM, DTM state, and Device Problem use Diagnostic.
- Added HA entity-registry assertions to protect this organization. Dashboard sections remain user-managed; no dashboard/configuration edits are performed by the integration.

The user asked how to keep a larger entity set organized in the HA UI. The integration applies native HA entity categories semantically: playback/status and routine operational actions remain uncategorized, persistent settings are Configuration, and technical telemetry/health is Diagnostic. Home Assistant does not provide arbitrary integration-defined named sections within a device page. The recommended native approach is:

- Keep related entities attached to the same Tesseract VP device.
- Implemented `EntityCategory.CONFIG` for persistent Number controls and configuration Select controls. Routine operational actions are uncategorized so they remain with the device's primary entities.
- Implemented `EntityCategory.DIAGNOSTIC` for input/output signal sensors, picture/audio delay, tone-mapping telemetry, black-floor estimate, ALLM, DTM state, and device health. HA displays these in a separate Diagnostic section.
- Leave primary user-facing playback/status entities uncategorized so they remain among the device's main entities.
- Use short, clear entity names and translation keys with `has_entity_name = True`; preserve existing unique IDs/entity IDs.
- Do not create synthetic HA Group entities just to visually sort controls. The Group integration combines entities into a new logical entity; it is not a UI folder system.
- For finer grouping, document a suggested Lovelace dashboard with sections/cards named **Playback**, **Tone Mapping**, **Input/Output**, **Processing**, and **Diagnostics**. Do not create or edit the user's dashboard automatically.
- Labels are a user-managed organization/filtering aid in HA. Do not assume the integration can or should assign arbitrary user labels automatically.

This approach uses HA's actual entity categories for the device page and dashboard sections for the finer functional grouping. It also avoids hiding important controls from device-wide actions accidentally: configuration/diagnostic entities are intentionally excluded from default whole-device/area actions and default voice-assistant exposure.



## 13. Read-only device evidence captured 2027-01-01

The user supplied one read-only snapshot from each endpoint. These are durable project evidence and should be reused across new chats; do not repeatedly ask the user to paste them.

### `GET /api/status`

Relevant current values from `params`:

- `out_hdr=0` (SDR), `out_rate=1` (Match film), `hdmi_range=0` (Auto).
- `out_gamut=2`, `low_latency=2`.
- `target_nits=100`, `target_nits_hdr=100`.
- The active `peak` object is `{"nits":100,"key":"target_nits"}`.
- DTM reports inactive with reason `no HDR10 frames: SDR or menus`.

Relevant device limits:

- `out_hdr: [0,3]`, `out_rate: [0,120]`, `hdmi_range: [0,2]`.
- `out_gamut: [0,2]`, `low_latency: [0,2]`.
- `target_nits_hdr: [20,10000]`.

Relevant device defaults:

- `target_nits_hdr=0`, while the current configured value is 100 and its minimum allowed value is 20.
- `out_hdr=0`, `out_rate=1`, `hdmi_range=0`, `out_gamut=2`, `low_latency=2`.

Interpretation and implementation decisions:

- The HDR Target Nits zero-default hypothesis is strengthened: the current active peak key is `target_nits`, DTM says no HDR10 frames are present, and `target_nits_hdr` is configured to 100 even though its device default is zero and its valid minimum is 20. This is consistent with zero being an inactive/default sentinel when the HDR target is not active. It does not yet prove behavior in HDR10 output mode. Keep zero non-writable and do not relabel it Auto/inherit.
- The API reference explicitly defines `out_hdr`: 0 SDR, 1 HDR10, 2 HDR passthrough, 3 SDR-gamma picture with HDR films flagged HDR10.
- The API reference explicitly defines `out_rate`: 0 app default, 1 match the film. Although its reported numeric limit is [0,120], expose only these two documented values.
- The API reference explicitly defines `hdmi_range`: 0 Auto (follows the source AVI flag), 1 Limited, 2 Full.
- The status snapshot reports `out_gamut` and `low_latency` numeric ranges but does not define the labels/semantics of their values. Do not expose them as Selects or guess the mapping until authoritative option descriptions are available.

### `GET /api/picture`

Snapshot: `frame=0`, `source="video"`, `target=100`, `rows=[0,0]`, and all channel, white-clip, black-zero, percentile, mean, APL, and average-nits metrics are zero. This is an idle/empty diagnostic snapshot, not evidence of active clipping or black crush. Revisit during active video only if a specific picture-diagnostic feature is being evaluated; do not add routine polling of this endpoint.

### `GET /api/edid`

Snapshot: `mode=1`, `applied=1`, empty `msg`, source `builder` / label `Builder`, generated EDID length 256 bytes. The generated EDID identifies as `Cube VP`; the receiver EDID identifies as `DRAGON`. This is the evidence used by the implemented compact EDID Diagnostic sensor in Section 17; it exposes decoded identities and length only, not the raw EDID blocks.

### Output configuration batch — implemented

- Added Configuration Select entities for Output HDR Mode (`out_hdr`), Output Frame Rate (`out_rate`), and HDMI Input Range (`hdmi_range`).
- The exposed options are restricted to the explicit API mappings in the reference. For `out_rate`, expose only 0 (Application default) and 1 (Match film), despite the broader numeric limit [0,120].
- Each selection uses serialized form-encoded `POST /api/params` followed by immediate `GET /api/status` readback. State is never updated optimistically.
- Added entity translations, README documentation, HA tests for setup/category, write values, readback, unsupported values, and write-error behavior.
- CI run #116 passed Ruff, all 40 pytest tests, and JSON validation on the final output-control implementation.
- No live setting writes or device changes were performed.

Deferred: `out_gamut` and `low_latency` remain unexposed because the status snapshot gives only numeric ranges [0,2] and the API reference does not define the meanings/labels of those values. Do not guess. Obtain authoritative enum descriptions before adding controls.



## 14. Approved reliability, webhook, and Dashboard expansion — 2027-01-01

This section records the user's approval to implement all recommendations from the January 1 review. Work is confined to `feature-validation`. No PR, merge, tag, release, manual dispatch, live setting write, or live Cube webhook registration has been performed.

### Picture Delay reliability

- The coordinator watches the event-state signature `source`, `fps`, `res`, and `hdr`. A change immediately invalidates the published Picture Delay pair.
- It reads `/api/hdmi` and `/api/status` together and publishes only when `status.hdmi_delay.state == "held"`.
- While settling, it retries on the existing two-second coordinator cadence for a bounded 20-second window. A failed half of the pair, or an unsettled status, leaves the sensor unavailable; no old delay is carried forward.
- The sensor's value and related attributes are derived from the same paired snapshot, not separate cached HDMI and status responses.
- A later failure of either periodic `/api/hdmi` or `/api/status` detail refresh also invalidates a previously held delay and starts a bounded paired retry window; a stale previously held value is never retained.
- Tests cover settling then recovery, timeout, failed paired HDMI/status reads, and failures of later periodic HDMI/status reads after a held value. Confirm the latest CI rerun before treating the test suite as green.

### Optional Home Assistant webhooks

- The integration options flow accepts a manually entered Home Assistant IPv4 address and HTTP port. It generates a random webhook ID and registers a POST-only, `local_only=True` Home Assistant endpoint.
- Saving options or setting up the config entry does **not** write to the Cube's webhook list.
- Explicit device services:
  - `tesseract_vp.register_webhook`: GET the existing list, append only this integration's URL, POST the complete newline-delimited list, and GET again to verify. Existing URLs are preserved.
  - `tesseract_vp.unregister_webhook`: remove only this integration URL and verify readback. The last URL is retained in options when the local listener is disabled so cleanup remains possible.
  - `tesseract_vp.test_webhook`: require that the URL is registered, call `POST /api/webhooks?try=1` for that URL only, and require an actual receipt at this integration's endpoint. It does not use `?test=1`, which would ping every configured URL.
- The endpoint acknowledges promptly, validates a JSON event, and coalesces follow-up refreshes over a 200 ms window. Webhook payloads do not directly update entities; `/api/events` and its cursor remain the source of truth for ordering and deduplication.
- Event polling starts at two seconds. After a real webhook receipt it changes to 15 seconds. An unannounced polled event or a missing registered URL restores two-second polling. The registered URL list is checked every three minutes while webhook delivery is confirmed. Explicit unregister immediately restores two-second polling.
- Options require an IPv4 literal and plain HTTP. Unregister the URL before changing the advertised host or port. Disabling the local listener retains the last URL so it can still be removed from the Cube.
- Tests cover newline-delimited request bodies, opt-in URL registration preserving other destinations, endpoint receipt confirmation, registration preconditions, URL-removal fallback, missed-webhook fallback, options validation, and cursor-safe event handling. Live Cube registration and delivery remain untested and require the user's explicit action.

### Dashboard controls

- Added an action-only `Load Preset` selector. It lists saved presets but deliberately has no current selection because the API has no reliable active-preset readback.
- Added one `Run Scene: <name>` button for each scene only when `GET /api/scenes` reports `saved: true`. The API contract is `POST /api/scenes?run=NAME`. Built-in fallback scenes with `saved: false` are not exposed as user-saved buttons.
- Scene buttons are built at integration setup; reload the integration after editing the saved scene list.
- DTM slot saving remains deferred: the documented API exposes recall and metadata but no supported save endpoint. Do not invent a save call; saving would overwrite a slot.

### Release-readiness and CI

- README now describes the settled-delay behavior, action-only Dashboard controls, and opt-in webhook lifecycle.
- Service tests now exercise the existing scene, preset, DTM-preset, and source-profile services, including API-error propagation; webhook service tests cover registration preservation, actual receipt confirmation, and missing configuration.
- Added Hassfest and HACS validation during the initial validation expansion. HACS was subsequently put on hold by the user and its job has been removed; Hassfest remains active in `.github/workflows/validate.yml`.
- Latest completed code validation at the time of this handoff section: [Run #210](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53205387080) — 58 pytest tests passed; Ruff, Hassfest, and JSON validation passed. See Section 16 for the latest API audit and next-step recommendations.
- The HACS action validates the manifest, but repository-level checks currently fail because the repository has no OSI-approved license, GitHub description/topics, or brand icon. The manifest issue tracker is now declared. Do not choose a license or invent branding without the user's approval; repository description/topics and brand assets need owner-level setup.
- The earlier local teardown-thread warning has not been reproduced in the CI logs reviewed so far; the 58-test run completed without a thread/task teardown warning. Continue to watch local test teardown output; do not claim the original local warning is conclusively fixed.
- HDMI input switching remains a release-scope decision because earlier live testing showed it did not reliably hold state. Do not silently remove or promote it.
- No live Cube setting changes or webhook writes have been performed.

### Remote audit — 2027-01-01 16:40 ET

- Verified current remote `feature-validation` head: `20be7f03c98cf3d4474b9a29fa520ccb02801b9c` (commit: `docs: record 58 passing tests and current CI blockers`). Repository default branch remains `main`; no changes were made to it.
- Inspected the latest Actions run on that exact head: [Run #194](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53203262650). It completed with an overall **failure** because the HACS job failed; this is not a code/test failure.
- Verified job results on Run #194: pytest **58 passed**; Ruff passed; Hassfest passed; integration JSON validation passed. The test log explicitly reports `58 passed in 0.94s`.
- Inspected the HACS job log. Four repository-level checks fail: no OSI-approved license, no valid GitHub topics, no repository description, and no brand assets / Home Assistant brands listing. The manifest/category checks completed; HACS emitted a non-blocking warning that the manifest has no categories. Do not choose or add a license, topics, description, or branding without the user's approval.
- GitHub repository metadata currently reports `description=null`, `topics=[]`, and `license=null`. The integration manifest has no `categories` key. HACS failure is therefore expected and reproducible until the repository owner resolves the prerequisites.
- The latest branch head is newer than the earlier 58-test baseline. Run #194 independently confirms all 58 tests still pass on the current head. Multiple immediately preceding runs also failed at the same HACS checks; no evidence of a regression in pytest, Ruff, Hassfest, or JSON validation.
- No runtime code changes were required by this audit. No live Home Assistant install, Cube setting write, webhook registration/test/removal, PR, merge, tag, release, workflow dispatch, or `main` modification was performed.

### Controlled Home Assistant validation plan (not yet executed)

1. Wait until the user approves a maintenance window. Back up the HA configuration and record the currently installed integration version/files.
2. Install only the contents of `custom_components/tesseract_vp` from the approved `feature-validation` commit into the HA config directory. Do not alter unrelated integrations, dashboards, automations, or HA configuration.
3. Restart Home Assistant, inspect logs for setup/config-flow errors, confirm the existing config entry reconnects, and verify representative playback, signal, processing, Configuration, and Diagnostic entities populate. Check that Picture Delay is unavailable during unsettled/failed paired reads and returns only after a held pair.
4. Exercise non-writing behavior first: event updates, polling fallback, options display, webhook listener readiness, diagnostics redaction, and HA service registration. Do not invoke any service that writes to the Cube during this phase.
5. Separately, after explicit approval, register the integration's webhook URL using the explicit register service; verify the URL list before and after and confirm unrelated URLs remain unchanged. Then, with separate explicit approval, run the targeted `?try=1` delivery test and verify actual receipt and the polling interval transition. If delivery fails, restore fast polling and inspect without automatically removing or rewriting other URLs.
6. Only after separately approved cleanup, unregister this integration's URL and verify all other configured webhook URLs remain intact. No webhook action is implied by installing or restarting the integration.
7. Record observed HA logs, entity states, polling behavior, and webhook delivery outcome in this handoff. Keep all Cube write operations approval-gated.

### Next steps

1. HACS compliance is explicitly deferred. Do not work on repository licensing, metadata, branding, or HACS validation until the user reopens that work. The HACS job has been removed from the active validation workflow so its known repository-level blockers do not mask code validation; Hassfest remains enabled.
2. Continue the controlled Home Assistant installation/validation plan above when the user approves the maintenance window. Live webhook registration, delivery testing, and unregister remain separately approval-gated.
3. Decide whether HDMI input switching belongs in the initial release. Its earlier live behavior was unreliable; do not change its implementation or claim it is validated without a new, explicitly approved test.
4. Keep DTM slot saving deferred until a documented API save endpoint exists.
5. Do not open a PR, merge, tag, release, manually dispatch a workflow, or change `main` without explicit approval.


## 15. DTM preset labels and expanded telemetry — 2027-01-01

The user requested that DTM recall controls use the saved names returned by the API and that the integration expose additional entities. Work is limited to `feature-validation`.

- DTM recall buttons now use the current `GET /api/dtm-presets` slot name in their visible Home Assistant name, e.g. `Recall DTM Preset 2: Bright`. The unique ID/entity ID remains slot-based for compatibility. Empty or missing names fall back to `Recall DTM Preset N`.
- The saved name remains available as the `preset_name` attribute. The name is read dynamically from coordinator data so a changed slot name updates on the next metadata refresh; no active-slot state is implied.
- Added diagnostic numeric sensors for Raw Peak, Average Highlights, Scene Target, Target Raw, and Cluster Peak using the same current/last status values already surfaced as Tone Mapping Peak attributes. Peak/target metrics use nits only where the API field semantics support it; Average Highlights has no unit assigned rather than assuming one.
- Added a DTM Held diagnostic binary sensor and a DTM Reason diagnostic sensor. These read `status.dtm.held` and `status.dtm.reason`; missing/empty reason remains Unknown.
- Added HA tests for metric values, DTM-held state, dynamic saved-name labels, and label changes after coordinator metadata updates.
- HACS is on hold by user direction. Removed the HACS job from active CI to prevent the known repository metadata blockers from making ordinary code validation fail. Hassfest, Ruff, pytest, and JSON validation remain active. No repository license, description, topics, or brand artwork were changed.
- No live Cube setting writes, webhook actions, or Home Assistant configuration changes were performed.

Run #210 is a historical green baseline (58 tests, Ruff, Hassfest, JSON). The PJLink/EDID implementation and its intermediate CI result are recorded in Section 5 and Section 17. The next task is evaluating the cached CEC summary, not re-auditing PJLink/EDID. Do not guess `out_gamut` or `low_latency` enum labels. Keep `/api/picture` out of routine polling until an active-video sample is examined. HACS remains deferred.


## 16. API entity opportunity audit — 2027-01-01

The installed API reference docs/API-nightly-20261229.md was reviewed against the current integration client, coordinator, and entity platforms. This is an API-surface audit, not a claim that every endpoint has been sampled on the live Cube. Existing endpoint polling remains unchanged.

### Highest-value read-only candidates

| Priority | API | Documented information | Entity opportunity | Evidence / caution |
|---|---|---|---|---|
| 1 | GET /api/pjlink | Projector host, connection readiness, last command/reply/latency, error, and full-black state (black.state, mutes, skipped) | **Implemented:** one Diagnostic PJLink status sensor with readiness state and compact last-response/error/full-black attributes | Read-only GET polled every 60 s. PJLink commands remain separate POST operations and are not exposed. Read failures retain the last successful snapshot; initial failure leaves the sensor Unknown. |
| 2 | GET /api/edid | EDID builder mode, applied state, receiver EDID, generated length, and CEC delay status/values | **Implemented:** one Diagnostic EDID status sensor with selected/applied state, decoded builder/receiver identity, generated length, and delay metadata | Read-only GET polled every 5 min. Raw `now`/`avr` EDID blocks are not entity attributes. Read failures retain the last successful snapshot; initial failure leaves the sensor Unknown. |
| 3 | GET /api/cec | Cached CEC generation, scan state/age, devices, active route, audio volume/mute, route rules, Fire OS behavior and recent log | Start with one CEC summary sensor and compact device/route attributes; only consider per-device entities if shape and stability justify them | GET is documented as reading the driver's cached frame log and does not put anything on the CEC bus. A scan takes about two seconds of bus time; never initiate POST /api/cec?do=scan or other control actions without approval. |
| 4 | GET /api/calib and GET /api/lut-library | SDR/HDR greyscale and 3D LUT metadata, signal type, enabled state, names, patch generator and Resolve status | Diagnostic sensors for SDR/HDR calibration status and active LUT metadata | Valuable to calibration workflows, but specialized. Keep all LUT uploads, toggles, clearing, and pattern-generator changes approval-gated. |
| 5 | GET /api/picture | Output clipping, crush, levels, channel/white/black metrics and picture statistics | Potential compact picture-level diagnostic sensor, with detailed metrics as attributes | The captured snapshot was idle (frame=0, zero-valued metrics). It cannot establish active-picture behavior. Obtain an active-video sample before implementation; do not poll routinely yet. |

### Existing /api/status fields to consider

The current integration already exposes Tone Mapping Peak, Raw Peak, Average Highlights, Scene Target, Target Raw, Cluster Peak, DTM Reason, DTM Held, scene cuts, detected bars, and Black Floor Estimate. Avoid duplicating those values. The API also documents the histogram and curve, plus aspect-lock details (kept.why, cut, cut_most, seen_v, seen_h) and the current aspect/bar values. A future aspect/masking diagnostic could use the existing 30-second status response without adding a new endpoint, but inspect the current sensor implementation and live status shape first.

### Lower-priority or unsuitable entity surfaces

- GET /api/cubes is network discovery/scanning and is not needed for a configured single-device integration.
- GET /api/cube exposes Fire OS settings, but the paired POST endpoint changes device sleep/ADB/boot behavior; not a current priority.
- GET /api/backup returns broad settings files and is not suitable for routine entity state.
- GET /api/scopes, GET /api/wavehist, GET /api/thumb, and GET /api/frame are visual/measurement endpoints. They may be useful for a dedicated diagnostic workflow, but are poor candidates for periodic polling of a serialized single-request API.
- IR, lens memory, scenes, aspect controls, PJLink commands, and CEC commands have documented control surfaces, but should be evaluated as explicit user actions rather than passive sensors. Any control that changes projector, receiver, or Cube state needs separate approval before implementation/testing.

### Recommended next development sequence

1. **Completed:** add read-only API client/coordinator support, compact PJLink and EDID Diagnostic sensors, translations, and API/coordinator/Home Assistant tests. Refresh intervals are 60 s and 5 min respectively.
2. Evaluate whether GET /api/cec is useful as a cached summary sensor. GET reads the cached CEC state; do not trigger POST /api/cec?do=scan or any other CEC operation.
3. Obtain an active-video GET /api/picture sample before designing any picture-level entity. The recorded sample is idle and cannot establish clipping/crush behavior; do not add routine polling yet.
4. Revisit calibration/LUT metadata as an optional specialist diagnostic group.
5. Keep out_gamut and low_latency deferred until enum labels/semantics are documented. Keep DTM slot saving deferred until the documented save endpoint and UI behavior are deliberately approved.

No runtime code, API polling, live Cube state, HA configuration, webhook registration, CEC scan, PJLink command, or calibration/LUT operation was changed as part of this audit.


## 17. Read-only PJLink and EDID diagnostics — 2027-01-01

Implemented on `feature-validation` as a read-only feature expansion.

### PJLink

- API client: `get_pjlink()` issues only `GET /api/pjlink`. PJLink power, blank, mute, status-command, host, and password POST operations are not exposed.
- The documented `ready` field is treated as PJLink connection readiness, **not projector power state**. The sensor state is Ready / Not ready; malformed or absent readiness remains Unknown.
- Attributes: last command, last reply, last response latency in milliseconds, non-empty API error, full-black state, mute count, and skipped count. Full-black state values are mapped only where documented: 0 Off, 1 Waiting, 2 Picture off now.
- Refresh interval: 60 seconds. This is a conservative, low-frequency read of the documented telemetry endpoint; no live device polling was performed during development.

### EDID

- API client: `get_edid()` issues only `GET /api/edid`. No EDID configuration or HDMI/CEC action is exposed.
- The implementation uses the documented/captured fields: `mode`, `applied`, `src`, `label`, `now` (generated EDID hex), `avr` (receiver EDID hex), `len`, `delay`, `delay_ms`, `delay_display_ms`, and `msg`.
- The sensor state is Applied / Not applied from the API's applied flag. Attributes contain the raw selected mode, applied flag, source and label, decoded EDID monitor-name/vendor identity, generated EDID byte length, and CEC delay status/values.
- The EDID parser reads the monitor-name descriptor and falls back to the three-letter EDID manufacturer code. It never places `now` or `avr` raw EDID strings into entity attributes. Generated length is derived from the returned generated EDID block when valid, with the documented `len` field as fallback.
- Refresh interval: five minutes to limit serialized API traffic. A failure preserves the last successful snapshot; before the first successful read the entity remains Unknown.

### Coordinator and recovery behavior

- PJLink and EDID snapshots are independent supplementary data; their failures do not take event-backed playback entities offline.
- Failed reads are logged and retain the last successful data. A subsequent scheduled read replaces the snapshot on recovery. Initial failure leaves the new entity Unknown.
- The coordinator caches each endpoint independently and avoids polling on every two-second event update.
- Existing entity IDs and behavior are unchanged; the two new entity IDs are `sensor.<device>_pjlink_status` and `sensor.<device>_edid_status`, both in the Diagnostic category.

### Tests and validation

- API tests verify that both new endpoints use GET with no request parameters/body.
- Coordinator tests cover initial refresh, independent cache cadence, retained last-good values after errors, and recovery.
- Home Assistant tests cover entity setup/category, values/attributes, EDID identity/length decoding, absence of raw EDID attributes, initial failure, recovery, and malformed nested payloads.
- Diagnostics tests mock both endpoints and preserve existing configured-host/media-path redaction behavior.
- The first implementation CI attempt (#222) exposed Ruff import/style findings and test-fixture/recovery issues. These were corrected in subsequent commits; use the latest Actions run on the current branch tip as the authoritative result. Do not describe the failed intermediate run as the final result.
- No live Cube API reads, PJLink commands, EDID changes, CEC scans/controls, calibration/LUT operations, webhook actions, or HA configuration changes were performed.

### Remaining API audit

- CEC: evaluate a compact cached summary using GET only. The API reference explicitly says GET reads the driver's cached frame log and puts nothing on the bus. Do not initiate a scan.
- Picture: wait for an active-video sample; the captured snapshot is idle (`frame=0`, zero metrics). Do not design or poll a picture sensor from that sample.
- Keep HACS deferred, DTM slot saving deferred, `out_gamut` and `low_latency` enum meanings unresolved, and the HDMI input switch untouched.


## 17. UC feature parity batch — January 1, 2027

Ported the missing established UC controls into the HA integration on `feature-validation` only. The UC repository remains read-only and untouched.

- Added Aspect Ratio Override with the exact seven UC choices and `params.aspect_force` mapping. Readback is from the existing `/api/status` snapshot; changes are confirmed with a status refresh.
- Added all 18 UC picture adjustment Number sliders. Their ranges, steps, API parameter names, scale, offset, and precision match the UC specifications. Current values and live limits are read from `/api/status`; a missing or malformed individual limit falls back to the UC-defined range. Each user write updates only its parameter and refreshes status.
- Added OSD and Up/Down/Left/Right/Select/Back buttons. OSD toggling first calls `GET /api/status?lite=1`, requires an explicit 0/1 visibility value, then calls `POST /api/osd?show=1|0`. Navigation uses documented Android key codes through `POST /api/key?code=`.
- Compared UC signal parser fields with HA sensors. HA already exposes the useful input/output scalar fields, including decoder, FEL, processing, VIC, TMDS clock, trim, PQ sink and output mapping. No duplicate signal entities were added.
- No live Cube API writes or button presses were performed during implementation. Persistent settings use Configuration; operational action buttons are uncategorized.


## 18. Superseded: Home Assistant entity usefulness review — 2027-01-01


> **Superseded:** The Keep/Disable inventory workflow described in this section is no longer the current task. The user clarified that the actual problem is poor organization on the Home Assistant Device page. Do not build dashboards, ask for Keep/Disable choices, disable entities, or remove anything. See Section 19 for the active direction.

### Goal

Before adding more entities, pause feature expansion and audit the existing Home Assistant surface as a whole. The user wants to see what is already exposed, organized by API endpoint and related function, then decide which entities should remain enabled and which should be disabled. **Disable, do not remove.** Preserve entity definitions, unique IDs, API support, and future re-enable capability.

### Starting implementation baseline

- Repository: `joemacjr92/ha-tesseract-vp`
- Branch: `feature-validation` only.
- Latest known implementation commit: `a40b7681b83d36a8cf8a47a2430f60d2b806665f`.
- Latest known validation: GitHub Actions run [#245](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53210489674), completed successfully. It ran Ruff, Hassfest, JSON validation, and pytest (65 passed).
- Latest remote Actions and branch tip must be checked again before making changes.
- HACS remains deferred. Do not touch `main`, the UC repository, HA configuration, or live device state.

### Inventory organization to use

Inspect the actual current entity platform files, coordinator data model, API client, translations, tests, and API reference. Build a complete entity inventory grouped primarily by source endpoint, with related functional grouping where a feature spans endpoints:

1. **`/api/events` — playback and session state:** Source, HDR format, output mode, aspect ratio, source resolution, frame rate; Playing, Paused, Watching, ALLM and any event-derived DTM state.
2. **`/api/info` — input and output signal diagnostics:** input resolution/frame rate/codec/decoder/FEL/processing/HDR/colour/gamut; output mode/format/signal/colour/gamut/refresh/VIC/TMDS/trim/PQ sink/mapping.
3. **`/api/status` — picture processing and configuration:** tone-mapping and scene metrics, DTM reason/held, scene cuts, detected bars, black-floor estimate; target-nits and lookahead Number controls; UC-parity picture adjustment sliders; Aspect Ratio Override.
4. **`/api/hdmi` plus paired `/api/status` — HDMI and timing:** settled Picture Delay, HDMI Lookahead-related state as implemented, HDMI input switch. Clearly distinguish read-only telemetry from a state-changing switch.
5. **`/api/match` — audio synchronization:** Audio Match Delay and its source/rate/format/measured/range attributes.
6. **`/api/health` — device health:** Device problem binary sensor and the exact health conditions it summarizes.
7. **`/api/pjlink` — projector connection diagnostics:** PJLink Status, including readiness and last-command/reply/latency/full-black metadata. Explain that readiness is not projector power state and that it is read-only.
8. **`/api/edid` — EDID diagnostics:** EDID Status and its applied/mode/identity/length/CEC-delay metadata. Explain why raw EDID bytes are intentionally not exposed.
9. **`/api/dtm-presets` — saved DTM actions:** three recall buttons, dynamically named from saved slot names; no active-slot readback.
10. **`/api/profiles` and saved preset metadata — source profiles and preset selection:** Game/HDMI/Film/Video/SDR profile Selects. Complete preset recall is exposed through the load_preset service, not a state-less Select.
11. **`/api/scenes` — saved scenes:** one action button per saved scene; scene services.
12. **OSD/navigation API — remote-style controls:** OSD toggle and Up/Down/Left/Right/Select/Back buttons. Describe that these are momentary actions, not stateful controls.
13. **Services/webhook support:** list each service, what it does, and whether it changes device configuration or registers a webhook. Do not omit service-only capabilities from the review just because they are not entities.

The counts in older docs may have drifted. Recompute all counts directly from the current code and explain dynamic counts (for example, one scene button per saved scene).

### Required review deliverable

Create a readable, complete review list. For each individual entity (not just each platform), include:
- Entity display name and entity ID/unique ID as currently defined.
- Platform and API endpoint/source.
- A brief plain-English description of what it tells or changes.
- Whether it is a primary status, useful control, advanced/specialist control, or diagnostic detail.
- Recommendation: **Keep enabled** or **Candidate to disable**, with one-sentence rationale.
- An explicit user decision control: **Keep** or **Disable**. Do not preselect a decision as though the user has approved it; recommendations are separate from user choice.

Use compact grouping and avoid one enormous unstructured list. Group related entities under endpoint headings, and distinguish primary user-facing items from technical attributes and specialist controls. Explain entity categories (Configuration/Diagnostic/uncategorized) and whether category placement or dashboard grouping can solve discoverability without disabling anything.

Assess usefulness, not just implementation parity. Specifically scrutinize:
- Very granular DTM telemetry that may be better as attributes or optional diagnostics.
- Input/output signal details that may be useful for troubleshooting but not everyday dashboards.
- PJLink and EDID status sensors and their refresh cost/value.
- Picture adjustment sliders and whether every UC-parity control belongs in HA.
- OSD/navigation buttons and whether they are convenient in HA automations/dashboards.
- Action-only Load Preset selector versus services/buttons.
- HDMI input switch and its potential to alter the video path.
- Scene/profile/DTM controls and overlap between buttons, selects, and services.

Do not assume that low-frequency diagnostics should be removed. Prefer recommending disable when the entity adds clutter or little HA automation/dashboard value, while preserving useful attributes and the ability to re-enable it. Do not recommend removing code or changing API behavior as part of this review.

### Workflow for the next chat

1. Fetch latest remote `feature-validation`, inspect its latest Actions run, and read README, HANDOFF, NEXT_STEPS, relevant API reference, entity platform code, coordinator, services, translations, and tests.
2. Reconcile the docs against the actual current code. Do not trust inherited counts without checking.
3. Produce the complete grouped inventory and Keep/Disable decision checklist for the user to review.
4. In the same analysis, identify additional API opportunities from `docs/API-nightly-20261229.md`, but keep these in a separate prioritized list with expected HA value, API cost/refresh impact, risk, and whether fresh live evidence is required.
5. Recommend which current entities should stay enabled by default, which are good candidates to disable, and which new entities (if any) are worth adding. Do not implement new features yet.
6. Ask the user to complete the Keep/Disable choices. Only after explicit confirmation, implement the selected entity enable/disable defaults or registry migration approach if technically appropriate. Do not silently disable entities or change defaults.
7. Update README, HANDOFF, NEXT_STEPS, tests, and entity counts after any approved changes.

### Important API-opportunity boundaries

- Cached `GET /api/cec` may support a compact Diagnostic summary, but do not trigger `POST /api/cec?do=scan` or expose CEC controls without explicit approval.
- `GET /api/calib` and `GET /api/lut-library` may support read-only calibration/LUT metadata; no upload, toggle, clear, patch, Resolve, or PGenerator operations.
- `GET /api/picture` must not be polled or used to design a sensor from the known idle snapshot (frame 0, zero metrics). A fresh active-video sample is required before interpreting picture metrics.
- Do not add periodic polling for `/api/scopes`, `/api/wavehist`, `/api/thumb`, or `/api/frame`; these are visual/measurement endpoints and the device serializes requests.
- Keep `out_gamut` and `low_latency` unavailable until enum meanings are explicitly documented. Never infer labels from numeric ranges.
- No live Cube settings writes, HDMI switching, PJLink commands, CEC scans/controls, webhook registration/testing/removal, calibration/LUT actions, firmware changes, or other device-state changes without explicit approval.
- No PR, merge, tag, release, publication, manual workflow dispatch, or `main` changes without explicit approval.


## 19. Home Assistant Device page entity organization — 2027-01-01

### User's clarified goal

The user rejected the previous Keep/Disable curation approach. The problem is that the integration's Home Assistant Device page is difficult to navigate because related entities have inconsistent names and are scattered across platform/category sections.

The task is to organize entities by **functional naming prefixes** and review entity categories where appropriate. The user explicitly does not want a Lovelace dashboard built or dashboard-design advice. Tesseract VP already has a detailed WebUI.

### Naming scheme implemented on feature-validation

- **Playback**: event-backed source, HDR format, output mode, aspect ratio, source resolution, frame rate, and playback-state binary sensors.
- **Input**: input signal fields from /api/info and ALLM.
- **Output**: output signal fields from /api/info and EDID status.
- **Tone Mapping**: DTM state/telemetry, scene cuts, detected bars, black-floor estimate, global tone-mapping controls, and DTM preset recall buttons.
- **Tone Mapping Adjustment**: all 18 picture adjustment sliders. This distinguishes picture adjustments from the global tone-mapping controls.
- **Synchronization**: picture delay, audio match delay, and HDMI lookahead.
- **Navigation**: OSD and Up/Down/Left/Right/Select/Back buttons.
- **Profiles**, **Presets**, and **Scenes**: related profile assignment, preset loading, and saved-scene actions.
- **Projector**: PJLink diagnostics.
- **Device Health**: health problem sensor.
- The HDMI input switch is an uncategorized operational control and remains distinct from read-only Input signal diagnostics.

### Home Assistant presentation behavior

Home Assistant Device pages still separate entities by platform and entity category. Functional prefixes make names consistent and sortable within those sections; they do not create custom folders or merge entities across platform/category boundaries. Keep categories semantically accurate:
- Input/output signal sensors remain Diagnostic.
- Playback/session sensors remain uncategorized.
- Persistent settings remain Configuration; routine operational actions are uncategorized.
- Technical DTM, timing, PJLink, EDID, and health telemetry remain Diagnostic.

Do not change categories merely to force a visual grouping if that would misrepresent the entity's purpose. Do not create dashboards.

### Compatibility and scope

- All existing entity unique IDs are preserved.
- Existing HA entity-registry entity_ids remain stable when names change; HA retains the registered entity_id for a matching unique_id.
- Fresh installations may generate entity_ids from the new display names.
- No entities are disabled, removed, or hidden.
- No API polling, coordinator behavior, service behavior, or device settings are changed.
- No live Cube actions were performed.
- No changes to main, no PR/merge/tag/release/publication, and no HACS work.

### Validation still required

The functional name changes and corresponding Home Assistant test updates have been committed to feature-validation. Before considering the task complete:
1. Fetch the latest branch head and inspect the newest GitHub Actions run.
2. Verify no duplicate or awkward friendly names across sensor, binary_sensor, number, select, button, and switch platforms.
3. Verify unique IDs remain the same and test assertions cover representative functional prefixes.
4. Fix all lint, Hassfest, JSON, and pytest failures.
5. Ensure README and NEXT_STEPS accurately describe the Device page naming scheme and corrected entity counts.

### Out of scope

- Lovelace dashboard creation or modification.
- Entity Keep/Disable decisions.
- Entity removal or enablement-default changes.
- New API endpoints/entities.
- Device-state writes, HDMI switching, PJLink commands, CEC scans/controls, webhook registration/testing/removal, calibration/LUT actions, or firmware changes without explicit approval.
- PRs, merges, tags, releases, publication, or main-branch changes without explicit approval.


## 20. Home Assistant entity-category refinement — 2027-01-01

The user approved a semantic correction to entity categories. This changes presentation only; it does not alter entity IDs, unique IDs, API behavior, polling, or device state.

Moved these operational entities out of Configuration (category is now unset):
- Navigation OSD and Up/Down/Left/Right/Select/Back buttons.
- DTM preset recall buttons (all three slots).
- Saved-scene execution buttons.
- HDMI video-layer switch.
- Action-only Load Preset selector.

Persistent configuration controls remain in Configuration:
- Number controls for global tone-mapping parameters and picture adjustments.
- Select controls for source-profile assignment, output configuration, and aspect-ratio override.

Diagnostic sensors remain Diagnostic. Playback/session entities remain uncategorized. Tests now assert the category for the moved controls and continue to assert Configuration for actual settings. No entities were removed or disabled, no unique IDs changed, and no live device actions were performed.


## 21. Remove the standalone complete-preset selector — 2027-01-01

The user approved removing the action-only **Presets Load Preset** Select entity from the Device page. The API has no reliable active-complete-preset readback, so the selector could never represent a meaningful current state and remained `unknown`.

- Remove only the Select entity and its platform setup registration.
- Preserve `TesseractVPApi.load_preset()` and the `tesseract_vp.load_preset` Home Assistant service.
- Preserve the five source-profile Select entities; they assign saved presets to Game, HDMI, Film, Video, and SDR.
- Preserve DTM preset recall buttons; those are separate DTM-only actions.
- No API polling, preset behavior, service schema, entity unique IDs outside the removed entity, or device state is changed.
- Existing installations may retain an orphaned entity-registry entry for the removed unique ID; it will no longer be provided by the integration. Do not reuse that unique ID for another entity.


## 22. Aspect and screen-masking automation support — 2027-01-01

The user approved a hardware-agnostic set of HA features for users with motorized masking. The user does not own masking hardware; implementation is intended to expose Tesseract's own aspect/bar state and mixed-film behavior so other HA integrations can operate masking hardware.

- Existing Playback Aspect Ratio and detected vertical/horizontal bar sensors remain the primary signals.
- The two detected-bar Diagnostic sensors now expose `retained_shape_reason`, `retained_cut_fraction`, `retained_cut_most_fraction`, `retained_seen_vertical`, and `retained_seen_horizontal` from `/api/status.kept`, when available.
- Added Configuration Selects:
  - Playback Mixed Film Handling: Follow (0), Settle Down (1), Lock (2), backed by `params.mixed`.
  - Playback Mixed Film Keep Preference: Widest (0), Tallest (1), Longest Shown (2), backed by `params.mixed_keep`.
- Added uncategorized operational buttons Playback Aspect Follow, Playback Aspect Lock, and Playback Aspect Toggle Lock. They use documented `POST /api/aspect?shape=follow|lock|toggle` actions and refresh the existing status snapshot after success.
- Added API and HA tests for action encoding, selectors/readback, and button behavior.
- No motor-specific commands, new polling endpoints, or higher-frequency polling were introduced. The existing status refresh cadence is unchanged.
- Physical masking motors remain outside this integration and should be controlled through the user's chosen HA device integration/automation.


## 23. Saved Scenes API and Home Assistant integration review — 2027-01-01

### Scope and safety

Reviewed the current `feature-validation` implementation against
`docs/API-nightly-20261229.md`, including the API client, coordinator, button
platform, services, and API/Home Assistant tests. This was a read-only
investigation. No production code, entity behavior, polling, scene definitions,
or device state was changed. No scene was executed against a live Cube.

### Confirmed API contract

- `GET /api/scenes` returns `saved`, a `scenes` array containing each scene's
  `name` and `steps`, `running` (the scene currently executing, or null), and
  `last` (the most recent run's `name`, `ok`, `msg`, and `ago` fields).
- Before a user saves scenes, the API may return built-in defaults with
  `saved: false`. These are not the user's saved scene list and should not be
  represented as saved-scene buttons.
- `GET /api/scenes?apps=1` returns the apps that a scene can open. This is
  metadata for scene editing, not a useful HA control surface by itself.
- `POST /api/scenes?run=NAME` starts a scene in the background; matching is
  case-insensitive and an unknown scene returns HTTP 404. Starting another scene
  stops the remaining steps of the previous run.
- Scene definitions are replaced as a whole by `POST /api/scenes`; the API
  allows up to 8 scenes and 12 steps per scene. Scene names have documented
  character and length restrictions.
- A completed/attempted scene run is also emitted as a `scene` event. The
  existing integration's event stream is already the natural event-driven
  signal source; do not add a new high-frequency poll.

### Current integration behavior

- `TesseractVPApi.get_scenes()` performs a read-only GET of `/api/scenes`.
- The coordinator reads the scene inventory at initial refresh and then every
  `PRESET_DATA_REFRESH_INTERVAL` (60 seconds). Failed reads log a warning and
  retain the last successful snapshot.
- The Button platform creates one uncategorized `Scenes Run Scene: <name>`
  action button for each non-empty saved scene name, but only when
  `saved is true`. The unique ID is derived from a SHA-1 digest of the scene
  name. Built-in fallback scenes are correctly excluded.
- **Important lifecycle gap:** the scene buttons are created only once during
  platform setup. The 60-second coordinator refresh updates coordinator data,
  not the platform's entity collection. Adding, renaming, or deleting a scene
  in Tesseract therefore does not synchronize the HA buttons. The current
  documented workaround is to reload the integration after editing scenes.
  Renames can leave the old button entity in HA's entity registry and create a
  new one on reload; deletion can leave an obsolete entity unless lifecycle
  cleanup is deliberately implemented.
- The button calls `POST /api/scenes?run=NAME`, catches `TesseractVPError`,
  and surfaces a `HomeAssistantError`. The `tesseract_vp.run_scene` service
  resolves the selected HA device and calls the same API method. Its schema
  requires `device_id` and a string `name`; it does not pre-validate the
  scene against the cached list, so the Cube remains authoritative for
  unknown-scene/404 behavior.
- There is currently no HA entity exposing `running` or `last` scene-run
  status. The API response includes useful fields, but HA only consumes the
  saved scene names for button creation.
- Scene buttons and the service are operational actions and correctly remain
  uncategorized. Setup performs only GET requests; it does not write or run
  scenes.

### Test coverage found

- API tests verify that `get_scenes()` uses a read-only GET and that
  `run_scene(name)` encodes the name as the `run` query parameter.
- HA setup tests verify a saved scene creates a button, that the button is
  uncategorized, and that pressing it invokes the API.
- A dedicated test verifies `saved: false` fallback scenes do not create
  buttons.
- Service tests verify `tesseract_vp.run_scene` resolves a real HA device and
  invokes the API. Shared service error tests verify API errors are surfaced
  as Home Assistant errors.
- Gaps: no tests currently cover scene inventory changes after setup, scene
  button removal/rename lifecycle, malformed or duplicate scene entries,
  or a scene-specific 404/error path beyond the generic service error handling.
  There are also no tests or entities for the API's `running` and `last`
  result fields.

### Review recommendations — proposals only

1. **Keep current scene execution button and service.** They provide distinct
   UI and automation entry points; the service is not redundant because it
   supports automations/scripts without relying on a particular entity ID.
2. **Fix or explicitly accept the inventory lifecycle limitation.** Preferred
   behavior is to reconcile buttons when the saved-scene inventory changes.
   Before implementation, decide how to handle renames/deletions safely:
   preserve unique IDs for unchanged scene names, remove obsolete integration
   entities without deleting unrelated registry entries, and tolerate
   transient API failures without interpreting a failed/empty response as
   deletion. A simpler reload-required approach is acceptable if dynamic
   lifecycle complexity outweighs the benefit, but the limitation should
   remain prominent in documentation.
3. **Evaluate one compact read-only Scene Status diagnostic entity.** It could
   expose the currently running scene or idle state and attributes for the
   last run (`name`, `ok`, `msg`, `ago`) plus saved-scene count. The
   existing 60-second `/api/scenes` snapshot avoids adding a new endpoint or
   polling cadence. However, 60 seconds may be too slow for useful run-status
   feedback; a scene event-triggered refresh or a targeted refresh after an
   HA-initiated run may be preferable. Confirm exact event payload and
   refresh behavior before implementing. This is optional, not an automatic
   recommendation to add another entity.
4. **Do not expose scene editing or `POST /api/scenes` in HA.** It replaces
   the complete scene list, so it is destructive if a client sends an
   incomplete/stale definition. Tesseract WebUI remains the appropriate editor.
5. **Do not expose `GET /api/scenes?apps=1` as an entity.** It is editing
   metadata with little standalone automation value.
6. **Do not add a second scene execution mechanism.** Keep the existing button
   and service; avoid a state-less Select or duplicate controls.

### Related Automation Rules opportunity

The API's `GET /api/rules` returns saved rule definitions and the state against
which they are evaluated. Rules can invoke scenes as well as profiles, webhooks,
CEC, IR, and lens actions. The integration currently does not expose this
endpoint. This should be a separate review group after the Scenes decisions:
first determine whether HA needs visibility into configured rules or whether
Tesseract WebUI plus the existing `scene`/webhook events are sufficient.
Do not expose `POST /api/rules`, rule testing, pause changes, or rule editing
without separate explicit approval; these operations can replace or execute
device automation configuration.

### Current decision status

Dynamic saved-scene button synchronization has since been explicitly approved
and implemented; see Section 25. The optional read-only Scene Status entity is
still undecided. Scene editing remains in Tesseract's WebUI. Automation Rules
remain a separate follow-up review.


## 24. Retired complete-preset selector registry cleanup — 2027-01-01

The user approved a narrowly scoped config-entry migration to clean up the orphaned **Presets Load Preset** entity left by its removal in Section 21.

- Config-flow version advances from 1 to 2 so existing entries run the migration.
- Migration looks up only the legacy Select unique ID `<config_entry_id>_load_preset` in the Tesseract VP integration domain and removes that exact entity-registry entry if present.
- All other entity-registry entries are left untouched, including the five working source-profile assignment Select entities (Game, HDMI, Film, Video, SDR).
- The `tesseract_vp.load_preset` service and API method remain available; DTM preset recall buttons are unchanged.
- Migration performs no Tesseract API request and makes no device-setting or preset changes.
- Tests cover exact legacy-entry removal, preservation of source-profile entries, and safe migration when the legacy entry is absent.



## 25. Dynamic saved-scene button synchronization — 2027-01-01

The user approved dynamic synchronization of saved-scene buttons. Implemented on
`feature-validation`:

- The button platform subscribes to coordinator updates and reconciles its
  scene-button collection whenever a refreshed `/api/scenes` snapshot arrives.
  It reuses existing entities for unchanged names and adds buttons for new names.
- Renames are handled as removal of the old name's button and creation of a new
  name's button. The scene button unique-ID scheme remains SHA-1-derived from
  the exact scene name; unchanged names retain their existing unique IDs.
- Deleted scenes are removed from Home Assistant and their entity-registry
  entries are explicitly removed from the entity registry, then the entity is
  removed from its platform with `async_remove(force_remove=True)`. The cleanup
  operates only on the scene entities tracked by this button-platform instance;
  it does not search or remove arbitrary registry entries and does not touch
  navigation, DTM, or other buttons.
- The inventory parser requires a boolean `saved` flag, a list-valued
  `scenes` field, and a valid non-empty string name for every scene item.
  Invalid/malformed snapshots are ignored and existing scene buttons are kept.
  A valid `saved: false` snapshot represents no saved scenes and removes only
  the previously tracked saved-scene buttons.
- Duplicate names are de-duplicated. Built-in fallback scenes remain excluded.
- The coordinator's existing 60-second refresh interval is unchanged. No new
  endpoint, faster polling, scene execution, or device write was introduced.
- The scene-run button and `tesseract_vp.run_scene` service remain unchanged.
  Scene editing remains in Tesseract's WebUI; no HA editor or whole-list POST
  was added.
- A lifecycle regression test covers addition, rename, deletion, entity-registry
  cleanup, and malformed-snapshot retention. The existing unsaved-default test
  remains in place.

### Remaining Scenes decision

The optional compact read-only Scene Status diagnostic entity has not been
approved or implemented. The API's `running` and `last` fields remain unused
by HA. Decide separately whether that read-only visibility adds enough value
and whether event-triggered refresh is warranted; do not add another polling
loop. Automation Rules remain a separate follow-up review.


## 26. Read-only Scene Status sensor — 2027-01-01

The user approved a compact Scene Status entity, with all scene controls grouped under the **Scenes** name prefix.

- Added Diagnostic sensor **Scenes Status** (`scenes_status`).
- State is **Running** when `/api/scenes.running` contains a non-empty scene name, otherwise **Idle**.
- Attributes: `running_scene`, `last_run_name`, `last_run_success`, `last_run_message`, `last_run_ago_seconds`, and `saved_scene_count`.
- The sensor consumes the coordinator's existing `/api/scenes` snapshot; it adds no independent polling or API endpoint.
- New `type: scene` events trigger an immediate `/api/scenes` refresh through the existing event stream. The existing 60-second refresh remains the fallback for inventory changes and missed events.
- Existing saved-scene run buttons retain their **Scenes** prefix and behavior. Dynamic addition/rename/deletion and entity-registry cleanup remain intact.
- Scene editing remains in Tesseract's WebUI. No scene-definition write API, duplicate run mechanism, or device-side action was added by sensor setup.
- Tests cover sensor state/attributes/category and event-triggered snapshot refresh. Validate full GitHub Actions before installation.


## 27. Pre-release handoff and build preparation — 2027-01-01

### Current validated implementation state

- Repository: `joemacjr92/ha-tesseract-vp`.
- Development/validation branch: `feature-validation`; `main` remains release-ready and is not to be changed without the user's explicit approval.
- Current code tip recorded at handoff: `83a12fe0c77151ccda05d125ebefa9db89871710`.
- User-confirmed green validation: [GitHub Actions run #346](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53224335477).
- Integration manifest version: `0.1.0`; this is not evidence that a tag or release exists.
- HACS remains on hold.
- The user is installing/testing the latest branch locally. Do not assume the HA install has been verified until the user reports it.

### Current platform inventory (from code)

Per configured device:
- 41 sensors.
- 7 binary sensors.
- 1 HDMI video-layer switch.
- 24 Number controls (6 global tone-mapping/synchronization values plus 18 picture adjustments).
- 11 Select entities (5 source-profile mappings, 3 output controls, aspect-ratio override, mixed-film handling, mixed-film keep preference).
- 13 fixed buttons (7 OSD/navigation, 3 DTM preset recall, 3 aspect-shape actions), plus one dynamically reconciled button per saved scene.

The current names are grouped by functional prefixes. Home Assistant's Device page still separates entities by platform/category; prefixes do not create custom folders. Persistent settings/selectors use Configuration, read-only technical telemetry uses Diagnostic, and playback/session entities and routine operational actions remain uncategorized.

### Scenes are complete

- Saved-scene run buttons are dynamically added, renamed, and removed as the validated saved-scene inventory changes.
- Malformed/incomplete scene snapshots do not cause cleanup; only scene entities owned by this platform are removed.
- Built-in fallback scenes (`saved: false`) are excluded.
- **Scenes Status** is a read-only Diagnostic sensor with Running/Idle state and attributes for running scene, last run, result/message/age, and saved-scene count.
- A `type: scene` event triggers an immediate scene snapshot refresh; the existing 60-second refresh remains the fallback.
- Scene editing stays in Tesseract's WebUI. No destructive whole-list scene editor was added to HA.
- Latest user-confirmed CI run #346 passed.

### Optional webhook: purpose and operation

Webhook support is optional; the integration works without it using the normal 2-second event polling.

- The user configures the advertised Home Assistant IPv4 address and HTTP port in integration options. Saving options creates/enables a random local HA endpoint but does not register it on the Cube.
- `tesseract_vp.register_webhook` reads the existing Cube URL list, adds only this integration's URL, preserves other destinations, and verifies the readback.
- `tesseract_vp.test_webhook` verifies an actual receipt at the HA endpoint; a Cube HTTP success alone is not considered sufficient.
- Once webhook delivery is confirmed, the coordinator refreshes promptly after webhook receipt and relaxes event polling from 2 seconds to 15 seconds. The event cursor remains authoritative for order/deduplication. Missing or unannounced events cause fallback to 2-second polling.
- `tesseract_vp.unregister_webhook` removes only this integration's URL. If the advertised address/port is changing, unregister the old URL first. Disabling the listener retains the previous URL for cleanup.
- The potential advantages are fewer repeated event-poll requests and push-triggered refresh rather than waiting for the next poll. It is not required for correctness and should not be described as mandatory. If Cube-to-HA routing is unavailable, leave it disabled.

### Build/release plan — not yet authorized

The next chat should be a controlled build-preparation and release-scope review, not an automatic release.

1. Fetch the latest remote `feature-validation`, `main`, and relevant workflow definitions. Inspect the actual commits, code, tests, manifest, docs, and latest Actions runs. Do not assume the recorded SHA/run is still current.
2. Compare `feature-validation` against `main` and produce a human-readable inventory of commits/features and files changed.
3. Review features with the user and obtain explicit include/exclude decisions. The user decides what goes into `main`; do not silently promote the entire branch.
4. Identify dependencies between selected features and tests/docs. If a feature is selected, include the necessary supporting code, translations, tests, and docs. Flag dependencies rather than silently dropping them.
5. Only after the user approves the exact promotion scope, prepare the promotion path. Do not merge or update `main` until the user explicitly approves that specific operation.
6. After the approved code is on `main), rewrite README as public/user-facing documentation for the selected release only. It must accurately document current released features, requirements, webhook value and setup (including optionality and network reachability), available services, and manual installation.
7. Inspect release workflow behavior. The user wants a manually triggered build workflow and a version tag as the release/build input. Confirm whether the current workflow supports this; propose any required workflow changes and get approval before editing.
8. Build a ZIP whose root contains only `tesseract_vp/` and the integration package files, suitable for extraction into `config/custom_components/`. Validate the archive listing, manifest/version, and contents. Do not include repository root, docs, tests, or development artifacts.
9. The user wants a tag and manual workflow for the build. Do not create/push a tag, dispatch a workflow, publish an asset, or create a GitHub Release until the user explicitly approves each action. First prepare and inspect the workflow and package plan.

### Documentation precedence

This Section 27 is the current handoff for the pre-release phase and supersedes older historical notes elsewhere in this document that say scene synchronization or Scene Status is undecided, or that CI is still pending. Earlier sections remain as historical investigation/decision records, not the current task list.
