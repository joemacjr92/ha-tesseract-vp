# Tesseract VP for Home Assistant

A native Home Assistant integration for monitoring and controlling a local **Tesseract VP** video processor.

The integration connects to the Tesseract VP HTTP API and exposes playback state, input/output signal information, tone-mapping telemetry, picture controls, saved profiles and scenes, synchronization diagnostics, and selected device controls as native Home Assistant entities and services.

> **Current release:** 0.1.3 (published prerelease for hardware validation).  
> The latest stable release remains 0.1.2. Version 0.1.3 is available as a GitHub prerelease while hardware validation is completed. The Home Assistant Marketplace catalog listing is pending review and approval. The integration exposes selected documented Tesseract VP API capabilities; it is not a replacement for the Tesseract VP interface or a complete mirror of every processor feature.

## Features

### Playback and signal monitoring

- Playback source, playing/paused/watching state, HDR format, output mode, aspect ratio, source resolution, and frame rate.
- Input and output signal details, including resolution, frame rate, codec/decoder information, HDR and color/gamut information, processing path, and HDMI output details where reported by the API.
- ALLM and tone-mapping active/held state.

### Tone-mapping monitoring and controls

- Tone-mapping peak and DTM scene/curve telemetry, including reported peak, highlight, target, and cluster metrics.
- DTM reason, scene-cut and detected-bar information, and black-floor telemetry.
- Numeric controls for SDR/HDR target nits, clip nits, punch, and lookahead.
- Picture-processing adjustments exposed as Home Assistant number entities.
- Three DTM preset recall buttons, using the names currently assigned to the saved slots when available.

### Picture, output, and source-profile controls

- Aspect-ratio override: Auto, 1.78, 1.85, 2.00, 2.20, 2.39, and 2.76.
- Aspect-shape actions: Follow, Lock, and Toggle Lock.
- Mixed-film handling and keep-preference selectors.
- Output HDR mode, output frame-rate behavior, and HDMI input range selectors.
- Assign saved presets to Game, HDMI, Film, Video, and SDR source profiles, or choose **No preset** to clear an assignment.

### Scenes, presets, navigation, and diagnostics

- Dynamically created buttons for saved Tesseract VP scenes. These buttons run existing scenes; they do not create or edit them.
- Services to run scenes and load complete presets or DTM-only presets.
- OSD toggle and directional/select/back navigation buttons.
- Synchronization picture-delay and audio-match-delay diagnostics.
- Device health, scene status, PJLink, and EDID diagnostic entities.

### HDMI input/video-layer control

The integration exposes an **Input HDMI Video Layer** switch that sends the documented HDMI video-layer on/off command.

This control is included, but its behavior as a way to launch or switch into HDMI In from an idle/home screen has not been reliably validated. Do not treat it as a general-purpose source selector. Its exact behavior depends on the Tesseract VP implementation and current device state.

## Requirements

- Home Assistant with support for custom integrations and config flows.
- A reachable Tesseract VP device on the local network.
- Tesseract VP's HTTP API enabled and accessible from Home Assistant.
- Network access from Home Assistant to the Tesseract VP API. The default API port is **8090**; change it in the integration setup if your device uses another port.

No additional Python packages are required at runtime. The integration uses Home Assistant's built-in HTTP client and APIs.

## Installation

### Home Assistant Marketplace (recommended)

Once the repository is accepted into the Marketplace catalog, install it directly from Home Assistant:

1. Open **Settings → Marketplace**.
2. Search for **Tesseract VP** and open its repository page.
3. Select **Install** and confirm the version in the dialog.
4. Follow the setup prompt. If it does not open automatically, go to **Settings → Devices & services → Add integration**, search for **Tesseract VP**, and enter the device IP address or hostname and API port (default **8090**).

The Marketplace is built into Home Assistant **2026.11 and newer**. The catalog listing is pending review and approval, so it will not appear in Marketplace search until accepted.

**Testing prerelease 0.1.3:** The current 0.1.3 release is a prerelease for hardware validation. The Marketplace offers stable releases by default. After installing the repository, enable its **Pre-release** setting on the Marketplace device page (**Settings → Devices & services → Marketplace**) to receive prerelease versions. The latest stable release is currently 0.1.2.

For Home Assistant **2026.10 and older**, use HACS to install the repository after it is accepted into the HACS default catalog. Enable the repository's prerelease option if you want to test version 0.1.3.

### Manual installation (fallback)

Use this method if the repository is not yet available in the Marketplace catalog, or if you prefer to manage the files yourself.

1. Download the repository ZIP from GitHub, or download the source for the release you want to install.
2. In the archive, locate the `custom_components/tesseract_vp` directory.
3. Copy the entire `tesseract_vp` directory into your Home Assistant configuration directory so the final path is:

   ```text
   <config>/custom_components/tesseract_vp/
   ```

4. Confirm that `manifest.json` is directly inside the `tesseract_vp` directory.
5. Restart Home Assistant.
6. In Home Assistant, go to **Settings → Devices & services → Add integration**.
7. Search for **Tesseract VP**, enter the device IP address or hostname, and confirm the API port (default **8090**).

The integration tests the connection and retrieves the device name during setup. After successful setup, its entities appear under the Tesseract VP device.

### Updating

Replace the existing `custom_components/tesseract_vp` directory with the version from the new release, then restart Home Assistant. Back up your Home Assistant configuration before updating custom integrations.

## Optional webhook setup

Webhook support is optional. The integration works without it and continues to use the Tesseract VP event API.

### Why enable it?

The integration polls the Tesseract VP event endpoint every **2 seconds**, whether or not a webhook is configured. A successfully delivered webhook provides an additional prompt-refresh trigger; it does not replace or slow event polling.

