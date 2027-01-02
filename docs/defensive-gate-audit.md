# Defensive-Gate Audit — Tesseract VP Home Assistant Integration

**Working branch:** `feature-validation`  
**Baseline:** `main` at `2224aed24db89370a72c51821a4b36af263ad8e0` (v0.1.1)  
**Current working head:** `9156244535ddbec4b1395e9ad1560fab52a5453a`  
**Last updated:** 2027-01-01

## Purpose

Track validation and fallback logic that may be stricter than necessary and could reject valid Tesseract VP behavior or make the integration less responsive. The goal is not to remove defensive checks indiscriminately. Each item must be checked against the actual API contract, observed device behavior, and regression tests before changing code.

Preserve checks that protect against transport failures, invalid JSON, explicit API failures (`ok: false`), unsafe writes, invalid service targets, event cursor ordering, and destructive webhook-list replacement/readback unless investigation demonstrates a specific problem.

## Progress summary

| Area | Current status | Next step |
|---|---|---|
| Picture Delay refresh lifecycle | **Addressed on feature-validation** | Retain tests; verify behavior on a live device before considering promotion. |
| Event handling | Open — highest priority | Make malformed individual history records non-fatal when current state and cursor remain usable; define safe cursor/event dispatch behavior. |
| Webhook fallback | Open | Determine whether switching event polling from 2s to 15s after webhook confirmation creates noticeable latency or missed updates. |
| Scene inventory | Open | Inspect inventory parsing and entity/service behavior when one scene entry is malformed. |
| Setup validation | Open | Determine which checks are essential for identifying and operating a device; test partial API availability. |
| Numeric controls | Open | Compare hard-coded fallback ranges/steps and API-reported limits with upstream definitions and real device values. |
| API response shape | Open | Determine whether every endpoint really guarantees an object response; keep endpoint-specific validation where required. |
| Selectors and sensors | Open | Decide how unknown/future values should be represented without offering unsafe unsupported write options. |

## Completed: Picture Delay refresh lifecycle

