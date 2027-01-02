# Next chat: review release scope and prepare the 0.1.0 build

## User's immediate goal

The user is installing the latest `feature-validation` integration. The next development phase is to prepare a controlled initial build/release. The user wants to choose exactly what goes into `main`, then make the README public/user-facing, then build from the approved `main` baseline using a version tag and a manually triggered workflow.

This is a review and preparation task first. Do not promote or release automatically.

## Repository and hard guardrails

- Repository: `joemacjr92/ha-tesseract-vp`.
- Development branch: `feature-validation` ONLY until the user approves promotion.
- GitHub remote is authoritative. Fetch the latest remote state at the start.
- `main` must remain untouched until the user chooses the exact feature/commit scope and explicitly approves the promotion operation.
- Do not create a PR, merge, update `main`, tag, dispatch a workflow, publish an asset, create a GitHub Release, or otherwise release without explicit approval.
- HACS remains deferred.
- Do not change the separate Unfolded Circle integration.
- No live Tesseract device writes, webhook register/test/unregister, HDMI switching, PJLink commands, CEC operations, or calibration/LUT operations unless separately approved.

## Recorded state to verify, not assume

- Last recorded `feature-validation` code tip: `83a12fe0c77151ccda05d125ebefa9db89871710`.
- User-confirmed green CI: [Actions run #346](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53224335477).
- Manifest version: `0.1.0`.
- Scenes Status and dynamic saved-scene buttons are implemented.
- The user is currently installing/testing the branch; ask for their result only if it is needed to decide release readiness.
- HACS compliance is not part of this initial build unless the user changes scope.

## Start by inspecting the remote repository

1. Fetch current `feature-validation` and `main` branch heads.
2. Inspect latest Actions runs and job results for both relevant tips.
3. Read `docs/HANDOFF.md`, this file, README, manifest, all integration platform files, tests, and workflow YAML.
4. Compare `feature-validation` against `main` (commit list and changed files).
5. Verify actual feature status from code and tests; do not rely solely on this prompt or stale documentation.
6. Inspect the workflow triggers, permissions, tag filters, package steps, and artifact naming. Determine whether a manually dispatched workflow already exists and what a version tag does today.

## Phase 1 — user chooses what enters main

Prepare a concise, structured review for the user:
- Group changes by feature area (playback/telemetry, tone mapping and picture controls, profiles/output configuration, aspect/mixed-film/masking support, scenes, PJLink/EDID, webhook, migrations/cleanup, docs/tests/CI).
- For each feature, explain what it adds and any important dependencies.
- Distinguish production functionality from diagnostics, experimental/low-value features, development infrastructure, and docs.
- Identify any features that should not be released or that need further validation.
- Show the exact commits/files each selection depends on.
- Let the user decide what is included. Do not infer approval from a general statement like “looks good”; get explicit confirmation of the selected scope.

Do not change branches or files during the initial inventory unless the user separately asks for a specific change.

## Phase 2 — promotion plan

After the user selects features:
1. Build an explicit promotion manifest: selected commits/features, required dependent files, tests, translations, docs, and any excluded work.
2. Identify whether cherry-picking, a curated merge, or another safe approach best preserves dependencies and branch policy. Explain the plan before executing it.
3. Run validation on the exact candidate commit intended for `main`.
4. Ask for explicit approval to update `main`. No merge/promotion until approval.

## Phase 3 — public-facing README

Only after the release scope is selected, update README to describe the actual selected `main` baseline, not everything left on `feature-validation`.

The README should be written for Home Assistant users and cover:
- What the integration does and supported Tesseract VP connection requirements.
- Features and entities actually included in the release, grouped clearly.
- Available services and practical examples where useful.
- Optional webhook setup: what it improves, what remains fully functional without it, how to configure the HA IP/port, register/test/unregister, and network reachability requirements.
- Manual installation: exact folder/ZIP layout, copying `tesseract_vp` into `config/custom_components/`, restart, and adding the integration through Settings > Devices & services.
- Any limitations and safe-use notes.
- Avoid developer-only branch status, stale run numbers, internal process details, or features not included in the release.
- Keep detailed development/architecture history in `docs/HANDOFF.md`, not the user-facing README.

Webhook explanation must be precise: the default 2-second event polling works without it. After a confirmed webhook receipt, the integration refreshes promptly and reduces polling from 2 seconds to 15 seconds; event polling remains the source of truth and returns to 2 seconds if delivery appears incomplete. Do not claim webhooks are required or guarantee a particular latency.

## Phase 4 — tagged manual build

The user wants the build to be driven by a version tag and a manually triggered workflow. Inspect the existing workflows first; do not assume the trigger/package behavior.

Target package requirements:
- ZIP root contains exactly the integration folder `tesseract_vp/`.
- It contains only the files needed for the Home Assistant custom integration (including `manifest.json`, Python modules, translations/strings, and any required package resources).
- No repository root wrapper, tests, docs, CI files, caches, or unrelated files.
- Extracting the ZIP into `config/custom_components/` produces `config/custom_components/tesseract_vp/`.
- Validate ZIP listing, manifest version, tag/version consistency, and a clean install layout.

Propose a workflow with explicit `workflow_dispatch` and version-tag validation, but first check the current workflow and discuss whether the tag or manual dispatch supplies the version. Ensure the build runs from the approved `main` commit/tag, not `feature-validation`. A manual dispatch should not silently package an arbitrary branch or overwrite an existing release asset.

Before any irreversible/release action, obtain separate explicit approval:
- creating/pushing the version tag;
- manually dispatching the build;
- publishing/uploading the build artifact or GitHub Release.

## Current implementation facts to verify against code

Per configured device, recorded inventory is:
- 41 sensors, 7 binary sensors, 1 HDMI video-layer switch;
- 24 Number controls;
- 11 Select entities;
- 13 fixed buttons plus one button per saved scene.

Saved-scene buttons reconcile add/rename/delete from valid inventory snapshots. The read-only Scenes Status Diagnostic sensor reports Running/Idle and run metadata; `type: scene` events refresh it immediately, with the 60-second inventory refresh as fallback. Scene editing remains in Tesseract's WebUI.

Optional webhook support:
- options configure a local-only HA endpoint using the HA IPv4 address and port;
- setup does not write/register the URL on the Cube;
- register preserves other webhook destinations;
- test requires actual HA receipt;
- unregister removes only this integration's URL;
- confirmed webhook use changes event polling from 2 seconds to 15 seconds, with fallback to 2 seconds if delivery is incomplete.

The manifest currently reports `0.1.0`, but no tag/release should be assumed to exist.

## Expected outcome of this chat

First deliver a feature/commit inclusion review and ask the user to choose the release scope. Then, only as authorized, prepare the promotion, README, workflow, and ZIP build. Do not merge, tag, dispatch, publish, or release by assumption.
