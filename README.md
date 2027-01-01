# Tesseract VP for Home Assistant

A native Home Assistant integration for Tesseract VP.

## Project status

Early development. The initial implementation is being developed on the
`feature-validation` branch. The `main` branch is reserved for
release-ready code.

## Goals

- Configure one or more Tesseract VP devices through the Home Assistant UI.
- Consume the Tesseract event API for responsive state updates.
- Expose playback and signal information as Home Assistant entities.
- Provide carefully scoped controls and services for theater automations.
- Recover cleanly from connection loss, restarts, and event-history gaps.
- Avoid modifying Tesseract's existing webhook, rules, profiles, scenes, or
  settings during normal integration setup.

## Initial scope

The first milestone focuses on connection/configuration, event-driven playback
state, useful signal entities, diagnostics, and HDMI input control.

Calibration workflows, LUT management, waveform/histogram views, and broad
picture-processing controls are intentionally out of scope for the initial
integration.

## Development

See the project documentation and tests as they are added on
`feature-validation`.
