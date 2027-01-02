# Tesseract VP for Home Assistant

A native Home Assistant integration for Tesseract VP.

## Project status

Active development and validation on `feature-validation`; `main` remains reserved
for release-ready code. The previous green baseline was Actions run #212 (58 pytest
tests, Ruff, Hassfest, and JSON validation). PJLink/EDID diagnostics and four new
tests have since been added through code/test commit `3551b115ad3c5cac4c88c74571a91aa6cc19ab22`.
Intermediate run #222 failed before subsequent lint/test fixes; the final code/test
tip still needs a completed Actions run. HACS compliance is intentionally deferred.

## Initial implementation

- UI configuration using the device host and API port (default `8090`).
- One event coordinator per configured Tesseract VP.
- Event polling through `GET /api/events?since=N` every two seconds.
- Initial state snapshot without replaying the device's retained event history.
- Home Assistant event bus notifications named `tesseract_vp_event`.
- Playback sensors: source, HDR format, output mode, aspect ratio, source
  resolution, and frame rate.
- Input/output signal sensors parsed from `/api/info`: input resolution,
  frame rate, codec, decoder, FEL, processing, HDR format, colour and gamut;
  output mode, format, signal, colour, gamut, refresh rate, VIC, TMDS clock,
  trim, PQ sink and output mapping.
- Picture delay is published only from a paired `/api/hdmi` and
  `/api/status` snapshot after `hdmi_delay.state` reports `held`. A source,
  frame-rate, resolution or HDR transition clears the old value immediately
  and retries the paired read every two seconds for up to 20 seconds. Failed
  or unsettled reads remain unavailable rather than exposing stale timing.
- Audio match delay from read-only `/api/match`, with source path, frame rate,
  sound format, measured/fallback status and allowed range as attributes.
- Processing diagnostics from `/api/status`: tone-mapping curve peak, raw peak,
  average highlights, scene target, target raw, cluster peak, DTM reason, DTM
  Held, scene cuts, detected vertical/horizontal bar percentages (including
  retained-shape reason and cut/bar measurements as attributes), and
  black-floor estimate.
- Screen-masking automation support: Mixed Film Handling and Keep Preference
  configuration Selects, plus Follow, Lock, and Toggle Lock aspect action
  buttons. These expose Tesseract's documented shape-retention controls and
  status; physical masking motors remain the responsibility of the user's
  separate Home Assistant hardware integration.
- UC-parity picture controls: 18 additional Number sliders (Brightness, Punch, Highlights, Highlight Colour, Shadows, Depth, Scene Brightness, Mid-tone Scaling, Mid-tone Contrast, Highlight Brightness, Highlight Dimming, White-hot, Clip Guard, Shadow Depth, Shadow Detail, Deep Lift, Auto Black Floor Limit, and Auto Black Floor Speed). Their UC-defined ranges, steps, API scales, offsets and precision are retained; live values and limits come from `/api/status`. Writes update only the selected `/api/params` key and refresh status. The Aspect Ratio Override Select offers Auto, 1.78, 1.85, 2.00, 2.20, 2.39 and 2.76. OSD and six navigation buttons are available; OSD toggling first reads visibility and refuses to guess if it is unknown.\n- Configuration controls: SDR Target Nits, HDR Target Nits, Tone Mapping Clip
  Nits, Tone Mapping Punch, Lookahead Frames, and HDMI Lookahead Frames Number
  entities. Values and limits are read from device status and written only when
  a user changes a control. DTM preset recall buttons are ordinary uncategorized
  operational actions; their saved slot names are discovered from
  `/api/dtm-presets` and used in the visible names (for example,
  `Tone Mapping Recall DTM Preset 1: Cinema`).
- Diagnostic Black Floor Estimate sensor from `/api/status.black_floor`.
- Read-only Diagnostic PJLink Status sensor from `GET /api/pjlink`, refreshed every
  60 seconds. It reports connection readiness, last command/reply/latency, API
  error, and full-black state; no PJLink commands are exposed.
- Read-only Diagnostic EDID Status sensor from `GET /api/edid`, refreshed every
  five minutes. It reports applied state, selected mode, decoded builder/receiver
  identity, generated EDID length, and CEC delay metadata without raw EDID bytes.
- The device-reported default for HDR Target Nits may be `0` when the HDR target is inactive; the API identifies `target_nits_hdr` as the active peak key while HDR10 goes out and `target_nits` otherwise. This mode-dependent interpretation still needs read-only confirmation across output modes. Zero is not offered as a writable Number value.
- Source-profile Select entities for Game, HDMI, Film, Video, and SDR. Options
  are populated from saved presets; current assignments are read from
  `/api/profiles` and changes are sent only on user selection.
