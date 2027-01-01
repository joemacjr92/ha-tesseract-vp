# Next implementation phase: Tesseract VP Home Assistant integration

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation`  
**Starting commit:** `1f6ee961ef489357a38d0a591e7303ab056d487b` (documentation update may advance this)  
**API contract:** `docs/API-nightly-20261229.md`  
**Handoff:** `docs/HANDOFF.md`

## Starting assumptions

- Assume the latest `feature-validation` integration installed and loaded successfully in Home Assistant. Do not begin with installation troubleshooting unless the user reports a problem.
- The existing playback, signal, processing, Number, Button, Select, binary-sensor, and HDMI-switch entities are already implemented. Preserve all existing entity IDs and behavior.
- The first three feature batches are CI-validated. CI run #108 passed Ruff, pytest, and JSON validation. These are mocked/automated tests, not live write validation.
- Remote GitHub is authoritative. Work only on `feature-validation`; `main` remains untouched.
- Do not create a PR, merge, tag, release, or publish anything without explicit approval.

## First task: audit before editing

1. Fetch the current remote branch head and inspect the latest code, tests, README, and handoff. Do not rely on the starting SHA if the branch has advanced.
2. Read `docs/API-nightly-20261229.md` and the current Number/Select/coordinator/API implementations.
3. Use only read-only evidence to inspect the current `/api/status` values for `params`, `limits`, `defaults`, and `peak`. In particular, clarify `target_nits_hdr = 0` against the API's mode-dependent `peak.key`: HDR target is active while HDR10 goes out; SDR target is active otherwise. The user's hypothesis is that zero means the HDR target is inactive when HDR output is off or HDR is tone-mapped to SDR. Treat this as a hypothesis until confirmed across output modes. Do not change the current Number entity range or expose zero as writable without evidence.
4. Confirm exact current device types/options for `out_hdr`, `out_rate`, `out_gamut`, `low_latency`, and `hdmi_range`. The API docs describe:
   - `out_hdr`: 0 SDR, 1 HDR10, 2 HDR passthrough, 3 SDR-gamma picture with HDR films flagged HDR10 (JVC separate-HDR-mode workflow).
   - `out_rate`: 0 app default, 1 match film.
   - `hdmi_range`: 0 Auto/source AVI flag, 1 Limited, 2 Full.
   - `out_gamut` and `low_latency`: exact allowed values/types must come from the device's status limits/defaults.
5. Check whether those parameters are already present in a complete preset or source-profile workflow and whether changing one parameter has any side effects documented by the API.

## Implementation target: output configuration batch

After the audit confirms exact schemas, implement native HA controls for the supported output settings. Use Select entities for enumerated settings and Switch only for a genuine boolean. Read current state from `/api/status.params`; use the device's exact limits/options; serialize form-encoded writes through the existing API client; immediately read back state; surface errors without optimistic state. Preserve all current entities and unique IDs.

Add API request tests, coordinator/readback tests, HA lifecycle/entity tests, invalid-value tests, unavailable/malformed response tests, and recovery tests. Update translations, README, and handoff. Add no live write tests.

## Subsequent candidates

After output controls are complete and stable, inspect read-only `GET /api/picture` for a compact diagnostic sensor representing clipping/crush/output levels. Then assess `GET /api/edid` and existing HDMI telemetry for useful sink/receiver negotiation diagnostics. Avoid routine polling of high-volume visual endpoints (`/api/scopes`, `/api/wavehist`, `/api/frame`, `/api/thumb`).

Add Hassfest and HACS checks to CI where practical, and finish service lifecycle/error-path coverage. Keep the deferred HDMI input switch investigation out of scope.

## Hard boundaries

- No live Tesseract setting/profile writes, HDMI changes, or other device state changes without explicit approval.
- No calibration/LUT actions, firmware updates, webhook replacement, power/sleep changes, or other consequential operations without separate approval.
- Do not touch HTP-1, existing HA automations, or the separate Unfolded Circle integration/repository.
- No PR, merge, tag, release, publication, or changes to `main` without explicit approval.
- Work in coherent batches; do not pause for routine approval within this already-approved feature-expansion scope. Ask only when an unresolved API fact or consequential action truly requires user input.
- At completion, update `docs/HANDOFF.md` with commit(s), tests, CI run, outstanding issues, and the next step.