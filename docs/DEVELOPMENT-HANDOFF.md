# Development Handoff — Tesseract VP Home Assistant Integration

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp  
**Handoff date:** 2027-01-02  
**Working branch:** feature-validation  
**Current feature branch head:** see the live `feature-validation` branch (release-preparation edits are in progress)  
**Latest pre-release-preparation code CI:** [Run #53260102852 — all four jobs passed](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53260102852)  
**Release baseline:** main at 2224aed24db89370a72c51821a4b36af263ad8e0 (v0.1.1)

## 1. Current state

The defensive-gate hardening audit is complete on `feature-validation`; release-preparation documentation and version metadata are now aligned for v0.1.2.

The last completed full validation workflows before the 0.1.2 release-preparation edits passed all four jobs:
- pytest
- Ruff
- Home Assistant Hassfest
- Integration JSON validation

A fresh validation run is queued/running for the release-preparation commits; verify its final conclusion before promotion.

The user has installed the feature-validation build and performed an initial device spot-check, reporting that behavior looks better. This is encouraging but is not a substitute for recording the targeted live checks below. Do not treat CI as proof of device behavior.

The branch comparison was checked against the remote:
- feature-validation was ahead of main at the start of release preparation; re-check the live comparison count before promotion.
- feature-validation is 0 commits behind main.
- Merge base is the current main head, 2224aed24db89370a72c51821a4b36af263ad8e0.
- No changes have been made to main.

## 2. Completed defensive-gate work

The detailed rationale and regression coverage are in [docs/defensive-gate-audit.md](defensive-gate-audit.md). Completed areas:

1. **Picture Delay lifecycle:** paired HDMI/status snapshots, periodic refresh, input-change refresh, webhook-triggered refresh, and unavailable/recovery behavior.
2. **Event handling:** malformed retained history no longer discards valid current state; unreliable batches and cursor gaps suppress partial dispatch and resynchronize safely.
3. **Webhook fallback:** fixed two-second event polling remains active; webhooks trigger prompt refresh but do not slow or replace polling. Registration/test/unregistration and preservation of unrelated URLs remain.
4. **Scene inventory:** malformed individual entries are skipped while valid names remain usable; malformed top-level inventory does not destructively reconcile.
5. **Setup validation:** name lookup is optional metadata with host-based fallback; valid state can initialize even when retained event history is unavailable/unreliable.
6. **Numeric controls:** validated API limits; reviewed all 18 picture-control ranges/transforms; tested endpoints and fractional round-trips; enforced native-step alignment; gated HDR target nits by output mode; protected selector/numeric parsing from oversized integer overflow.
7. **API response shape and selectors/sensors:** retained strict successful-object API responses; added per-field signal recovery and read-only diagnostics for unsupported selector values without offering unsupported write choices.

## 3. Latest numeric-control details

- Picture-control conversions remain Display = (API - Offset) * Scale and inverse API = Display / Scale + Offset.
- Negative-scale Highlights bounds are correctly ordered; no fallback/scale/offset defect was demonstrated.
- Home Assistant's number service checks min/max but does not enforce native-step alignment. The integration now explicitly rejects off-step picture-control writes before API calls.
- HDR target nits is active only for out_hdr modes 1 and 3; unavailable in modes 0 and 2 or unknown modes. The setter also blocks writes while inactive.
- The captured API reference reports target_nits_hdr default 0 with a minimum writable limit of 20. The meaning of zero is not documented; the integration does not allow a zero write.
- _numeric() now safely returns None for integers that cannot be converted to float. Regression coverage includes oversized positive and negative values.

## 4. Remaining before release

### A. Live-device validation

Run targeted checks on the actual Tesseract VP / Home Assistant installation:
- Picture Delay stable-playback refresh, input changes, transient failure and recovery.
- Event delivery/recovery and request load with continuous two-second event polling.
- Webhook register/test/unregister, prompt refresh, and fallback when webhooks are absent.
- Scene inventory refresh and reconciliation.
- Setup with optional name lookup failure and valid state plus unreliable history.
- Numeric ranges, transformed setting writes/readback, off-step rejection, and HDR target entity availability as output mode changes.
- Unknown selector values and signal-field recovery where a suitable device/API response is available.

Record actual device observations separately from CI results. If an unexpected behavior appears, isolate it as a new issue and do not broaden scope without approval.

### B. Documentation corrections

The current README needs release-preparation updates:
- The README release banner now identifies 0.1.2 as the next release, pending promotion and publication.
- The README webhook section has been corrected: `/api/events` polling remains fixed at two seconds, and webhooks are an additional prompt-refresh trigger.
- Recheck all feature, entity, service, setup, and troubleshooting descriptions against current code.
- Prepare release notes describing the hardening and functional changes without overstating live-device validation.

### C. Version, promotion, and packaging

- The feature-validation manifest is now 0.1.2; `main` remains at 0.1.1 until the promotion is approved and merged.
- The agreed target version is 0.1.2 (patch release), reflecting reliability, defensive validation, and recovery improvements without an intended breaking change.
- The feature-validation manifest and README release metadata have been updated for 0.1.2. Do not change `main` before approval.
- Review the release workflow .github/workflows/build-integration.yml: a published release triggers packaging; the workflow requires tag v<manifest version>, builds tesseract_vp-<version>.zip, verifies the package and checksum, and attaches ZIP plus SHA256 assets.
- Its manual-dispatch path is limited to legacy test refs. Do not manually dispatch it for release.
- Promotion to main, tag creation, and release publication each require explicit user approval. Verify the tag targets the approved main commit before publishing.

## 5. Working rules

- GitHub remote is authoritative; inspect actual remote code, branch heads, docs, and CI before making assumptions.
- Work only on feature-validation until the user explicitly approves promotion.
- main is release-ready and must not be modified during development.
- One issue at a time; investigate before editing and propose the smallest change first.
- Do not claim tests, CI, or live-device checks passed unless verified.
- CI validation and live-device validation are separate.
- No merges, PRs, tags, releases, or manual release workflow dispatches without explicit approval.
- Preserve existing fallbacks, conversions, steps, precision, and write behavior unless a concrete defect is demonstrated and approved.
- Keep changes narrowly scoped and update the audit/handoff docs as work progresses.

## 6. Suggested next-chat prompt

Continue the native Home Assistant Tesseract VP integration project with the goal of preparing the completed defensive-gate hardening work for a release.

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp

**Starting state to verify from GitHub:**
- Working branch: feature-validation.
- Last known feature branch head before this documentation update: a904810e776c5ca73390140fffd211e2a45cc16e.
- Last known full CI run: #53260102852, all four jobs passed.
- main remains at v0.1.1 / 2224aed24db89370a72c51821a4b36af263ad8e0.
- The defensive-gate audit and development handoff have just been updated on feature-validation. Fetch the live branch head and verify the documentation commits before proceeding.

**First objective: finish validation and prepare the release.**

1. Read docs/defensive-gate-audit.md and docs/DEVELOPMENT-HANDOFF.md from the current remote feature-validation branch. Inspect the current code, README, manifest, release workflow, tags, and releases; do not rely on this prompt if the remote has changed.
2. Confirm whether the user has performed any live-device validation since the handoff. If not, work through a concise, staged test plan for the actual Home Assistant / Tesseract VP installation. Prioritize Picture Delay, event polling/recovery, webhook behavior, setup recovery, scene inventory, numeric controls, and selector/signal recovery. Distinguish observed device results from CI results.
3. Update README and release-facing documentation to match actual behavior. In particular, the README currently describes the old adaptive 2-second-to-15-second event polling behavior; the implementation now polls /api/events every two seconds continuously and uses webhooks as an additional prompt-refresh trigger. Correct the release banner (latest published release is v0.1.1), and verify all feature, entity, service, installation, and troubleshooting descriptions against code.
4. Review the complete feature-validation delta (currently 64 commits ahead of main, zero behind) and recommend the next semantic version based on actual scope. Do not assume patch vs minor. Prepare release notes and verify the integration package workflow.
5. Keep all development changes on feature-validation. Run focused checks as appropriate and then the full validation workflow. Do not claim a check passed unless the actual GitHub run confirms it.
6. Present the exact promotion plan: review/PR to main, merge, manifest version alignment, tag creation on the approved main commit, GitHub release publication, and automatic ZIP plus SHA256 asset generation. Verify the release workflow's tag/version checks and ensure the tag points to the intended main commit.

**Branch and action rules:**
- GitHub remote is authoritative. Inspect remote files and branch heads before acting.
- main is release-ready and must remain untouched until the user explicitly approves promotion.
- Do not merge, open a PR, create or move tags, publish a release, or manually dispatch the release workflow without explicit user approval.
- The published-release event is the intended packaging trigger. The workflow's manual-dispatch path is restricted to legacy test refs; do not use it as a release shortcut.
- Work one issue at a time, explain proposed changes before implementation, and preserve existing fallback ranges, conversions, precision, steps, and write behavior unless a concrete defect is demonstrated and approved.
- CI validation and live-device validation are separate.

The user has agreed to target v0.1.2 and has installed/spot-checked the feature build. Continue final documentation/code review, verify CI on the final feature branch head, and prepare the promotion PR only after explicit approval. Do not merge, tag, or publish without explicit approval.


## 7. Follow-up release-readiness work — 2027-01-02

The additional feedback items have been addressed on `feature-validation`:

- **Webhook host changes:** the Cube receives a new URL only if the previously saved URL was actually present in its registered URL list. The resulting list is read back and verified. Regression coverage includes the previously unregistered URL case.
- **Offline webhook edits:** replacing or clearing an existing URL requires a reachable Cube. If the Cube cannot be queried, the options flow stays open with the translated `webhook_update_failed` explanation and does not save partial local options.
- **Translations:** both `strings.json` and `translations/en.json` now include the reconfigure step, successful reconfigure message, and webhook-update failure explanation.
- **Stale supplementary data:** endpoint failures are tracked independently for info, HDMI, status, match, DTM presets, saved presets, profiles, scenes, health, PJLink, and EDID. An entity becomes unavailable after three consecutive failed reads of its own endpoint and recovers after a successful read. Event-backed playback remains independent. Picture Delay remains a paired HDMI/status snapshot and is unavailable when either half fails.
- **Documentation:** README troubleshooting and optional-webhook guidance have been updated; release notes and this handoff now include the additional behavior.

### CI and Marketplace validation

- The validation workflow now includes the official HACS / Home Assistant Marketplace action with category `integration`, alongside pytest, Ruff, Hassfest, and JSON validation.
- Latest observed full run at the time of this handoff update: [run #491](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53303336571). Ruff and JSON validation passed; pytest, Hassfest, and HACS validation were still running. Re-check the final conclusion before promotion.
- HACS validation [run #488](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53303188371) completed with 4 of 10 checks failing:
  - GitHub repository description is missing.
  - GitHub repository topics are missing.
  - HACS cannot detect the MIT license on the default branch; the `LICENSE` file exists on `feature-validation`, but not yet on `main`.
  - No brand icon exists at `custom_components/tesseract_vp/brand/icon.png`, and the integration is not yet listed in the Home Assistant brands repository.
- HACS information, integration manifest, `hacs.json`, issues, and archived checks passed. The integration manifest emitted a non-fatal warning that categories are not defined.
- Before Marketplace catalog submission, set a repository description and relevant topics in GitHub repository settings, provide a brand icon (or add the integration to the Home Assistant brands repository), and ensure the MIT LICENSE is on the default branch after approved promotion. Do not suppress these HACS checks merely to obtain a green result.

### Remaining live-device and publication work

- Still required on the actual Cube: capture the request body from Tesseract VP's webhook test and verify receipt of the documented `rule`, `cube`, and `state` payload; confirm HDMI input/video-layer switching retains the expected state. CI does not establish either hardware behavior.
- Keep event polling at two seconds until live webhook delivery is proven.
- Keep Picture Delay publication during settling; AVR automation should wait for a stable value or `delay_state: held`.
- The Load Preset dropdown remains intentionally removed.
- Home Assistant 2026.11 and newer include the Marketplace in Home Assistant itself; the catalog still uses the `hacs/default` repository. A public catalog listing requires a separate submission PR to `hacs/default` after the repository checks and branding requirements are satisfied. A custom-repository install remains possible before catalog inclusion.
- No changes have been made to `main`. No PR, merge, tag, or release has been created.