- Output configuration Select entities for Output HDR Mode (`out_hdr`),
  Output Frame Rate (`out_rate`), and Input HDMI Range (`hdmi_range`).
  Choices are limited to the explicit mappings in the installed API reference;
  every change is followed by `/api/status` readback.
- `out_gamut` and `low_latency` are not exposed yet: the current status
  snapshot supplies numeric ranges but the API reference does not define the
  meaning of each enum value, so the integration does not guess labels.
- Preset and scene actions: one uncategorized button per saved scene. The
  coordinator refreshes `/api/scenes` every 60 seconds and dynamically adds,
  renames, and removes scene buttons when the saved inventory changes. Only
  validated saved-scene snapshots can trigger cleanup; malformed data retains
  existing buttons, and removal is limited to scene entities owned by this
  integration. Built-in fallback scenes (`saved: false`) are excluded.
  Complete saved presets remain available through the `tesseract_vp.load_preset`
  service; no standalone selector is created because the API cannot report which
  complete preset is active. `/api/scenes` also reports the running scene and
  last-run result; these fields are not currently exposed as HA entities.
- HA device-page organization: Playback, Input, Output, Tone Mapping, Tone Mapping Adjustment, Synchronization, Navigation, Profiles, Presets, Scenes, Projector, and Device Health prefixes organize related names. Persistent settings use Configuration; technical signal/processing/health telemetry uses Diagnostic. Routine operational actions (Navigation, DTM preset recall, scene execution) and the HDMI video-layer switch are uncategorized. No dashboard is created or modified automatically.
- Binary sensors: playing, paused, watching, ALLM, dynamic tone mapping, DTM
  Held, and device health problems.
- HDMI input switch using `GET /api/hdmi` and `POST /api/hdmi?on=1|0`.
- Slower refresh of `/api/info` (30 s), `/api/hdmi` (15 s),
  `/api/status` (30 s), `/api/match` (30 s), `/api/health` (60 s),
  `/api/pjlink` (60 s), `/api/edid` (5 min), and DTM/preset/profile
  metadata (60 s).
- Automation services: run a named scene, load a saved preset, load a DTM preset,
  assign a preset to a source profile, and explicitly register, unregister, or
  test the optional webhook.
- No writes to Tesseract webhooks, rules, profiles, scenes, or settings during
  setup. Optional webhooks are configured in the integration options with a
  Home Assistant IPv4 address and port; this creates a random, local-only HA
  webhook endpoint but does not register it on the Cube. If you disable the
  listener, its last URL is retained so the unregister service can still remove
  it from the Cube. Unregister before changing the advertised host or port.
  Explicit services register the URL while preserving other destinations,
  remove only this
  integration's URL, and test delivery with `POST /api/webhooks?try=1` plus
  confirmation that the event actually reached this integration.

## Entity inventory

Per configured device, the current implementation creates 41 sensors, 7 binary
sensors, 1 HDMI input switch, 24 Number controls, 9 Select entities, 3 DTM
recall buttons, and one additional button for each saved scene. DTM button
friendly names use the API's saved slot names while entity IDs remain stable
and slot-based. Output Selects expose only API-documented choices and refresh
the device status after writes. Primary playback entities and routine operational
actions remain uncategorized; persistent settings use Home Assistant's
Configuration category; technical telemetry and health use Diagnostic.

## Install for development

Copy `custom_components/tesseract_vp` into the Home Assistant
`config/custom_components/` directory, restart Home Assistant, then add
**Tesseract VP** from Settings > Devices & services.

## API behavior and design constraints

Tesseract VP serves plain HTTP on port 8090 by default and handles one request
at a time. The integration serializes its requests and uses the event cursor
rather than polling `/api/status` for routine playback changes.

The event API retains the last 64 events. The initial request starts at
`since=0`, takes the current state snapshot and advances the cursor without
firing old events into Home Assistant. Subsequent events are fired on the HA
event bus with the original event object in the `event` field. A detected
event gap or cursor reset is logged and the current snapshot is used to
resynchronize state.

