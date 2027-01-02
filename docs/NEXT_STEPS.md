# Next chat: validate Home Assistant Device page organization

## Current goal

Improve the native Tesseract VP integration's entity organization on the Home Assistant **Device page**. The previous Keep/Disable inventory exercise is superseded. The user does not want a dashboard built or dashboard design advice; Tesseract VP already has its own WebUI.

## Repository and workflow

- Repository: joemacjr92/ha-tesseract-vp
- Work on feature-validation only. Fetch the latest remote branch before every new work session.
- Remote GitHub is authoritative.
- HACS remains deferred.
- Do not change main, create PRs, merge, tag, release, publish, or manually dispatch workflows without explicit approval.
- Do not perform live device writes, HDMI switching, PJLink commands, CEC scans/controls, webhook actions, calibration/LUT operations, or other device-state changes without explicit approval.

## Organization implemented in the current branch

Entity display names have functional prefixes across platforms:

- **Playback**: event-backed source, HDR format, output mode, aspect ratio, source resolution, frame rate, and playback binary sensors.
- **Input**: /api/info input signal sensors (resolution, frame rate, codec, decoder, FEL, processing, HDR, colour, gamut) and ALLM.
- **Output**: /api/info output signal sensors (HDMI mode, format, signal, colour, gamut, refresh, VIC, TMDS clock, trim, PQ sink, mapping) and EDID status.
- **Tone Mapping**: DTM state, DTM metrics/reason/held, scene cuts, detected bars, black-floor estimate, global target/clip/punch/lookahead controls, and DTM preset recall buttons.
- **Tone Mapping Adjustment**: all 18 picture-adjustment sliders, kept distinct from global tone-mapping controls.
- **Synchronization**: picture delay, audio-match delay, and HDMI lookahead.
- **Navigation**: OSD, Up, Down, Left, Right, Select, Back.
- **Profiles**, **Presets**, **Scenes**: related profile assignment, preset loading, and saved-scene actions.
- **Projector**: PJLink connection diagnostics.
- **Device Health**: health problem sensor.
- The HDMI input switch is named Input HDMI Video Layer and is an uncategorized operational control, distinct from read-only Input signal diagnostics.

Home Assistant still separates entities by platform and entity category. Prefixes make names consistent and sortable within the Device page; they do not create custom folders. Input/output signal sensors remain Diagnostic. Playback sensors and routine operational actions remain uncategorized. Persistent settings remain Configuration. No dashboard changes.

## Important compatibility behavior

- Preserve every entity's existing unique ID and API behavior.
- Renaming display names does not change the unique ID; an existing Home Assistant entity registry retains its current entity_id.
- A fresh HA installation may derive a different entity_id from a newly prefixed name. Tests should validate unique IDs and friendly names, and use the current expected generated IDs for new installs.
- Do not disable or remove entities.
- Do not change polling intervals, endpoint behavior, or device settings as part of this task.

## Next steps

1. Fetch the latest remote feature-validation branch and inspect the latest GitHub Actions run.
2. Review the naming changes in all platform files and translations. Look for inconsistent prefixes, duplicate friendly names, awkward labels, and names that are too long or unclear on the Device page.
3. Category refinement is complete: operational actions are uncategorized, persistent settings use Configuration, and technical telemetry uses Diagnostic. Preserve this semantic distinction when reviewing new entities.
4. Verify that entity unique IDs are unchanged and existing registry entries will retain their entity_id. Add regression tests for representative names and unique IDs across sensor, binary sensor, number, select, button, and switch platforms.
5. Update README, HANDOFF, NEXT_STEPS, tests, and any stale entity counts.
6. Run the full validation workflow and inspect failures/logs until it passes.
7. Report the exact naming/category changes and any Home Assistant Device-page limitations. Do not add dashboards or disable entities.

## Explicitly out of scope

- Building or modifying Lovelace dashboards.
- Asking the user to curate Keep/Disable choices.
- Removing entities or changing entity enablement defaults.
- Adding new API endpoints or entities.
- Any live Tesseract device-state changes.
- HACS packaging/release work.


## Category policy confirmed

- **Uncategorized:** primary playback/session entities and routine operational actions (OSD/navigation, DTM preset recall, scene execution, HDMI video-layer switch, service-only complete preset recall).
- **Configuration:** persistent device settings and configuration selectors (picture/tone-mapping numbers, source-profile assignments, output configuration, aspect-ratio override).
- **Diagnostic:** read-only signal, timing, processing, projector, EDID, and health telemetry.

