# Tesseract VP for Home Assistant

A native Home Assistant integration for Tesseract VP. This repository is in pre-release development; the current working branch is `feature-validation`. The `main` branch is reserved for the user-approved release baseline.

## Current development status

- Integration manifest version: `0.1.0` (not yet tagged or published).
- Latest reported validation: GitHub Actions run [#346](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53224335477) passed.
- HACS compliance is deferred.
- No release ZIP, tag, GitHub Release, or promotion to `main` has been authorized or performed.
- See [the development handoff](docs/HANDOFF.md) for architecture, decisions, API evidence, and branch guardrails.

## Feature overview

- UI setup for a Tesseract VP host and API port (default `8090`).
- Event-backed playback state and Home Assistant event-bus events (`tesseract_vp_event`), with supplementary read-only telemetry from the device API.
- Input/output signal details, HDR and processing diagnostics, picture/audio synchronization data, PJLink status, EDID status, and device health.
- Tone-mapping configuration and 18 picture-adjustment controls, with device-reported values/limits and readback after writes.
- Output HDR mode, output frame-rate, HDMI range, aspect-ratio override, source-profile assignment, and mixed-film handling/preference selectors.
- OSD/navigation, aspect follow/lock/toggle actions, DTM preset recall, and dynamically synchronized saved-scene run buttons.
- Read-only **Scenes Status** diagnostic sensor. It reports Running/Idle and attributes for the running scene, last run, and saved-scene count. Scene events trigger a refresh; the existing 60-second inventory refresh remains the fallback.
- Services for running scenes, loading complete presets or DTM presets, assigning source profiles, and optionally managing the HA event webhook.
- No dashboard is created or modified.

## Entity inventory

Per configured device, the current implementation creates:

| Platform | Entities |
|---|---:|
| Sensors | 41 |
| Binary sensors | 7 |
| Switches | 1 |
| Number controls | 24 |
| Select entities | 11 |
| Fixed buttons | 13 |
| Saved-scene buttons | One per valid saved scene |

The fixed buttons comprise seven navigation/OSD actions, three DTM preset recall actions, and three aspect-shape actions. Scene buttons are added, renamed, and removed as the validated saved-scene inventory changes. Built-in fallback scenes (`saved: false`) are not shown.

Entity names use functional prefixes such as Playback, Input, Output, Tone Mapping, Tone Mapping Adjustment, Synchronization, Navigation, Profiles, Scenes, Projector, and Device Health. Prefixes improve sorting/search on the Home Assistant Device page; they do not create custom folders. Persistent settings use the Configuration category, technical telemetry uses Diagnostic, and routine actions/playback state remain uncategorized.

## Manual installation (development)

1. Copy the repository's `custom_components/tesseract_vp/` directory into the Home Assistant configuration directory so the destination is `config/custom_components/tesseract_vp/`.
2. Restart Home Assistant.
3. Open **Settings → Devices & services → Add integration**, search for **Tesseract VP**, and enter the device host and API port (normally `8090`).

For a future release ZIP, the archive layout must have `tesseract_vp/` at its root, containing only the integration package files. Extract that folder into `config/custom_components/`. The release asset has not yet been built or published.

## Optional event webhook

Webhook support is optional. Normal operation works without it: the integration polls `GET /api/events` every two seconds.

When a webhook is configured and confirmed working, Tesseract can push event notifications to Home Assistant. The integration then refreshes promptly after a receipt and relaxes event polling from every 2 seconds to every 15 seconds. This can reduce repeated event-poll requests while allowing faster event-triggered refreshes. The event cursor poll remains the source of truth for ordering, deduplication, and recovery; if delivery appears incomplete, polling returns to 2 seconds.

To enable it:

1. In the integration's **Configure** options, enter the Home Assistant IPv4 address and HTTP port that the Tesseract VP device can reach (commonly `8123`). Leave the address blank to disable the local listener.
2. Save the options. This creates/enables a random local Home Assistant webhook endpoint, but **does not register it on the Tesseract device**.
3. Call `tesseract_vp.register_webhook` for the configured device. The service reads the current Cube URL list, adds only this integration's URL, preserves other destinations, and verifies the readback.
4. Call `tesseract_vp.test_webhook`. A successful test requires an actual receipt at Home Assistant, not merely an HTTP success response from the Cube.
5. To remove it, call `tesseract_vp.unregister_webhook`. This removes only this integration's URL and preserves other destinations.

The advertised Home Assistant address and port must be reachable from the Cube. If changing the address or port, unregister the old URL first. Disabling the listener retains the last URL so it can still be unregistered. If the network cannot route the Cube to Home Assistant, simply leave webhook support disabled; two-second polling remains fully supported.

## Available services

All services target a configured device using its Home Assistant `device_id`.

- `tesseract_vp.run_scene` — run a saved scene by name.
- `tesseract_vp.load_preset` — load a complete saved preset.
- `tesseract_vp.load_dtm_preset` — load DTM slot 1, 2, or 3.
- `tesseract_vp.set_profile` — assign or clear a preset for Game, HDMI, Film, Video, or SDR.
- `tesseract_vp.register_webhook`, `unregister_webhook`, and `test_webhook` — explicitly manage and verify the optional event webhook.

Scene definitions are edited in the Tesseract VP WebUI. The integration deliberately does not expose the whole-list scene editor because the API replaces the complete scene list in one write.

## Technical notes and limitations

- Tesseract VP serves plain HTTP on port 8090 by default and handles one request at a time; integration requests are serialized.
- The initial event snapshot does not replay retained historical events. Event gaps/cursor resets resynchronize from current state.
- Supplementary endpoint failures do not take event-backed playback entities offline; the last successful supplementary snapshot is retained.
- PJLink and EDID entities are read-only. The integration does not expose PJLink commands or EDID configuration.
- Physical masking motors remain the responsibility of a separate Home Assistant hardware integration. This integration exposes aspect/bar state and Tesseract's mixed-film shape controls/actions.
- CEC, IR, lens memory, calibration/LUT management, and HACS packaging are not part of the current implementation/release scope.
- Undocumented enum values such as `out_gamut` and `low_latency` are not exposed as guessed Select options.
- Device discovery/network scanning is not included; configure the host explicitly.

## Development workflow

Use `feature-validation` for development and validation. Treat GitHub as authoritative. Do not modify `main`, merge, tag, publish, create a release, or manually dispatch a release workflow without the user's explicit approval. Before the first release, the user will review the exact feature set to promote; the public-facing README and release instructions will then be finalized against that selected `main` baseline.