The API's `POST /api/webhooks` replaces the entire configured URL list.
Setup never calls it. The optional `register_webhook` service first reads the
existing list, appends only this integration's URL, writes the complete list,
and verifies the readback. `unregister_webhook` removes only that URL.
`test_webhook` uses the single-destination `?try=1` endpoint and waits for a
receipt at the local HA endpoint; it does not rely on the Cube's HTTP 200 alone.
After a webhook receipt, event polling is reduced to 15 seconds; an unannounced
event or missing URL restores two-second polling. Polling `/api/events` remains
the source of truth for event ordering and deduplication.

Supplementary `/api/info`, `/api/hdmi`, `/api/status`, `/api/match`,
`/api/health`, `/api/pjlink`, and `/api/edid` refreshes are deliberately
independent of the playback event poll. A failure in one of these endpoints
does not take the event-backed playback entities offline; supplementary data
retains its last successful snapshot until recovery. PJLink is read every 60
seconds and EDID every five minutes. Both use GET only: PJLink commands and EDID
configuration are not exposed. The EDID sensor publishes decoded identities,
length, applied state, and CEC delay metadata, never the raw EDID blocks.

## Available services

All services require selecting the configured Tesseract VP device.

- `tesseract_vp.run_scene`: run a named scene from `/api/scenes`.
- `tesseract_vp.load_preset`: load a complete saved preset.
- `tesseract_vp.load_dtm_preset`: load DTM slot 1, 2, or 3 without changing
  unrelated picture settings.
- `tesseract_vp.set_profile`: assign a preset to the `game`, `hdmi`,
  `film`, `video`, or `sdr` source kind. An empty preset clears the mapping.
- `tesseract_vp.register_webhook`: opt in to adding the configured local HA
  webhook URL to the Cube's existing list, preserving other destinations.
- `tesseract_vp.unregister_webhook`: remove only this integration's URL.
- `tesseract_vp.test_webhook`: send a test to only this URL and verify receipt.

## Current limitations

- CEC, IR, lens memory, aspect controls, and calibration/LUT features are not
  yet exposed as Home Assistant entities/services. Scene and profile
  functionality is available through services; profile assignments also have
  native Select entities.
- A read-only PJLink status sensor and compact EDID status sensor are now
  implemented. A cached CEC-summary sensor and calibration/LUT metadata remain
  candidates under review. The API opportunity audit and next steps are tracked
  in [docs/HANDOFF.md](docs/HANDOFF.md#16-api-entity-opportunity-audit--2027-01-01).
- `out_gamut` and `low_latency` are not exposed because their enum meanings are
  not defined by the installed API reference; numeric ranges alone are not
  enough to create safe, understandable Select options.
- Device discovery and automatic network scanning are not part of initial
  configuration; enter the host explicitly.


## Home Assistant Device page organization

Entity names use functional prefixes so related items are easier to find on the integration's Device page. The prefixes are intentionally consistent across entity platforms:

- **Playback** — event-backed source, HDR, output mode, aspect ratio, resolution, frame rate, and playback-state entities.
- **Input** and **Output** — /api/info signal details. Both remain Diagnostic entities, but their names keep the two ends of the video path easy to scan and compare.
- **Tone Mapping** — DTM state and telemetry, target/clip controls, lookahead, and DTM preset recall actions.
- **Tone Mapping Adjustment** — the 18 picture-adjustment sliders, clearly distinguished from the global tone-mapping controls.
- **Synchronization** — picture delay, audio match delay, and HDMI lookahead.
- **Navigation** — OSD and directional/selection/back buttons.
- **Profiles** and **Scenes** — source-profile assignment and saved-scene actions. Complete preset recall is service-only.
- **Projector**, **Output**, and **Device Health** — PJLink, EDID, and device-health diagnostics.

Home Assistant still separates entities by platform and entity category (Configuration, Diagnostic, or uncategorized). Functional prefixes provide consistent naming within those sections; they do not create custom Device-page folders. Input/output signal sensors remain Diagnostic, playback/session sensors and routine operational actions remain uncategorized, and persistent settings retain Configuration. No dashboard is included or prescribed.

Names are presentation only. Entity unique IDs and API behavior are preserved, so existing entity-registry IDs remain stable on an installed Home Assistant instance. No entities are disabled or removed as part of this organization work.


### Scenes

Saved-scene buttons are named with the **Scenes** prefix and synchronize automatically when scenes are added, renamed, or deleted in Tesseract VP. The read-only **Scenes Status** Diagnostic sensor reports whether a scene is running and exposes the running scene, last-run name/result/message/age, and saved-scene count as attributes. A scene event refreshes this status immediately; the existing 60-second scene inventory refresh remains the fallback. Scene definitions are still edited in Tesseract's WebUI.
