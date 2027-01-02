# Defensive-Gate Audit — Tesseract VP Home Assistant Integration

**Working branch:** `feature-validation`  
**Baseline:** `main` at `2224aed24db89370a72c51821a4b36af263ad8e0` (v0.1.1)  
**Current working head:** see the live `feature-validation` branch; this document avoids pinning a moving commit.  
**Last updated:** 2027-01-02 — defensive-gate audit complete; initial user device spot-check completed; preparing v0.1.2 promotion

## Purpose

Track validation and fallback logic that may be stricter than necessary and could reject valid Tesseract VP behavior or make the integration less responsive. The goal is not to remove defensive checks indiscriminately. Each item must be checked against the actual API contract, observed device behavior, and regression tests before changing code.

Preserve checks that protect against transport failures, invalid JSON, explicit API failures (`ok: false`), unsafe writes, invalid service targets, event cursor ordering, and destructive webhook-list replacement/readback unless investigation demonstrates a specific problem.

## Progress summary

| Area | Current status | Next step |
|---|---|---|
| Picture Delay refresh lifecycle | **Addressed on feature-validation** | Retain tests; verify behavior on a live device before considering promotion. |
| Event handling | **Addressed on feature-validation** | Retain recovery and dispatch-suppression tests; validate on a live device. |
| Webhook fallback | **Addressed on feature-validation** | Retain fixed-cadence and webhook-refresh tests; validate delivery and request load on a live device. |
| Scene inventory | **Addressed on feature-validation** | Retain mixed-inventory and reconciliation tests; validate against a live device. |
| Setup validation | **Addressed on feature-validation** | Retain fallback and malformed-history tests; validate against supported device/API versions. |
| Numeric controls | **Broader audit complete; CI-verified** | Retain range/transform, round-trip, step, HDR output-mode, and malformed-number regression coverage; complete live-device validation before promotion. |
| API response shape | **Shared object-response gate retained; CI passed** | Retain regression coverage; no runtime change indicated by the documented endpoint contracts. |
| Selectors and sensors | **Signal-field recovery and selector unknown-value diagnostics implemented; CI passed** | Retain regression coverage; no further broad selector review planned unless a concrete unknown-state issue appears. |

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

The implementation originated in commit `9156244535ddbec4b1395e9ad1560fab52a5453a`. The latest CI run for the subsequent webhook hardening is tracked separately below. Live-device validation is still distinct from CI validation.

## Open investigation items

### 1. Event handling — recovery implemented on feature-validation

**Relevant code:** `custom_components/tesseract_vp/events.py`, `custom_components/tesseract_vp/coordinator.py`.

The parser validates the response envelope and current-state snapshot independently from retained event history. A malformed record, invalid/missing ID, duplicate or out-of-order ID, or event ID beyond `last` marks the history batch unreliable rather than failing the coordinator update. The parser returns no events from an unreliable batch while preserving the valid state and authoritative `last` cursor.

The coordinator advances its cursor to that `last` value as a new baseline and suppresses all HA event dispatch for the unreliable batch. It also suppresses dispatch when a cursor gap is detected, rather than firing a partial retained sequence. A subsequent valid contiguous batch is dispatched normally. Valid unknown event types remain generic events and are not rejected solely because the integration does not recognize their type. Invalid envelope fields, invalid current-state values, and invalid prior cursors remain fatal.

**Regression coverage:** mixed malformed history with valid state; missing/invalid IDs; duplicate/out-of-order IDs; IDs beyond `last`; unknown event type; cursor-gap suppression; cursor resynchronization; subsequent exactly-once dispatch; existing reset behavior; invalid state remains fatal.

**Trade-off:** when history is unreliable or a retention gap occurs, events in that batch are intentionally not replayed. Current-state entities still update, and the next valid batch resumes event delivery from the new cursor baseline.

### 2. Webhook fallback and event polling cadence — fixed on feature-validation