**Implementation:** `custom_components/tesseract_vp/coordinator.py`  
**Regression coverage:** `tests/test_coordinator.py`  
**Original PR:** [#6 — Fix Picture Delay refresh lifecycle](https://github.com/joemacjr92/ha-tesseract-vp/pull/6)

The previous lifecycle used a short retry window after input-signature changes and separate HDMI/status refresh timers. Once the retry window expired, a stable input could stop receiving paired snapshots. It also coupled Picture Delay availability to unrelated refresh behavior.

The feature-validation implementation now:

- Refreshes `/api/hdmi` and `/api/status` together on initial refresh, input-signature change, valid webhook notification, and a 15-second periodic cadence.
- Treats a webhook as a prompt to fetch authoritative API data; it does not assume the webhook contains the measured `lag_us`.
- Keeps periodic refresh as a fallback if webhooks are missed.
- Publishes Picture Delay only from a successful paired read. If either read fails, Picture Delay becomes unavailable until a later successful pair.
- Does not gate publication on controller states such as `held` or `settling`.
- Removes the separate HDMI/status polling timers from the coordinator lifecycle.

Tests were added/updated for stable-playback refresh, immediate refresh on input changes, webhook-triggered refresh, pair failure/recovery, and publication independent of the delay-controller state.

The exact implementation commit is `9156244535ddbec4b1395e9ad1560fab52a5453a`. GitHub validation for this commit previously passed (pytest, Ruff, Hassfest, and JSON validation) in the PR workflow. Live-device validation is still distinct from CI validation.

## Open investigation items

### 1. Event handling — recovery implemented on feature-validation

**Relevant code:** `custom_components/tesseract_vp/events.py`, `custom_components/tesseract_vp/coordinator.py`.

The parser validates the response envelope and current-state snapshot independently from retained event history. A malformed record, invalid/missing ID, duplicate or out-of-order ID, or event ID beyond `last` marks the history batch unreliable rather than failing the coordinator update. The parser returns no events from an unreliable batch while preserving the valid state and authoritative `last` cursor.

The coordinator advances its cursor to that `last` value as a new baseline and suppresses all HA event dispatch for the unreliable batch. It also suppresses dispatch when a cursor gap is detected, rather than firing a partial retained sequence. A subsequent valid contiguous batch is dispatched normally. Valid unknown event types remain generic events and are not rejected solely because the integration does not recognize their type. Invalid envelope fields, invalid current-state values, and invalid prior cursors remain fatal.

**Regression coverage:** mixed malformed history with valid state; missing/invalid IDs; duplicate/out-of-order IDs; IDs beyond `last`; unknown event type; cursor-gap suppression; cursor resynchronization; subsequent exactly-once dispatch; existing reset behavior; invalid state remains fatal.

**Trade-off:** when history is unreliable or a retention gap occurs, events in that batch are intentionally not replayed. Current-state entities still update, and the next valid batch resumes event delivery from the new cursor baseline.

### 2. Webhook fallback and event polling cadence

**Relevant code:** `coordinator.py`, webhook setup/management code, webhook tests.

The coordinator starts at `EVENT_POLL_INTERVAL = 2s`. On a valid webhook receipt it marks webhook delivery confirmed and changes event polling to 15 seconds. It restores 2-second polling when an unannounced new event is observed after the grace period, when the configured webhook URL disappears during periodic verification, or when webhook verification fails.

Investigate whether this policy is worth the responsiveness trade-off. Confirm how webhook event IDs are correlated with polled history, whether confirmation is sufficiently strong, how the three-second mismatch grace behaves under normal timing, and whether the 180-second registration check leaves a meaningful failure window. Do not assume webhooks are reliable merely because one test notification arrived. Consider retaining 2-second polling while still using webhooks for immediate refresh if that is simpler and measurably safer.

### 3. Scene inventory validation

**Relevant code:** locate the scene inventory parser/entity setup and its tests before editing.

Prior audit identified all-or-nothing validation: one malformed scene entry may cause the complete inventory to be rejected. Verify the current implementation and upstream scene schema. Prefer per-entry validation if the surrounding response and valid entries remain usable. Preserve names exactly and avoid creating runnable controls for entries that cannot be safely identified.

**Required tests:** mixed valid/invalid entries; empty inventory; missing/invalid names; duplicate names; malformed top-level response; valid scene execution remains unchanged.

### 4. Setup validation

**Relevant code:** `custom_components/tesseract_vp/config_flow.py`, `api.py`, `events.py`.

Current setup requires both `GET /api/name` and a successfully parsed `GET /api/events?since=0`. The name endpoint is used for the entry title, with a host-based fallback already present if the returned name is empty. The event parser currently validates every retained event strictly.

Investigate whether `/api/name` is a necessary capability check or merely optional metadata, and whether strict history validation should block setup when a valid state snapshot is available. Keep a meaningful connectivity/capability check so setup does not create a permanently unusable entry. Test older/partial API versions and transient endpoint failures.

### 5. Numeric controls

**Relevant code:** `number.py`, `number_specs.py`, numeric-control tests.

The integration uses device-reported limits where available for some controls, but falls back to local min/max values when limits are missing or unrecognized. Picture adjustment controls also have fixed display ranges, steps, scale, and offset in `number_specs.py`. The target-nits controls require whole-number increments.

Compare every fallback and transform with the upstream API documentation and actual `/api/status` responses. Check edge cases such as a valid device value outside a fallback range, reversed or malformed device limits, zero/default semantics, fractional values, and step alignment. Do not remove finite/type/range checks or send unvalidated values to the device.

### 6. API response shape

**Relevant code:** `custom_components/tesseract_vp/api.py`, `tests/test_api.py`.

The shared `_request()` helper currently requires every successful JSON response to be a dictionary, then treats `ok: false` as an API error. This is simple and protects downstream code, but may be stricter than necessary if any documented endpoint legitimately returns a list, scalar, or empty response.

Audit each endpoint individually against the upstream implementation/documentation. If response shapes differ, use endpoint-specific parsing/validation rather than weakening the shared client indiscriminately. Continue rejecting invalid JSON, HTTP errors, and explicit API failures.

### 7. Selectors and sensors: unknown values

**Relevant code:** `select.py`, `sensor.py`, entity tests.

Several selectors map only known API values to a displayed option and return `None` for unknown values. This avoids falsely representing an unsupported setting, but may leave a valid future device value invisible or confusing. Sensors generally pass through event state values, while some diagnostic parsers intentionally return `None` for values they cannot interpret.

Investigate where preserving an unknown raw value is useful and safe. For selectors, Home Assistant requires the current option to be compatible with available options; do not expose an unknown value as a selectable write choice unless it is explicitly supported. Consider a read-only diagnostic attribute or an explicit `Unknown (raw value)` display strategy. Preserve the distinction between unknown state and a known default.

## Investigation workflow

For each item:

1. Start from the current `feature-validation` head and inspect the relevant implementation, tests, upstream docs, and upstream code where available.
2. State the exact gate, the valid behavior it may reject, and the failure mode the gate was originally protecting against.
3. Decide whether the gate is necessary, too broad, or simply needs better observability.
4. Propose the smallest change and regression tests before implementation.
5. Implement one item at a time; run focused tests and then the full project validation suite.
6. Report behavior changes and remaining risks. Do not merge, tag, release, or modify `main` without explicit approval.

## Branch safety and provenance

- `main` remains the release-ready baseline and is unchanged by this work.
- `feature-validation` is now based directly on `main` plus the Picture Delay fix.
- The former feature-validation tip was preserved at `backup/feature-validation-2027-01-01` (commit `4d86dce723c686321e47a148db6d72415213f3cb`).
- Do not restore the old branch history or merge it wholesale. Its only unique runtime-relevant test change was already superseded by the current Picture Delay behavior.
- Do not merge PR #6 or make any release action unless explicitly asked. The same fix is already present on `feature-validation` for continued investigation.
