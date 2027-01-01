# Next implementation phase: Tesseract VP Home Assistant integration

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation`  
**PJLink/EDID implementation baseline:** `3551b115ad3c5cac4c88c74571a91aa6cc19ab22` (current code/test tip before the documentation update; final automatic CI run is still pending)  
**API contract:** `docs/API-nightly-20261229.md`  
**Handoff:** `docs/HANDOFF.md`  
**Previous baseline CI:** [Run #212](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53206284784) passed all four jobs (58 tests, Ruff, Hassfest, JSON). The PJLink/EDID feature's final CI result must be taken from the latest run on the final documentation commit.

## Starting assumptions

- Assume the latest `feature-validation` integration is installed and loaded successfully in Home Assistant unless the user reports a problem. Do not begin with installation troubleshooting.
- Current entity inventory: 41 sensors, 7 binary sensors, 1 HDMI input switch, 6 Number controls, 12 Select entities, 3 DTM recall buttons, plus one button per saved scene.
- Implemented functionality includes playback/event monitoring, input/output signal parsing, settled Picture Delay, Audio Match Delay, processing/DTM telemetry, named DTM recall buttons, source-profile Selects, output HDR mode/frame-rate/HDMI range Selects, action-only Load Preset, saved-scene buttons, optional opt-in webhooks, HA entity categories, read-only PJLink diagnostics (60 s), and compact EDID diagnostics (5 min).
- DTM preset names are read from `GET /api/dtm-presets`; stable entity IDs remain slot-based. The API does not provide active DTM slot readback. DTM slot saving remains deferred.
- PJLink/EDID implementation code and tests are on `feature-validation`; the code/test tip before this documentation update is `3551b115ad3c5cac4c88c74571a91aa6cc19ab22`. The first intermediate run #222 failed; Ruff findings, malformed-EDID parsing, coordinator cache-test setup, and diagnostics mocks were corrected afterward. Inspect the latest Actions run on the final documentation commit before further work; do not assume an intermediate run is representative.
- HACS compliance is explicitly on hold. Do not re-add the HACS workflow job or work on license, repository description/topics, or brand artwork unless the user reopens HACS.
- Remote GitHub is authoritative. Work only on `feature-validation`; `main` remains untouched.
- Do not create a PR, merge, tag, release, or publish anything without explicit approval.

## First task: read the current remote state

1. Fetch the current remote branch head and inspect the latest Actions run. Do not assume the documentation baseline SHA is still current.
2. Read `docs/HANDOFF.md`, this file, the README, and `docs/API-nightly-20261229.md`.
3. Inspect current API client/coordinator/entity/test code before editing. Preserve existing entity IDs, categories, and behavior.
4. Treat the captured read-only evidence in Sections 13 and 16 of the handoff as the baseline. Do not ask the user to re-paste the same status or EDID snapshots unless a specific question needs a new operating condition.

## Next implementation target: evaluate cached CEC summary

PJLink and EDID read-only diagnostics are implemented. The next task is an evidence-based evaluation of whether one compact CEC summary sensor adds useful information beyond the existing integration. The API reference states that `GET /api/cec` reads the CEC driver's cached frame log and does not put anything on the bus.

### 1. Cached CEC summary — evaluate, do not scan

Review the documented response fields: generation, own logical/physical address, scan state/age, cached devices, active route, audio volume/mute, route rules, Fire OS behavior, and recent log.

- Inspect the exact API reference and existing code/test structure before proposing fields.
- If worthwhile, prefer one Diagnostic summary sensor with a small, stable set of attributes (cached device count/identities, active route, scan age/state, and audio status); avoid per-device entities unless identity stability and entity churn are justified.
- Use only `GET /api/cec`. Do not call `POST /api/cec?do=scan`; a scan consumes bus time. Do not add CEC power, routing, key, volume, or configuration controls.
- Choose a conservative refresh interval because the device serializes API requests. Retain last-good data and test initial failure/recovery.
- Evaluate first and document the recommendation before adding the sensor; do not assume a CEC sensor is automatically useful.

### 2. Picture diagnostics — wait for active-video evidence

The recorded `GET /api/picture` snapshot was idle (`frame=0`, all measured values zero). It cannot establish active clipping, crush, levels, or picture statistics.

- Obtain a fresh `GET /api/picture` sample while real video is actively playing before designing an entity.
- Do not poll `/api/picture` routinely or build an entity from the idle sample.

## Additional API candidates

- `GET /api/picture`: potentially useful clipping/crush/output-level diagnostics. The captured snapshot was idle (frame 0 and zero metrics); obtain an active-video sample before designing an entity. Do not add routine polling yet.
- `GET /api/calib` and `GET /api/lut-library`: specialist SDR/HDR 1D/3D LUT metadata and calibration-state diagnostics. Read-only metadata may be considered later; all LUT uploads, toggles, clearing, patch generation, and Resolve/PGenerator changes remain approval-gated.
- Existing `/api/status` includes aspect-lock metadata (`kept.why`, `cut`, `cut_most`, `seen_v`, `seen_h`) and histogram/curve data. Inspect the current sensor implementation before adding any additional aspect/masking or processing entities to avoid duplication.
- Keep `out_gamut` and `low_latency` deferred until their enum meanings are documented. Numeric ranges alone are insufficient to invent labels.
- Keep `/api/scopes`, `/api/wavehist`, `/api/thumb`, and `/api/frame` out of periodic polling; these are visual/measurement endpoints and Tesseract serializes API requests.

## Testing and documentation requirements

For each approved read-only entity batch:
- API request construction and payload parsing tests.
- Coordinator refresh cadence, caching, and endpoint-failure tests.
- HA entity setup, values, attributes, entity categories, unavailable/malformed payload, and recovery tests.
- Verify the existing 58 tests continue to pass.
- Update README, `docs/HANDOFF.md`, and this `docs/NEXT_STEPS.md` with implementation details, exact commits, CI results, deferred items, and the next step.
- Do not claim live validation unless the user supplies or explicitly authorizes it.

## Hard boundaries

- No live Tesseract setting/profile writes, HDMI changes, PJLink commands, CEC controls/scans, calibration/LUT actions, firmware updates, webhook registration/test/removal, power/sleep changes, or other device-state changes without explicit approval.
- Do not change the deferred HDMI input switch behavior.
- Do not touch HTP-1, existing HA automations, or the separate Unfolded Circle integration/repository.
- No PR, merge, tag, release, publication, manual workflow dispatch, or changes to `main` without explicit approval.
- HACS work remains deferred.
- Work in coherent batches. Do not pause for routine approval within the already-approved read-only feature-expansion scope; ask only when an unresolved API fact or consequential action truly requires user input.


## PJLink/EDID implementation notes

- PJLink status is a connection-readiness sensor, not a projector power-state sensor. Attributes include the documented last command/reply/latency, API error, and full-black state (0 Off, 1 Waiting, 2 Picture off now), mute count, and skipped count.
- EDID status uses the captured `mode`, `applied`, `src`, `label`, `now`, `avr`, `len`, `delay`, `delay_ms`, `delay_display_ms`, and `msg` fields. It decodes the builder and receiver monitor-name/vendor identity and generated length; raw EDID strings are not entity attributes.
- Both endpoints are read-only GETs. PJLink refreshes every 60 s; EDID every 5 min. Errors preserve last-good snapshots and leave initial state Unknown until a valid response arrives.
- Tests cover GET request shape, cache cadence, failure/recovery, HA entities/categories/attributes, malformed payloads, and raw-EDID exclusion.

## Hard boundaries (carry forward)

- Work only on `feature-validation`; `main` remains untouched.
- No PR, merge, tag, release, publication, or manual workflow dispatch without explicit approval.
- HACS remains deferred. Do not change repository metadata, license, or branding.
- No live Cube setting writes, HDMI changes, PJLink commands, CEC controls/scans, calibration/LUT operations, webhook actions, firmware changes, or other device-state changes without explicit approval.
- Do not investigate or change the HDMI input switch without approval.
- Do not guess `out_gamut` or `low_latency` enum meanings. DTM slot saving remains deferred.
- Do not request another idle `/api/picture` sample; only an active-video sample can resolve that question.


## Completed: UC control parity

The cross-repository audit identified three groups of useful UC-only controls; these are now implemented on `feature-validation`:
- Aspect Ratio Override Select (Auto, 1.78, 1.85, 2.00, 2.20, 2.39, 2.76).
- All 18 UC picture adjustment Number sliders with original UC ranges/scales and live status readback.
- OSD toggle and Up/Down/Left/Right/Select/Back buttons.

The UC `/api/info` parser was compared with HA's sensor inventory. HA already covers the useful signal fields; no additional signal sensors were warranted. Do not modify `uc-intg-tesseract`.