**Relevant code:** `custom_components/tesseract_vp/coordinator.py`, `services.py`, `webhooks.py`; tests in `tests/test_coordinator.py` and `tests/test_home_assistant.py`.

Event polling now remains at `EVENT_POLL_INTERVAL = 2s` for the lifetime of the coordinator. A valid webhook receipt never changes that interval. The adaptive 2s → 15s → 2s state machine has been removed, including webhook/event-ID correlation, the three-second mismatch grace, and the 180-second registration-presence check that existed solely to restore fast polling.

Webhooks remain useful as a low-latency trigger:

- A valid playback/picture-state notification increments the receipt counter, requests a paired `/api/hdmi` + `/api/status` refresh, and schedules a coalesced coordinator refresh after 200 ms.
- A `type="test"` notification is accepted as a test receipt and increments the counter, but does not request a Picture Delay refresh.
- The explicit test service still waits for an actual local endpoint receipt. Registration and unregistration services still verify the Cube's URL list and preserve unrelated webhook destinations.
- The normal two-second `/api/events` poll remains active as an independent fallback even when webhook delivery is working.

**Why the previous gate was too broad:** one successful webhook (including a test-only notification) was treated as sufficient evidence to reduce polling to 15 seconds. A webhook could then stop arriving while the integration continued to wait up to 15 seconds for the next event poll. The registration check only verified that the URL remained listed on the Cube; it did not prove that event notifications were still being delivered. Correlating polled event IDs with webhook IDs also added state and timing edge cases without improving the reliable polling path.

**Trade-off:** the integration makes one `/api/events` request every two seconds even when webhooks are healthy. This increases request frequency compared with the former 15-second mode, but bounds event-discovery latency independently of webhook reliability. Webhooks still provide the faster refresh path; polling is not disabled or slowed.

**Regression coverage:** normal and test webhook receipts leave the interval at two seconds; webhook receipts continue to trigger coalesced refreshes; webhook-triggered Picture Delay refresh remains intact; malformed history and cursor gaps retain the two-second interval; registration/test/unregistration services retain their receipt and URL-management behavior.

**Remaining validation:** CI can verify the scheduling policy and mocked service behavior, but only live-device testing can establish actual webhook delivery behavior and whether a two-second event request cadence is a reasonable load for the Cube/API.

### 3. Scene inventory validation — per-entry tolerance implemented on feature-validation

**Relevant code:** `custom_components/tesseract_vp/button.py` (`_saved_scene_names`, initial entity creation, and reconciliation); `coordinator.py`; `api.py`; `services.py`; `sensor.py`.

The previous parser treated the scene list as all-or-nothing. A single non-dictionary entry or entry with a missing, non-string, empty, or whitespace-only name returned `None`, rejecting every otherwise usable saved scene in that response.

The parser now validates the top-level inventory envelope strictly but skips malformed individual entries:

- The payload must still be a dictionary.
- `saved` must still be an actual boolean.
- `scenes` must still be a list.
- `saved: false` still means there are no saved-scene buttons.
- A malformed top-level envelope still returns `None`; reconciliation retains existing buttons rather than interpreting an uncertain response as deletion.
- Within a valid list, non-dictionary entries and entries without a usable nonblank string name are skipped. Valid siblings remain available.
- Valid names are still stripped and deduplicated by exact normalized string, preserving the first occurrence. Case remains significant.

A valid empty list (including a list containing only malformed entries) is a valid inventory snapshot and removes obsolete scene buttons. This is intentionally distinct from an invalid top-level response. On initial setup, an inventory containing no usable entries creates no scene buttons; a later valid coordinator snapshot can create them through normal reconciliation.

No changes were made to scene execution or service behavior. Scene buttons still call `api.run_scene(name)`; the `run_scene` service still accepts a device ID and name and calls the same API method. Neither execution path is restricted to the currently discovered inventory. The coordinator continues to retain its previous scene snapshot when the API request itself fails. The scene status sensor's separate diagnostic count already ignores malformed entries.