Do not put an entity in Configuration merely because it can write to the device. Classify it by whether it changes a persistent setting or performs a routine operation.


## Aspect and screen-masking automation support implemented

The user has no physical masking hardware, but approved useful integration support for users who do. The first hardware-agnostic feature set is implemented on feature-validation; verify tests and CI before treating it as complete.

Potential scope to validate against the API and current coordinator:
- A compact Diagnostic aspect/masking status entity, if it adds information beyond the existing Playback Aspect Ratio and detected-bar sensors. Prefer attributes for retained shape/reason and bar measurements rather than many separate entities.
- Operational controls for mixed-film shape behavior (follow, lock, toggle) only where the API semantics and readback are confirmed.
- Keep physical motor commands out of this integration. HA automations should consume the aspect/bar state and operate the user's chosen masking integration/device.
- Prefer event-driven updates from `/api/events` plus existing status snapshots; do not introduce a new high-frequency poll.
- Test API parameter encoding, status readback, unsupported/missing values, and no-write setup behavior.
- Update README, HANDOFF, NEXT_STEPS, translations, and tests with any approved entities.


## Next review: Saved Scenes findings and decisions

The saved-scenes investigation is complete; no code or device changes were made.
Review Section 23 of `docs/HANDOFF.md` before proceeding.

Key findings:
- One uncategorized action button is created for each saved scene when the
  button platform is first set up. Built-in scenes (`saved: false`) are excluded.
- Scene inventory is polled every 60 seconds, but the button entity list is not
  dynamically reconciled. Reload the integration after scene edits.
- The existing `tesseract_vp.run_scene` service and per-scene buttons should
  remain the supported execution surfaces.
- `GET /api/scenes` also returns current-running and last-run information,
  which the integration does not currently expose.
- The API's scene editing endpoint replaces the entire scene list and should
  not be exposed casually in HA.

In the next chat:
1. Fetch latest remote `feature-validation`, inspect the latest GitHub Actions
   run, and read current source/docs before changing anything.
2. Present the Scene review choices from HANDOFF Section 23:
   - Keep the current reload-required scene-button behavior, or approve work
     to dynamically reconcile additions/renames/deletions.
   - Decide whether a compact read-only Scene Status diagnostic entity is
     worth adding, or whether the existing API status should remain unused.
   - Keep scene editing out of scope.
3. Do not implement until the user explicitly approves the selected changes.
4. After the Scenes decision, review Automation Rules as a separate API group.
   Inspect the exact `/api/rules` response, event behavior, and possible HA
   value. Keep rule editing/testing/pause operations out of scope unless
   explicitly approved.
5. If implementation is approved, work only on `feature-validation`, add
   tests, update README/HANDOFF/NEXT_STEPS, and verify GitHub Actions. Do not
   change `main`, create PRs, merge, tag, release, publish, or manually
   dispatch workflows without explicit approval.


## Complete-preset selector cleanup implemented

A config-entry migration now removes only the retired `select` entity with unique ID `<config_entry_id>_load_preset`. It does not remove or modify the five source-profile assignment selectors (Game, HDMI, Film, Video, SDR). The complete-preset `tesseract_vp.load_preset` service remains supported. Verify the migration tests and GitHub Actions before installing this branch.


## Scene synchronization implementation completed

Dynamic saved-scene button synchronization has been implemented on
`feature-validation`. Validate the latest GitHub Actions run before asking the
user to install it.

- New scenes are added automatically after the next coordinator scene refresh.
- Renamed scenes retire the old entity and add the new one.
- Deleted scenes are removed from HA and their registry entries are cleaned up.
- Malformed inventory snapshots do not trigger cleanup.
- Only scene buttons created/tracked by this platform are eligible for removal.
- The existing 60-second scene metadata refresh remains unchanged.
- Scene editing stays in Tesseract's WebUI; no scene-list write API was added.
- The optional Scene Status diagnostic entity is still a separate decision.
- After validating dynamic synchronization, ask whether to add the compact
  read-only Scene Status entity before moving on to the separate Rules API review.
- The user intends to prepare release 0.1.0 after the Scenes work. The release
  asset must be a ZIP containing only the `tesseract_vp/` integration folder
  and its files, suitable for extraction into
  `config/custom_components/`. Do not publish/tag/create the release until
  the user explicitly approves the release step.