The webhook does **not** eliminate the other API refreshes used for signal details, status, HDMI information, and diagnostics. The webhook payload is treated as a notification; the integration refreshes authoritative state from the Tesseract VP API. If webhook delivery is unavailable, normal event polling continues independently.

### Configure the Home Assistant endpoint

1. Open the Tesseract VP integration's **Configure** options.
2. Enter the Home Assistant IPv4 address that the Tesseract VP device can reach.
3. Enter the Home Assistant HTTP port that accepts local connections (commonly **8123**).
4. Save the options.

The integration creates a local HTTP webhook endpoint using that address and port. Make sure the Tesseract VP device can reach Home Assistant at that address and that the relevant network/firewall rules allow the connection. If you later change or clear an existing webhook destination, the Cube must be reachable so the integration can verify and safely update its registered URL list; if it is offline, the options are not saved.

Use a reachable **local network address**. Do not expose this endpoint directly to the public internet.

### Register and test the webhook on Tesseract VP

Saving the Home Assistant options creates the endpoint in Home Assistant; it does not automatically add the URL to Tesseract VP.

1. Use the **Register webhook** Home Assistant service for the Tesseract VP device. The integration adds its URL while preserving other webhook destinations already configured on the device.
2. Use **Test webhook** to send a test and verify that Home Assistant actually receives it.
3. Check the integration logs if the test does not arrive.

Use **Unregister webhook** to remove only this integration's URL. Other webhook destinations are preserved. If the webhook is not configured, not reachable, or stops delivering events, normal event polling remains available.

## Home Assistant entities

Entity names are grouped by function. Exact entity IDs are generated by Home Assistant and may include the configured device name.

| Entity platform | What it provides |
|---|---|
| Sensors | Playback/source details, input/output signal information, tone-mapping telemetry, synchronization delays, scene status, PJLink status, and EDID status. |
| Binary sensors | Playing, paused, watching, ALLM, tone mapping active/held, and device health problem state. |
| Numbers | Target/clip/punch/lookahead settings and picture-processing adjustments. |
| Selects | Source-profile assignments, output HDR mode, output frame-rate behavior, HDMI range, aspect-ratio override, and mixed-film preferences. |
| Buttons | OSD/navigation actions, aspect-shape actions, three DTM preset recalls, and one run button for each saved scene. |
| Switch | HDMI input video-layer on/off command. |

Some entities are diagnostic or configuration entities in Home Assistant. They may appear under the device's diagnostic or configuration sections rather than the primary controls list.

## Services

The integration provides the following device-targeted services in the `tesseract_vp` domain:

| Service | Purpose |
|---|---|
| `run_scene` | Run a saved Tesseract VP scene by name. |
| `load_preset` | Load a complete saved preset by name. |
| `load_dtm_preset` | Load DTM preset slot 1, 2, or 3. |
| `set_profile` | Assign a saved preset to a source kind: `game`, `hdmi`, `film`, `video`, or `sdr`. Use an empty preset name to clear the assignment. |
| `register_webhook` | Add this integration's webhook URL to Tesseract VP, preserving other registered URLs. |
| `unregister_webhook` | Remove this integration's webhook URL without removing other destinations. |
| `test_webhook` | Ask Tesseract VP to send a test and verify receipt at Home Assistant. |

Each service requires the target Home Assistant `device_id`. The service fields and selectors are available in **Developer tools → Actions**.

## Troubleshooting

- **Cannot connect during setup:** Confirm the Tesseract VP IP/hostname, API port (default 8090), API availability, and network reachability from Home Assistant.
- **Entities are unavailable or stale:** Check Home Assistant logs and confirm that the device API is reachable. Entities backed by a supplementary API endpoint become unavailable after three consecutive failed reads of that endpoint and become available again after a successful read. Endpoint failures are tracked independently, so a failing diagnostic endpoint does not make event-backed playback entities unavailable.
- **Webhook test fails:** Confirm the configured Home Assistant IPv4 address and port are reachable from Tesseract VP, check firewall rules, and verify the URL is registered on the device. The integration can continue using event polling without a webhook.
- **A saved-scene button is missing:** Confirm that the scene is saved and visible to Tesseract VP's scenes API, then allow the integration to refresh its scene inventory.
- **A DTM recall button label is generic:** The slot may not have a saved name available from the API. The button still targets its corresponding slot.
- **HDMI switch does not launch HDMI In:** The switch controls the HDMI video layer; it is not validated as a universal source-launch or source-selection command.

For bugs, unexpected behavior, or feature requests, open an issue in the [GitHub repository](https://github.com/joemacjr92/ha-tesseract-vp/issues). Include the Home Assistant version, Tesseract VP version, relevant logs, and steps to reproduce. Remove credentials, tokens, and other sensitive information before sharing logs.

## Scope and limitations

This integration exposes selected Tesseract VP API functionality that is useful for Home Assistant monitoring and automation. It does not currently provide a complete interface for every Tesseract VP feature. In particular, it is not a calibration/LUT workflow, waveform or histogram viewer, or a replacement for the Tesseract VP configuration interface.

Controls write settings to the processor. Use care when automating picture-processing, output, profile, or HDMI settings, and verify the resulting behavior on your own system. Availability and behavior of API fields can depend on the Tesseract VP version and connected hardware.

## Credits

**Javs (@javbomb)** — Creator and developer of Tesseract VP. Thank you for developing the processor and making its capabilities accessible through a documented API.

Tesseract VP documentation: [https://javbomb.github.io/tesseract-vp/](https://javbomb.github.io/tesseract-vp/)

---

This is a community integration and is not an official Home Assistant or Tesseract VP project.