**Why this is safe:** the inventory is used to discover names for entities, not to identify scenes by a structured ID. Entries without a valid name cannot safely become runnable controls, but they do not make valid sibling names unsafe. Keeping top-level validation preserves the protection against treating a malformed response as an authoritative empty inventory and deleting entities.

**Upstream contract limitation:** the public Tesseract VP documentation confirms one-tap scenes and points to `API.md` in the release ZIP for API details, but the publicly inspectable material does not establish a formal per-entry schema or duplicate-name guarantees. The implementation therefore retains its existing minimal name requirements and deduplication behavior rather than inventing additional schema constraints.

**Regression coverage:** mixed valid and malformed entries; missing, non-string, empty, and whitespace-only names; non-dictionary entries; duplicate normalized names; valid empty inventory removing buttons; malformed top-level inventory preserving existing buttons; recovery from an initially unusable list when a later valid snapshot arrives; existing saved/unsaved behavior; scene-button execution and explicit `run_scene` service execution remain covered.

**Trade-off:** malformed individual entries are now silently ignored rather than causing all scene buttons to be withheld. The integration may not expose a scene whose name is malformed, but it continues exposing all valid named scenes in the same response.

### 4. Setup validation — hardened on feature-validation

**Relevant code:** `custom_components/tesseract_vp/config_flow.py`, `events.py`, `coordinator.py`.  
**Regression coverage:** `tests/test_home_assistant.py`, `tests/test_events.py`.

Setup no longer requires `GET /api/name`. The endpoint supplies only a display name; it does not establish device identity or a capability needed by the integration. If the request raises a `TesseractVPError`, or the response has no usable name, the config flow uses the existing `Tesseract VP (<host>)` title fallback. Device uniqueness remains based on host and port.

The initial `GET /api/events?since=0` remains the meaningful connectivity and capability check. Its envelope must still be a JSON object, `last` must be a non-negative integer, and `state` must be an object whose recognized fields have valid scalar values. Invalid cursor/state data and transport/API failures still block setup.

The retained `events` collection is now treated as optional history rather than a prerequisite for a valid current-state snapshot. If it is missing or is not a list, the parser returns the valid `last` and `state`, an empty event tuple, and `gap_detected=True`. No partial history is dispatched. The coordinator advances its cursor to the returned `last` value as a new baseline; a later valid contiguous batch resumes normal event dispatch. Existing per-record validation remains strict: one malformed record suppresses the entire history batch while preserving valid state.

**Why this is safe:** the state snapshot drives the integration's current-state entities, while retained event history is needed only for replaying notifications. An unreliable history window must not make otherwise valid state unavailable. Keeping cursor/state validation and the events endpoint itself as required checks prevents setup from accepting an unusable or unidentifiable device.

**Trade-off:** events that occurred before the new cursor baseline may be skipped when the history collection is unavailable. This is deliberate; replaying an incomplete or malformed sequence could emit incorrect HA events. Current-state entities still initialize, and subsequent valid contiguous history is delivered normally.

**Regression coverage:** failed name lookup still permits setup with a host-based title; missing/blank name uses the fallback; missing or non-list event history preserves state and suppresses dispatch; the next valid contiguous batch resumes dispatch; invalid `last` and invalid state remain fatal. The event endpoint transport/API failure remains fatal because it is the required source of the current-state snapshot.

### 5. Numeric controls

**Relevant code:** `custom_components/tesseract_vp/number.py`, `number_specs.py`; regression coverage in `tests/test_number_limits.py` and `tests/test_home_assistant.py`.

#### API-reported limit validation — addressed on feature-validation

The target-nits and picture-adjustment entities now share `_validated_limits()` rather than parsing device limits independently.

