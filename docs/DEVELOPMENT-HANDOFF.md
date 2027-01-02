# Development Handoff — Tesseract VP Home Assistant Integration

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp  
**Handoff date:** 2027-01-02  
**Working branch:** feature-validation  
**Current feature branch head:** a904810e776c5ca73390140fffd211e2a45cc16e  
**Latest CI:** [Run #53260102852 — all four jobs passed](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53260102852)  
**Release baseline:** main at 2224aed24db89370a72c51821a4b36af263ad8e0 (v0.1.1)

## 1. Current state

The defensive-gate hardening audit is complete on feature-validation. The latest commit is a904810 (test: cover oversized numeric API values), following runtime commit 113a8e6 (fix: handle oversized numeric API values).

The latest full GitHub Actions workflow passed:
- pytest
- Ruff
- Home Assistant Hassfest
- Integration JSON validation

No live-device validation has been completed as part of this final CI run. Do not treat CI as proof of device behavior.

The branch comparison was checked against the remote:
- feature-validation is 64 commits ahead of main.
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
- Its release banner still says 0.1.0; latest published release and main manifest are 0.1.1.
- Its webhook section is stale: it describes adaptive 2-second to 15-second polling and a return-to-fast-polling mechanism. Current behavior is a fixed two-second /api/events poll, with webhooks as a low-latency refresh trigger.
- Recheck all feature, entity, service, setup, and troubleshooting descriptions against current code.
- Prepare release notes describing the hardening and functional changes without overstating live-device validation.

### C. Version, promotion, and packaging

- Current manifest version on main and feature-validation is 0.1.1.
- Review the full 64-commit delta and decide the next semantic version based on release scope; do not assume a patch/minor version without review.
- Update manifest.json and README release metadata on feature-validation only after the version is agreed.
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

Use the prompt below to continue with release preparation. Start with live-device validation planning and a fresh remote-state check; do not make release actions until explicitly approved.
