# Handoff: Tesseract VP Home Assistant Integration

**Repository:** joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation`  
**Current phase:** Monitoring implementation live-verified; first native controls, DTM recall, source-profile selectors, and expanded telemetry implemented on `feature-validation`. New write controls are mocked-tested only; live write validation remains approval-gated.  
**Current branch HEAD before this handoff update:** `c1fd3604ec9b5b3a384e4b8a92ceaeb319a2f46e`  
**Latest successful CI run:** [Run #107 — 53188521486](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53188521486)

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
- Supplementary refresh intervals: `/api/info` 30 s, `/api/hdmi` 15 s, `/api/status` 30 s, `/api/match` 30 s, `/api/health` 60 s, and DTM/preset/profile metadata 60 s.
- Supplementary endpoint failures retain the last successful snapshots and do not take event-backed playback entities offline.
- Initial event history is not replayed into Home Assistant. Cursor gaps and resets are detected and logged; current state is used to resynchronize.
- Home Assistant event bus event: `tesseract_vp_event`, with `entry_id` and the original event object.

### Entity inventory

Current code defines **33 sensors, 6 binary sensors, 1 switch, 6 Number entities, 3 Button entities, and 5 Select entities** per configured device.

**Playback/event sensors (6):** Source, HDR format, Output mode, Aspect ratio, Source resolution, Frame rate.

**Input/output signal sensors (20):** Input resolution, input frame rate, codec, decoder, FEL, processing, HDR format, colour and gamut; HDMI output mode, output format, signal, colour, gamut, refresh rate, VIC, TMDS clock, trim, PQ sink and output mapping.

**Processing/HDMI telemetry sensors (7):** Picture delay, Audio match delay, Tone mapping peak, Scene cuts, Detected vertical bars, Detected horizontal bars, Black Floor Estimate.

**Binary sensors (6):** Playing, Paused, Watching, ALLM, Dynamic tone mapping, Device problem.

**Switch (1):** HDMI input.

**Number controls (6):** SDR Target Nits, HDR Target Nits, Tone Mapping Clip Nits, Tone Mapping Punch, Lookahead Frames, HDMI Lookahead Frames.

**Buttons (3):** Recall DTM Preset slots 1–3. Slot names are read from `/api/dtm-presets`; the API does not report the active slot, so these are action buttons rather than a stateful Select.

**Selects (5):** Game, HDMI, Film, Video, and SDR source-profile assignments. Options come from `/api/presets`; current mappings come from `/api/profiles`.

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

## 8. Expanded feature direction — user-approved scope

The user has authorized a broader feature audit and phased expansion of the native Home Assistant integration. The requested initial controls are:

- **DTM Preset** selection.
- **SDR Target Nits** — API parameter candidate: `target_nits`.
- **HDR Target Nits** — API parameter candidate: `target_nits_hdr`.

The user explicitly clarified the names SDR Target Nits and HDR Target Nits and wants the integration expanded beyond these three items. Implement in cohesive batches after verifying each API contract. Preserve all existing entity IDs.

### Verified current implementation facts

- The integration already exposes `tesseract_vp.load_dtm_preset`, slots 1–3, using `GET /api/preset?dtm=N`.
- There is no HA Select, Number, or Button platform yet.
- The coordinator already polls `/api/status` every 30 seconds and retains the returned status mapping, including the observed `params` and `peak` structures.
- Tone mapping peak is existing read-only telemetry. It must remain distinct from configured SDR/HDR target-nits controls.
- The current integration has 32 sensors, 6 binary sensors, 1 switch, and 4 services.
- The separate Unfolded Circle Tesseract integration is useful corroborating reference material for the DTM slot names and loading behavior, but is not the authority for the native integration's API contract.

### API evidence and outstanding verification

- The upstream Tesseract VP control-page simulator shows `target_nits` and `target_nits_hdr` in `/api/status` parameters and models updates through `POST /api/params` using form-encoded values.
- The simulator is not a substitute for the installed firmware's API documentation. Its sample range and HDR zero/inheritance behavior must not be hard-coded until verified.
- The upstream UC integration uses `GET /api/dtm-presets` with a `slots` list containing slot numbers and names, and recalls a slot through `GET /api/preset?dtm=N`. This supports the candidate design, but confirm the endpoint and response on the installed Tesseract version.
- Do not claim the active DTM slot is known unless the device API explicitly reports it. If no active-slot readback exists, design the HA control as an action/recall control with honest state semantics rather than a Select that falsely implies synchronized active state.
- Before implementing target-nits controls, verify the parameter keys, form/body encoding, response behavior, accepted bounds, numeric precision, persistence, readback behavior, and whether HDR value 0 means inherit/automatic.

### Broad capability inventory

The following is a candidate inventory based on the current integration and upstream Tesseract VP feature description. It is not a claim that every item has a supported public API endpoint.

| Area | Existing coverage | Candidates for expansion |
|---|---|---|
| Playback and source | Event-backed source, playing, paused, watching, HDR, output mode, aspect, resolution, frame rate, ALLM, DTM | Additional source/application and playback state only if event/API exposes useful stable values |
| Tone mapping | DTM on/off, curve peak, selected scene/bar telemetry | DTM preset recall; SDR/HDR target nits; brightness, punch, highlights, highlight colour, shadows, depth, white-hot, clip guard, scene brightness, adaptation speed, auto black floor |
| Input/output signal | Input/output resolution, rate, codec/decoder/FEL, colour/gamut, format, VIC, TMDS, trim, PQ sink, mapping | More complete HDMI/EDID and signal negotiation status where available |
| Output configuration | Read-only output telemetry | Colour format, bit depth, resolution, refresh policy, colour space, range, SDR/HDR output mode; only expose controls with safe readback and known valid options |
| Processing | Current DTM/ALLM flags and HDMI delay telemetry | Low-latency mode, look-ahead/processing switches, upscaling/downscaling and chroma options |
| Aspect, masking, geometry | Aspect ratio telemetry | Fit/fill, top/bottom fit, scope zoom, anamorphic modes, edge masking and bar detection controls |
| Audio and HDMI timing | Picture delay, audio-match delay, HDMI/HDCP telemetry | Additional audio status and HDMI link diagnostics; keep receiver/HTP-1 control out of scope |
| Device and diagnostics | Device problem sensor, API info and diagnostics snapshot | Firmware/software version, uptime, update state, API capability/version information and structured health details |
| Calibration | No native calibration controls | Calibration/LUT status and safe operations only after separate API and workflow review; never start or upload calibration jobs implicitly |

### Recommended implementation sequence

1. **API contract verification and inventory freeze.** Obtain the installed firmware's `API.md` and read-only responses for `/api/status`, `/api/dtm-presets`, and any relevant capability/config endpoints. Compare with the upstream release documentation and current integration code.
2. **Tone-mapping controls.** Implement DTM preset recall, SDR Target Nits, and HDR Target Nits. Keep measured curve peak telemetry separate. Use HA Select/Number/Button entities according to truthful API state semantics.
3. **Remaining tone-mapping controls.** Add the useful live-adjustment controls in a coherent batch, with correct ranges/options, optimistic-state avoidance, readback, and robust error handling.
4. **Output and processing controls.** Add only settings with documented API support, stable readback, and safe valid options. Do not modify the HDMI switch behavior; its investigation remains deferred.
5. **Telemetry and diagnostics expansion.** Add useful status sensors, prefer attributes for tightly related low-value detail, and avoid one entity per raw API field.
6. **Aspect/masking and advanced features.** Evaluate after the core controls and output/processing layers are stable. Calibration/LUT and firmware-update actions require separate risk review.
7. **Validation and documentation.** Add API unit tests, HA entity lifecycle tests, error/recovery tests, Hassfest/HACS checks where practical, update README and this handoff, and distinguish CI results from live HA/device verification.

The user has asked to pick up the pace. Work in related batches and avoid unnecessary approval pauses for routine, low-risk implementation within this approved scope. However:
- Do not guess API schemas or write semantics.
- Do not run live write operations or change device settings without explicit approval.
- Do not perform calibration, firmware update, webhook replacement, or similarly consequential actions without separate explicit approval.
- No PR, merge, tag, release, publication, or changes to `main` without separate explicit approval.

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

The existing measured Tone Mapping Peak sensor remains separate from configured target values. Controls use the documented form-encoded API writes and read-only endpoints for state. The device's HDR target default is reported as zero while its limits start at 20; the API does not define zero's meaning. The integration exposes the device default/limits as attributes and does not present zero as an automatic/inherit option.

Home Assistant organization is implemented with Configuration, Diagnostic, and uncategorized primary entities. The README and Section 12 document the approach and suggested user-managed dashboard sections.

CI run #107 passed all three jobs: Ruff, pytest, and JSON validation. These are automated/mocked tests, not live tests of the new controls. No live setting/profile writes were performed. Hassfest and HACS validation are not currently included in the workflow.

Next step: install the updated `feature-validation` branch in the user's HA instance and verify entity creation, read-only state, and categories. Keep live write testing approval-gated. Do not modify dashboards or HA configuration automatically.

No Home Assistant configuration changes, PR, merge, tag, or release were made. `main` remains untouched.

## 12. Home Assistant entity organization

### Entity-category implementation

- Primary playback/event sensors and Playing/Paused/Watching binary sensors remain uncategorized.
- Number, Select, DTM recall Button, and HDMI input Switch entities use Configuration.
- Input/output signal sensors, processing/delay telemetry, Black Floor Estimate, ALLM, DTM state, and Device Problem use Diagnostic.
- Added HA entity-registry assertions to protect this organization. Dashboard sections remain user-managed; no dashboard/configuration edits are performed by the integration.

The user asked how to keep a larger entity set organized in the HA UI. The integration now applies native HA entity categories: playback/status remains uncategorized, user controls are Configuration, and technical telemetry/health is Diagnostic. Home Assistant does not provide arbitrary integration-defined named sections within a device page. The recommended native approach is:

- Keep related entities attached to the same Tesseract VP device.
- Implemented `EntityCategory.CONFIG` for Number, Select, Button, and HDMI Switch controls. HA displays these in a separate Configuration section on the device page.
- Implemented `EntityCategory.DIAGNOSTIC` for input/output signal sensors, picture/audio delay, tone-mapping telemetry, black-floor estimate, ALLM, DTM state, and device health. HA displays these in a separate Diagnostic section.
- Leave primary user-facing playback/status entities uncategorized so they remain among the device's main entities.
- Use short, clear entity names and translation keys with `has_entity_name = True`; preserve existing unique IDs/entity IDs.
- Do not create synthetic HA Group entities just to visually sort controls. The Group integration combines entities into a new logical entity; it is not a UI folder system.
- For finer grouping, document a suggested Lovelace dashboard with sections/cards named **Playback**, **Tone Mapping**, **Input/Output**, **Processing**, and **Diagnostics**. Do not create or edit the user's dashboard automatically.
- Labels are a user-managed organization/filtering aid in HA. Do not assume the integration can or should assign arbitrary user labels automatically.

This approach uses HA's actual entity categories for the device page and dashboard sections for the finer functional grouping. It also avoids hiding important controls from device-wide actions accidentally: configuration/diagnostic entities are intentionally excluded from default whole-device/area actions and default voice-assistant exposure.