- Accepts a `{ "min": ..., "max": ... }` mapping or an exact two-item list/tuple.
- Each missing, boolean, nonnumeric, non-finite, or overflowing bound falls back independently to its corresponding existing fallback.
- If the response has an unsupported shape, both fallback bounds are used.
- If the resulting minimum exceeds the maximum, both fallback bounds are used. This avoids publishing an inverted or internally inconsistent entity range.
- Picture-control bounds are validated in API space before applying the existing scale/offset conversion. The displayed minimum and maximum are then ordered, including for negative-scale controls such as Highlights.
- Existing fallback ranges, steps, precision, write validation, and zero/default semantics are unchanged.

The API reference documents `GET /api/status` as the source of `params`, `limits`, and `defaults`, and `POST /api/params` as the settings write endpoint. The captured API discovery records device limits including target nits (20–10000), clip nits (0–10000), punch (0–10), film/HDMI lookahead (0–2), and the picture-control parameter ranges. The captured values agree with the integration's existing fallback ranges for the six target-nits/tone-mapping controls reviewed. The device's `defaults` map is separate from both current `params` and writable `limits`; in particular, the captured `target_nits_hdr` default is 0 while its reported minimum is 20. No change was made to that behavior.

**Why this gate is necessary:** Home Assistant entity ranges must remain finite and ordered. Publishing NaN/infinity, accepting booleans as numbers, or exposing a reversed range can create invalid entity metadata or inconsistent write validation. Falling back per bound preserves usable device-provided information when only one bound is malformed.

**Trade-off:** a malformed bound is not surfaced as an entity error; the corresponding known fallback is used. When both bounds conflict, the full fallback pair is used rather than attempting to guess which device bound is wrong. The raw `device_limits` attribute remains available on target-nits entities for diagnosis.

**Regression coverage:** mapping/list/tuple formats; independently missing/invalid bounds; boolean, nonnumeric, NaN, positive/negative infinity and overflowing values; unsupported sequence shape; reversed ranges; target-nits entity behavior; dictionary-form picture limits; non-finite picture limits; and negative-scale display conversion.

