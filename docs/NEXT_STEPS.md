# Next implementation phase: Tesseract VP Home Assistant integration

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation`  
**Documentation baseline:** `43e030784649df2f63880c1b55c259f2ff9cfbc9` (the current remote head when this prompt was refreshed)  
**API contract:** `docs/API-nightly-20261229.md`  
**Handoff:** `docs/HANDOFF.md`  
**Latest code CI:** [Run #210](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53205387080) — 58 pytest tests passed; Ruff, Hassfest, and JSON validation passed.

## Starting assumptions

- Assume the latest `feature-validation` integration is installed and loaded successfully in Home Assistant unless the user reports a problem. Do not begin with installation troubleshooting.
- Current entity inventory: 39 sensors, 7 binary sensors, 1 HDMI input switch, 6 Number controls, 12 Select entities, 3 DTM recall buttons, plus one button per saved scene.
- Implemented functionality includes playback/event monitoring, input/output signal parsing, settled Picture Delay, Audio Match Delay, processing/DTM telemetry, named DTM recall buttons, source-profile Selects, output HDR mode/frame-rate/HDMI range Selects, action-only Load Preset, saved-scene buttons, optional opt-in webhooks, and HA entity categories.
- DTM preset names are read from `GET /api/dtm-presets`; stable entity IDs remain slot-based. The API does not provide active DTM slot readback. DTM slot saving remains deferred.
- The latest code commit `a6defaa58506dccc7446e33d06af29e29f8dc37c` passed CI run #210 with 58 tests and all other active checks. Documentation updates after that commit trigger a separate documentation-head CI run; inspect it before further changes.
- HACS compliance is explicitly on hold. Do not re-add the HACS workflow job or work on license, repository description/topics, or brand artwork unless the user reopens HACS.
- Remote GitHub is authoritative. Work only on `feature-validation`; `main` remains untouched.
- Do not create a PR, merge, tag, release, or publish anything without explicit approval.

## First task: read the current remote state

1. Fetch the current remote branch head and inspect the latest Actions run. Do not assume the documentation baseline SHA is still current.
2. Read `docs/HANDOFF.md`, this file, the README, and `docs/API-nightly-20261229.md`.
3. Inspect current API client/coordinator/entity/test code before editing. Preserve existing entity IDs, categories, and behavior.
4. Treat the captured read-only evidence in Sections 13 and 16 of the handoff as the baseline. Do not ask the user to re-paste the same status or EDID snapshots unless a specific question needs a new operating condition.

## Next implementation target: read-only projector and EDID diagnostics

The output-configuration batch is complete. The API audit identified the next useful candidates:

### 1. PJLink status — first candidate

The documented `GET /api/pjlink` response includes projector host, connection readiness, last command/reply/latency, error, and a `black` object with full-black state, mute count, and skipped count.

- Inspect the exact payload shape in the API reference and current device evidence if available.
- Add only read-only API client/coordinator support and tests initially.
- Consider one Diagnostic sensor with compact state/attributes for readiness, last response latency, last error, and blank state.
- Confirm that polling does not trigger unwanted connection behavior and choose a conservative refresh interval.
- Do not add PJLink power, blank, mute, host, or password controls in this batch.

### 2. EDID status — second candidate

The documented `GET /api/edid` response describes builder mode, whether it is applied, receiver EDID, and delay metadata. The captured user snapshot confirms mode 1, applied 1, builder label `Cube VP`, receiver label `DRAGON`, and a 256-byte generated EDID.

- Inspect the full documented structure and current code before choosing fields.
- Prefer one compact Diagnostic sensor for selected/applied state, builder/receiver identity, generated EDID length, and CEC delay status/value.
- Do not copy the full EDID byte array into entity state or attributes.
- Confirm refresh cost and unavailable/error behavior.

### 3. CEC summary — evaluate after PJLink/EDID

`GET /api/cec` reads a cached driver log and returns scan age/state, devices, active route, audio volume/mute, capabilities, and route data. A single summary sensor may be useful, but avoid dynamic per-device entities until device identity and stability are understood.

- Do not call `POST /api/cec?do=scan`; a scan takes about two seconds of bus time.
- Do not issue CEC power, route, key, volume, or configuration actions without explicit approval.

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
