# Next chat: Home Assistant entity review and API opportunity audit

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation` ONLY  
**API reference:** `docs/API-nightly-20261229.md`  
**Continuity:** Read `docs/HANDOFF.md`, especially Section 18, and this file before proceeding.

## Starting point

The user is installing/testing the latest native HA integration update. Assume installation succeeded unless the user reports a problem.

Latest known implementation commit: `a40b7681b83d36a8cf8a47a2430f60d2b806665f`. Latest known Actions run: [#245](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53210489674), successful; Ruff, Hassfest, JSON validation, and 65 pytest tests passed. Fetch the remote branch and inspect the newest Actions run again before any work.

The recent batch added:
- Aspect Ratio Override Select.
- All 18 UC-parity picture adjustment Number controls.
- OSD toggle and Up/Down/Left/Right/Select/Back buttons.
- PJLink and EDID read-only Diagnostic sensors were implemented in the immediately preceding batch.
- Existing useful signal coverage was compared against the UC `/api/info` parser; do not duplicate those sensors.

## Main task: show the user what exists in HA

Do not start by adding more features. First perform a complete audit of every existing Home Assistant entity and service. Organize the inventory by API endpoint and related functional area, not simply by platform.

For each individual entity, show:
- Friendly name and actual entity ID/unique ID.
- Entity platform (sensor, binary sensor, number, select, button, switch).
- API endpoint or source data.
- Brief plain-English description of what it reports or controls.
- Functional class: primary status, everyday control, advanced/specialist control, or diagnostic.
- Your recommendation and why: Keep enabled or Candidate to disable.
- An explicit **Keep** / **Disable** checkbox or equivalent decision control for the user.

Important: disabling is not removing. Preserve the entity definition, unique ID, and code. Do not delete entities, remove API support, or apply any disable choice until the user has reviewed and explicitly confirmed it. Separate your recommendation from the user's decision; do not treat a suggested default as consent.

Include dynamic entities such as saved-scene buttons and explain their count depends on the device's saved scenes. Include services and webhook capabilities in a separate section, even though they are not entities.

Review the usefulness of the current entities critically:
- Is every low-level DTM metric useful in HA, or would it be better as attributes/diagnostics?
- Are all 20 input/output signal sensors valuable outside troubleshooting?
- Do PJLink and EDID diagnostics justify their refresh and entity clutter?
- Are all 18 picture adjustment sliders useful as HA entities?
- Are OSD/navigation buttons useful in dashboards/automations?
- Is the action-only Load Preset Select intuitive, or should users rely on services/buttons?
- Is the HDMI input switch worth exposing, given that it changes the video path?
- Are profile, scene, and DTM controls duplicated across services and entities?
- Can entity categories and dashboard organization solve clutter without disabling useful entities?

Use clear endpoint groupings. Do not make one unstructured list or only give platform totals. Recompute the entity counts from the current remote source; previous documentation counts may be stale.

## Secondary task: what else could HA expose?

Read the complete API reference and compare it with current code. Produce a separate prioritized opportunity list. For each candidate, explain:
- What the API provides and the relevant endpoint/method.
- What HA entity, service, or event would be added.
- Practical user/automation value.
- Polling/request cost and impact on the serialized API.
- Risk, reversibility, and any required live evidence.
- Whether it is read-only or state-changing.

Consider cached CEC summary and read-only calibration/LUT metadata, but do not assume they should be implemented. Do not interpret the known idle `/api/picture` sample as meaningful active-video data.

## Likely areas to scrutinize

- `/api/events`: playback and session state.
- `/api/info`: input/output signal details.
- `/api/status`: DTM telemetry, picture controls, processing values, aspect metadata.
- `/api/hdmi`: input state and picture delay (paired with status).
- `/api/match`: audio match delay.
- `/api/health`: device health.
- `/api/pjlink`: projector connection/full-black diagnostics.
- `/api/edid`: EDID identity and applied-state diagnostics.
- `/api/dtm-presets`: saved DTM names and recall actions.
- `/api/profiles`, saved presets and `/api/scenes`: profiles, preset actions and scene buttons.
- `/api/osd` / `/api/key`: remote-style controls.
- `/api/cec`: cached CEC state only; never scan the bus.
- `/api/calib` and `/api/lut-library`: read-only metadata only.

## Boundaries

- Work only on `feature-validation`; `main` is release-ready and must remain untouched.
- GitHub remote is authoritative. Inspect code/docs/tests before speculation or edits.
- Do not touch `joemacjr92/uc-intg-tesseract` or any UC repository.
- No live Tesseract settings writes, HDMI switching, PJLink commands, CEC scans/controls, webhook registration/testing/removal, calibration/LUT operations, firmware changes, or other device-state changes without explicit approval.
- Do not change HA configuration or automations.
- No PR, merge, tag, release, publication, or manual workflow dispatch without explicit approval.
- HACS remains on hold.
- Do not guess `out_gamut` or `low_latency` enum meanings.
- Do not poll `/api/picture`, `/api/scopes`, `/api/wavehist`, `/api/thumb`, or `/api/frame` routinely. An active-video picture sample is required before interpreting picture metrics.
- Do not implement the new API candidates during the inventory phase. First present the complete Keep/Disable review and prioritized opportunities, then wait for the user's decisions.

## Expected outcome

A complete, readable, endpoint-organized HA entity inventory with an individual Keep/Disable decision for every current entity, plus a separate ranked list of worthwhile additions. The user will make the curation decisions in the new chat. After explicit confirmation, implement only the approved enable/disable choices and update documentation/tests/counts.