**Automated validation result (2027-01-02):** The complete GitHub Actions workflow passed on `feature-validation` at commit `25ef0db6dc044c50ec3e7b3d926de6b13d1f02ca` (workflow run [#53250840152](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53250840152)). All four jobs passed: pytest, Ruff, Hassfest, and Integration JSON validation. This confirms the automated validation for the implementation and regression tests; it does not replace testing against a live Tesseract VP device.

**Current validation stage:** Ready for live-device testing on `feature-validation`. Check entity creation and reported ranges against `/api/status`, malformed/missing-limit fallback behavior where practical, reversible setting writes and device readback, and transformed controls (especially Highlights and scale/offset controls). Do not promote or release until device testing and the remaining review are complete.

#### Broader numeric-control audit — complete on feature-validation

The broader audit is complete. No unsupported changes were made to the existing fallback ranges, steps, precision, or scale/offset definitions.

**Fallback ranges and transforms**
- Reviewed all 18 picture controls in number_specs.py against the captured API limits and the integration's conversion logic.
- Confirmed the conversion pair remains Display = (API - Offset) * Scale and API = Display / Scale + Offset.
- Confirmed negative-scale handling orders the resulting display bounds correctly; Highlights does not have a demonstrated range-direction defect.
- Confirmed Mid-tone Scaling and percentage controls retain their intended scale/offset mappings.
- Existing display precision is intentional. For example, an API fractional value rounded to integer display precision is expected to write back at that advertised precision; no defect was demonstrated.

**Endpoint and fractional round-trips**
- Added parameterized endpoint round-trip coverage for all 18 picture controls.
- Added fractional-value round-trip cases for representative scale/offset controls, including Shadow Depth, Scene Brightness, Shadow Detail, Deep Lift, Black Floor Limit, and Black Floor Speed.
- Added representative display-precision assertions.
- Tests are in tests/test_number_limits.py; commit [9ca540c](https://github.com/joemacjr92/ha-tesseract-vp/commit/9ca540ca66a7984b6e7657a2aa6548dbd6fca438).

**Home Assistant step enforcement**
- Inspected Home Assistant's number service/entity implementation. The standard number service validates range but does not enforce alignment to native_step.
- Added explicit native-step validation in TesseractPictureNumber.async_set_native_value(), anchored to the effective native minimum. Non-finite, out-of-range, and off-step values are rejected before any API write or refresh; valid writes retain the existing conversion and refresh path.
- Added tests across all 18 picture controls for off-step rejection and first-step acceptance, plus NaN and infinity rejection.
- Runtime commit [210f214](https://github.com/joemacjr92/ha-tesseract-vp/commit/210f214966a8191caffdba3a9a9cfd6b206d1be8); final lint correction [97b04e8](https://github.com/joemacjr92/ha-tesseract-vp/commit/97b04e8e8f66f4c19dcbcefdd84e06980541a550). CI workflow [#53258254291](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53258254291) passed all four jobs.

**HDR target nits**
- The captured API contract distinguishes current params, writable limits, and defaults. It reports target_nits_hdr defaulting to 0 while its minimum writable value is 20; the documentation does not establish that zero is writable.
- Kept zero outside the writable range. The HDR target number entity is now available only when out_hdr is 1 (HDR10) or 3 (SDR-gamma picture flagged as HDR10); it is unavailable for modes 0 (SDR), 2 (HDR passthrough), and unknown/invalid modes. The setter independently guards inactive modes.
- This avoids exposing an inactive control while preserving the documented HDR target use cases. Zero's deeper API meaning remains undocumented; the integration does not attempt to write zero.
- Runtime commit [e3b6c0f](https://github.com/joemacjr92/ha-tesseract-vp/commit/e3b6c0fb8c40b51bc44daa561cbd2f5375940d55); regression coverage [e447506](https://github.com/joemacjr92/ha-tesseract-vp/commit/e4475060604b5aba239d70f522ef5375c68d32b7).

**Malformed numeric API values**
- Selector diagnostics exposed a remaining overflow path: an extremely large integer could raise OverflowError while converting an API scalar to float, or while determining whether the HDR target's output mode was active.
- Hardened selector comparisons and the shared _numeric() conversion so unrepresentably large integers return an invalid/unknown result rather than crashing entity updates.
- Added regression coverage for oversized positive and negative integers.
- Selector comparison commits: [c300024](https://github.com/joemacjr92/ha-tesseract-vp/commit/c300024bcd4dea749e31928ca710dbda5611d6f0) and [06be31b](https://github.com/joemacjr92/ha-tesseract-vp/commit/06be31b4e27871ff881f0f46b37cfba908673acc). Final numeric parser/test commits: [113a8e6](https://github.com/joemacjr92/ha-tesseract-vp/commit/113a8e62a1013d545e7fa24db0943c95908b4362) and [a904810](https://github.com/joemacjr92/ha-tesseract-vp/commit/a904810e776c5ca73390140fffd211e2a45cc16e).

**Validation result:** GitHub Actions workflow [#53260102852](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53260102852) passed on feature-validation at commit a904810e776c5ca73390140fffd211e2a45cc16e. Pytest, Ruff, Hassfest, and Integration JSON validation all passed. This is CI validation only; it does not establish live-device behavior.

**Remaining numeric work:** live-device confirmation only. Check actual entity ranges, transformed values, accepted/rejected step values, HDR target availability as out_hdr changes, and device readback for representative writes. Do not reinterpret target_nits_hdr: 0 without new authoritative evidence.

### 6. API response shape — investigation complete; shared gate retained

**Relevant code:** `custom_components/tesseract_vp/api.py`, `tests/test_api.py`.  
**API reference reviewed:** `docs/API-nightly-20261229.md` from the preserved `backup/feature-validation-2027-01-01` branch. The upstream server implementation is not publicly inspectable, so the published API reference is the available contract source.

The shared `_request()` helper requires every successful JSON response to be a dictionary, then treats `ok: false` as an API error. The documented response examples and endpoint descriptions for the endpoints used by this integration are object-shaped. No documented integration endpoint was identified as returning a top-level list, scalar, or empty response. Several write endpoints do not fully specify every success-response field, but the reference does not provide evidence for relaxing the shared shape requirement.

**Decision:** retain the shared dictionary requirement and explicit `ok: false` handling. Do not change `api.py`. If future endpoint evidence establishes a legitimate non-object response, introduce endpoint-specific parsing/validation rather than weakening the shared helper for every caller.

**Regression coverage added to `tests/test_api.py`:**
- Reject top-level list, string, number, and null JSON values.
- Raise `TesseractVPError` for `ok: false`, using the documented `error` field or `msg` fallback, and a generic fallback when neither is present.
- Convert malformed JSON (`ValueError`) into `TesseractVPConnectionError`.
- Return a successful object response unchanged.

**Trade-off:** valid downstream API objects remain protected from unexpected top-level shapes. The gate could reject a future undocumented endpoint response shape, but there is no current contract evidence that this happens. This is a deliberate conservative choice; no runtime behavior changed.

**Automated validation result (2027-01-02):** GitHub Actions workflow [#53253524155](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53253524155) passed on `feature-validation` at commit `e530e49b8ed229851dcd2014507c6a180e0f29d1`. The shared response-shape gate and regression coverage are CI-verified; no runtime behavior changed.

### 7. Selectors and sensors — signal-field recovery and selector diagnostics implemented

**Relevant code:** `custom_components/tesseract_vp/signal_parser.py`, `signal_state.py`, `sensor.py`; tests in `tests/test_signal_parser.py` and `tests/test_home_assistant.py`.

The previous `/api/info` parser rejected the entire signal snapshot when any one known scalar field contained a non-scalar value. The coordinator then retained the previous complete signal snapshot. A single malformed field could therefore leave otherwise valid input and output sensors stale.

The parser now isolates malformed values per field:

- Known fields containing strings, integers, floats, booleans, or `None` retain their values. Unknown/future scalar strings and numbers are preserved rather than mapped to defaults.
- A known field containing a list, object, or other non-scalar value becomes `None`; valid sibling fields in both sections continue to update.
- A malformed `output.hdcp` value becomes `None` without discarding the rest of the signal snapshot.
- The original payload remains available in `raw_info`, including malformed values, for diagnosis.
- The top-level payload must still be an object, and both `input` and `output` sections must still be objects. Those structural failures continue to reject the snapshot, allowing the coordinator to retain its last known-good data.

A malformed field is not permanently marked invalid. Each successful poll is parsed independently, so a later valid value automatically replaces the sensor's `unknown` state.

**Why this is safe:** the signal sensors are read-only diagnostics. Invalid individual values cannot cause a setting write, and clearing only the affected field avoids presenting stale data as current while preserving usable sibling data. Strict envelope and section checks continue to protect against structurally unusable responses.

**Regression coverage added:**
- Preserve unfamiliar scalar values.
- Isolate malformed input and output scalar fields while retaining valid siblings.
- Isolate malformed `hdcp` data.
- Retain strict rejection of invalid top-level and section shapes.
- Home Assistant-level recovery sequence: valid decoder value → malformed decoder becomes `unknown` while resolution and output signal still update → next valid decoder value is published.

**Trade-off:** a malformed individual field is now represented as unknown rather than rejecting the entire signal snapshot. The malformed raw value remains in `raw_info`; it is not exposed as a sensor state.

**Selector unknown-value diagnostics:** output configuration, aspect-ratio, and mixed-film selectors continue to expose only documented write options. When a selector receives an unsupported scalar value, its state remains unknown and the raw scalar is exposed through the read-only `unsupported_value` attribute. Missing values, booleans, non-finite numbers, and compound malformed values are not copied into that attribute. Source-profile selectors retain their existing mapped-legacy-name behavior; they are not changed by this diagnostic improvement.

**Regression coverage added:** supported values have no diagnostic attribute; unsupported integer, string, and numeric aspect values remain unknown and expose their raw scalar; list payloads and missing parameters remain unknown without copying malformed data; documented options remain unchanged.

**Trade-off:** this improves diagnosis without implying that an unknown value is supported or allowing it to be written back. A future device/API value still requires explicit documentation and a deliberate supported-option update.

**Validation status:** signal-field recovery implementation and HA recovery test passed CI run [#402](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53255065203). Selector diagnostic implementation and regression coverage are on `feature-validation` (runtime commits [c7afe34](https://github.com/joemacjr92/ha-tesseract-vp/commit/c7afe34aa9ec7f67241fd97a6e7db06b059bf905) and [c33e0d5](https://github.com/joemacjr92/ha-tesseract-vp/commit/c33e0d520fe5dea17030a7dda0c9a77a61d0909f); test commits [ba56091](https://github.com/joemacjr92/ha-tesseract-vp/commit/ba56091e1c0c87730a1fcd24cbd65c1451f9f211) and [e45ce10](https://github.com/joemacjr92/ha-tesseract-vp/commit/e45ce10e379759ed950013500cdc323075074951)). CI run [#408](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53256011980) passed all four jobs: tests, lint, Hassfest, and JSON validation.

## Audit completion and release readiness

All seven defensive-gate areas in this document have been investigated and implemented or deliberately retained on feature-validation:

1. Picture Delay refresh lifecycle.
2. Event handling and unreliable-history recovery.
3. Webhook fallback and fixed two-second event polling.
4. Scene inventory validation and per-entry tolerance.
5. Setup validation and host-based name fallback.
6. Numeric controls, including API limits, transformations, round-trips, native-step enforcement, HDR target output-mode availability, and oversized numeric values.
7. API response-shape validation and signal/selector unknown-value handling.

At the start of release preparation, `feature-validation` was 67 commits ahead of `main` and zero behind. Release-preparation commits have since been added; re-check the live comparison before promotion. The latest full code-validation workflow [#53260102852](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53260102852) and subsequent documentation validation [#53260808387](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53260808387) passed all four jobs: pytest, Ruff, Hassfest, and Integration JSON validation. These runs predate the current 0.1.2 documentation/version commits, so run CI again on the final head.

### Remaining before release

**Live-device validation**
- The user has installed and spot-checked the feature-validation build and reports that behavior looks better. This is an initial positive spot-check, not a recorded pass of every targeted scenario.
- Confirm Picture Delay refresh and recovery during stable playback, input changes, and transient API failures.
- Confirm event delivery/recovery and the operational impact of the fixed two-second /api/events polling cadence.
- Confirm webhook registration, test receipt, prompt refresh, and polling fallback.
- Confirm saved-scene inventory reconciliation with valid, empty, and (if safely reproducible) mixed/malformed inventory data.
- Confirm setup when name metadata is missing/unavailable and recovery from unreliable event history.
- Confirm numeric entity ranges, transformed writes/readback, native-step rejection, and HDR target entity availability for output modes 0/1/2/3.
- Confirm selector unknown-value behavior and signal-field recovery if a suitable device/API response can be observed.

**Release documentation and packaging**
- The README and feature-validation manifest have been updated for the agreed target release v0.1.2. The README now describes fixed two-second `/api/events` polling and webhooks as an additional prompt-refresh trigger. `main` and the latest published release remain v0.1.1 until promotion and publication.
- Review the README, installation/update instructions, entity/service descriptions, and the new `docs/RELEASE-NOTES-0.1.2.md` against current code.
- Validate the release ZIP and SHA256 asset workflow before publishing.

**Promotion/release workflow**
- main is currently 2224aed24db89370a72c51821a4b36af263ad8e0 (v0.1.1).
- feature-validation is a direct descendant of main (67 commits ahead at the start of release preparation; 74 commits ahead after the release-preparation updates, zero behind at the latest comparison). No changes have been made to main.
- The release workflow .github/workflows/build-integration.yml runs on a published GitHub release, checks that the tag is v<manifest version>, packages custom_components/tesseract_vp, verifies package structure/checksum, and uploads the ZIP and SHA256 file to that release.
- The workflow's manual-dispatch path is restricted to legacy test refs; do not use it as a release shortcut. A real published release event is the intended asset-publication path.
- Before release, promote the reviewed feature branch to main through the agreed GitHub process, ensure the version in manifest.json matches the intended release tag, and verify that the release tag points to the intended main commit.
- Do not merge, tag, publish a release, or manually dispatch a release workflow without the user's explicit approval.

## Branch safety and provenance

- main remains the release-ready baseline and has not been modified by the hardening work.
- feature-validation contains the hardening delta directly on top of main; the branch remains a direct descendant of main; re-check the live comparison count immediately before promotion.
- The former feature-validation tip was preserved at backup/feature-validation-2027-01-01 (commit 4d86dce723c686321e47a148db6d72415213f3cb).
- Do not restore the old branch history or merge it wholesale. Its prior changes were superseded by the current branch structure.
- GitHub remote is authoritative. Inspect the current remote branch and workflow results before each promotion step.
- No merges, tags, releases, or manual release workflow dispatches without explicit user approval.


## Follow-up feedback — 2027-01-02

The additional release-readiness review identified three webhook/configuration items and one stale-data behavior. These changes are implemented on `feature-validation`:

1. **Webhook host replacement:** only register the new Home Assistant URL when the previous URL is actually present in the Cube's webhook list. A saved HA URL that was never registered on the Cube no longer causes an unrequested registration. The flow verifies the resulting list after a write.
2. **Offline Cube behavior:** when an existing webhook destination must be replaced or cleared, the Cube must be reachable so the integration can inspect and verify its remote list. If it is offline, the options flow remains open and displays a translated `webhook_update_failed` explanation; no local options are saved.
3. **Missing config-flow translations:** added the reconfigure step, successful reconfigure message, and webhook-update failure explanation to both `strings.json` and `translations/en.json`.
4. **Supplementary endpoint staleness:** independently count consecutive failures for info, HDMI, status, match, DTM presets, saved presets, profiles, scenes, health, PJLink, and EDID. Entities depending on an endpoint become unavailable after three consecutive failed reads and recover after a successful read. A failure on one supplementary endpoint does not make event-backed playback entities unavailable. Picture Delay remains a paired HDMI/status snapshot and is invalidated if either half fails.

Regression tests cover the previously unregistered webhook case, offline webhook update explanation, independent endpoint failure counters, recovery after a successful read, and entity availability tied to the signal-info endpoint.

**CI status at the time of this update:** the focused endpoint availability tests and webhook regression tests are included in the current full suite. Check the latest `feature-validation` Actions run before treating the branch as validated. Hassfest, JSON validation, and Ruff have passed on the newest code commits observed so far; the latest pytest job was still running.

**Live Cube checks remain outstanding:** capture the actual request body from Tesseract VP's webhook test and confirm the handler receives the documented `rule`, `cube`, and `state` shape; confirm the HDMI video-layer switch holds the expected state. Neither behavior is claimed as hardware-verified by CI.

**Intentionally unchanged:** two-second event polling remains in place until webhook delivery is proven live. Picture Delay continues publishing while the controller is settling; AVR automations should wait for a stable value or `delay_state: held`. The Load Preset dropdown remains intentionally absent.
