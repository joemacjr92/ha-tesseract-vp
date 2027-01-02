# Defensive-Gate Audit

**Audited revision:** `main` at `2224aed24db89370a72c51821a4b36af263ad8e0` (v0.1.1)  
**Scope:** Runtime integration code under `custom_components/tesseract_vp/`. This is an investigation only; no runtime behavior is changed by this document.

## Executive summary

The code contains several layers of defensive gating. Some are necessary protocol validation or protection against stale/misleading data. Others are candidates for simplification because they suppress otherwise useful state, make an optional subsystem control core polling, or require more certainty than the feature needs.

The highest-priority area is **Picture Delay refresh** in `coordinator.py`. It is currently published only during a short retry window after an input signature change (or after certain read failures). After a successful paired read, that window is closed. The normal periodic HDMI and status refreshes then update their own cached values but do not rebuild the paired `picture_delay` object. This means the Picture Delay entity can stop tracking changes during otherwise stable playback. The previous `held`-state publication gate was removed in v0.1.1, but the surrounding refresh gates still deserve review.

Do not remove validation wholesale. The objective for cleanup should be: **accept valid device state and expose it promptly; isolate malformed optional data; avoid stale values; and keep safety checks only where the API contract or an actual destructive/action risk justifies them.**

## Findings and recommended review order

### 1. Picture Delay is gated by a 20-second transition/retry window

**File:** `custom_components/tesseract_vp/coordinator.py`  
**Relevant logic:** input signature (`source`, `fps`, `res`, `hdr`) changes set `_picture_delay_retry_until = now + 20s`; paired `/api/hdmi` + `/api/status` reads happen only while that window is active. A successful pair sets `_picture_delay_retry_until = None`. The ordinary HDMI refresh (15s) and status refresh (30s) later update `data["hdmi"]` / `data["status"]`, but do not refresh `data["picture_delay"]`.

**Impact:** Picture Delay may be accurate at the start of a source/format transition and then remain frozen for the rest of stable playback. A failed paired read also clears the published value, and retry scheduling is bounded rather than continuously attempting to recover.

**Assessment:** High-priority candidate for cleanup. The paired-read requirement may be justified if the two endpoints must represent a consistent snapshot, but tying all future measurement updates to a one-time transition window is not. Review whether the API provides a single authoritative lag value, whether paired reads can be done on a modest cadence, and what freshness/staleness policy is appropriate. Do not reintroduce a `held` gate: v0.1.1 correctly treats measured `lag_us` as independent of the controller's `held` state.

### 2. Optional webhook confirmation changes the core event polling rate

**File:** `coordinator.py`  
**Relevant logic:** any accepted webhook receipt marks webhook delivery confirmed and changes event polling from 2 seconds to 15 seconds. A later unannounced event can restore 2-second polling, but only when a new event is observed and more than 3 seconds have elapsed since the last webhook receipt. The configured webhook list is checked every 180 seconds; missing registration or a check failure also restores 2-second polling.

**Impact:** An optional optimization can reduce event freshness for every event-backed entity. The fallback is reactive and depends on detecting an unannounced event; it does not prove the endpoint is reliably delivering all future event types. A receipt with a string `type` is enough to mark the webhook confirmed (non-test events also need an integer ID).

**Assessment:** Review the trade-off rather than simply removing it. The 15-second cadence is a deliberate load optimization, but it is a broad reduction in responsiveness. Consider keeping the 2-second event poll as the authoritative baseline unless the webhook has a stronger health/sequence guarantee, or use a substantially shorter fallback cadence. Validate unknown event types and webhook test receipts separately. The webhook should never make core playback state less reliable than polling.

### 3. Scene inventory validation is all-or-nothing

**File:** `button.py` (`_saved_scene_names`, reconciliation callback)  
**Relevant logic:** requires a dict, an exact boolean `saved`, a list of scenes, and every scene item to be a dict with a non-empty string name. If any one item is malformed, the helper returns `None`; reconciliation then retains every existing scene button and makes no additions or removals.

**Impact:** One bad record can prevent otherwise valid new or deleted scenes from being reflected in Home Assistant. This is especially conservative for a dynamic inventory where each entry can be validated independently.

**Assessment:** Candidate for a more tolerant parser. Preserve the distinction between “inventory unavailable/not saved” and “inventory available with some malformed entries.” Skip/log individual invalid records while reconciling valid names, unless the API documentation says a partial list must never be trusted. Do not interpret a malformed whole response as an empty inventory and delete all buttons.

### 4. Event payload validation can reject an otherwise usable state snapshot

**File:** `events.py`  
**Relevant logic:** validates the whole event batch strictly: `last` must be a non-negative integer; `events` must be a list of ordered, non-negative integer IDs not exceeding `last`; `state` must be a dict; selected state fields must be scalar values. Boolean values are explicitly rejected for those state fields. A malformed retained event record rejects the entire batch, even if the current `state` snapshot is usable.

**Impact:** A malformed/extended event record can make the coordinator refresh fail and can prevent publication of the current playback snapshot. The bool exclusion may be unnecessarily strict if the API legitimately serializes state flags as JSON booleans.

**Assessment:** Review against actual Tesseract API behavior. Keep cursor and ID integrity checks where needed to avoid duplicate/out-of-order event firing. Consider separating validation of the current state snapshot from validation of historical event records, so one malformed event does not discard usable current state. Confirm whether boolean state values are part of the API contract before changing that check.

### 5. Initial setup requires both name lookup and a fully valid event response

**File:** `config_flow.py`  
**Relevant logic:** setup probes `/api/name` and `/api/events?since=0`; any API error or event parser `ValueError` becomes the generic `cannot_connect` setup error. The integration cannot be added if the name endpoint or event response is unavailable/malformed, even if other useful endpoints work.

**Impact:** A nonessential name lookup or a strict event-history validation failure can block initial configuration.

**Assessment:** Review whether `/api/name` can be optional (fall back to the host-based title) and whether the initial connection test can validate only the minimum required contract. Event state is core to this integration, so do not remove the event endpoint check without deciding how the integration behaves when it is unavailable.

### 6. Numeric controls mix device-reported bounds with hard-coded fallback limits

**Files:** `number.py`, `number_specs.py`  
**Relevant logic:** target-nits controls use device `status.limits` when recognized, otherwise fallback ranges (for example 20–10000 nits); writes must be inside those bounds and use whole-number increments. Picture adjustments use fixed UI ranges and steps, optionally transformed by API bounds. HDR target nits has a special diagnostic note that the device default may be zero even though the reported minimum is above zero; the code deliberately does not define zero semantics.

**Impact:** If the API accepts values outside the fallback/spec range, or a valid sentinel/default such as zero, Home Assistant may refuse to send them. A device-reported range in an unexpected shape silently falls back to the local range.

**Assessment:** Review against the authoritative API schema and observed `/api/status` values. Prefer device-reported limits where reliable; make fallback bounds clearly a UI safety net, not an assumed API restriction. Resolve HDR target zero semantics before changing the lower bound. Keep finite/type/range checks that prevent malformed writes.

### 7. API transport requires every response to be a JSON object

**File:** `api.py` (`_request`)  
**Relevant logic:** every endpoint response must decode as JSON and be a dict; `ok: false` is treated as an API failure. Non-object JSON, empty responses, and non-JSON success responses are rejected.

**Impact:** This is appropriate only if every endpoint in the supported Tesseract API contract guarantees a JSON object. If any successful action endpoint returns an empty body, scalar, or another documented shape, the generic transport layer rejects a valid success.

**Assessment:** Check actual endpoint contracts and responses. If response shapes differ, make the request helper support explicitly documented response types rather than weakening validation for all endpoints.

### 8. OSD toggle refuses to act when visibility is not exactly numeric 0 or 1

**File:** `button.py` (`TesseractNativeButton.async_press`)  
**Relevant logic:** reads `/api/status?lite=1`; rejects booleans and any `osd` value other than integer 0 or 1, then toggles based on that readback.

**Impact:** A string `"0"`/`"1"` or boolean representation that the API might legitimately return prevents the toggle. This is a strict guard around a state-dependent action.

**Assessment:** Confirm the documented `osd` type. If the API can return equivalent boolean/string forms, normalize them using a shared strict boolean parser. Retain refusal when visibility is genuinely unknown; guessing would risk toggling in the wrong direction.

### 9. Several read-only entities intentionally return unknown for unrecognized data

**Files:** `sensor.py`, `select.py`, `number.py`, `helpers.py`  
**Examples:** numeric readers reject booleans and non-numbers; boolean readers accept only a defined set of boolean-like values; select readback returns `None` when no known option matches; signal parser rejects non-scalar known fields and malformed section objects.

**Impact:** New API representations or newly added enum values may show as unknown rather than being surfaced. This is generally safer than silently coercing a value, but it can hide valid new device states.

**Assessment:** Mostly appropriate type/contract protection, not automatic cleanup targets. Improve forward compatibility by preserving raw/unknown values in diagnostic attributes where useful, and distinguish “unknown new value” from “missing/malformed data.” Do not convert arbitrary truthy values to true or malformed numeric values to zero.

### 10. Profile selectors and preset options are inventory/readback dependent

**File:** `select.py`  
**Relevant logic:** profile `current_option` is `None` until a profile mapping exists; preset options include only non-empty string names and omit the `No preset` sentinel; a currently mapped legacy name is appended even if absent from the saved-preset inventory. Other selectors return `None` if the current device value does not match one of the explicitly listed options.

**Impact:** Incomplete or newer API readback can leave controls blank/unknown, though mapped legacy preset names are deliberately retained.

**Assessment:** Review each selector against API documentation. Keep explicit write allowlists to prevent unsupported writes, but expose unknown current values diagnostically and avoid making an absent optional inventory disable unrelated controls.

## Defensive checks that appear justified and should not be removed casually

- `api.py`: HTTP errors, timeouts, invalid JSON, and explicit API `ok: false` responses must remain visible as failures.
- `events.py`: event IDs must be valid and ordered before firing events; cursor gaps/restarts need explicit handling.
- `services.py`: device targeting must resolve to a loaded config entry; service inputs should be validated; webhook register/unregister must preserve other webhook destinations and verify readback.
- `config_flow.py`: host/port validation, duplicate-entry prevention, and IPv4 validation for the configured local webhook host are intentional. The IPv4-only restriction is a product/configuration choice to revisit only if IPv6 webhook URLs are supported end-to-end.
- `button.py`: OSD toggle should not guess when current visibility is unknown.
- `number.py`: writes should reject malformed, non-finite, out-of-range, or invalid-step values once the correct API bounds are established.

## Suggested cleanup sequence

1. **Picture Delay lifecycle:** define the required freshness and consistency contract; add tests showing it updates throughout stable playback, not only for 20 seconds after a signature change. Preserve the v0.1.1 removal of the `held` publication gate.
2. **Event state resilience:** test malformed individual event records, boolean state flags, cursor gaps, restarts, and usable state snapshots. Separate current-state availability from event-history integrity where possible.
3. **Webhook fallback:** decide whether webhook confirmation is strong enough to slow the core event poll; test missed, delayed, duplicate, test, and unknown-type deliveries.
4. **Scene inventory tolerance:** reconcile valid scene names despite one malformed record, while ensuring a genuinely unavailable inventory never deletes existing entities.
5. **Write bounds and value normalization:** compare every exposed numeric/select control with the authoritative API documentation and live status payloads. Resolve the HDR target-nits zero/default case.
6. **Setup/API response assumptions:** verify all endpoint response shapes and decide which endpoints are truly mandatory at initial setup.
7. **Unknown-value visibility:** preserve unfamiliar values for diagnostics without sending undocumented values back to the device.

## Working rules for the cleanup

- Treat this document as an investigation checklist, not authorization to change every guard.
- For each candidate, inspect the relevant API documentation and current tests before proposing a change.
- Add a focused regression test before changing behavior.
- Change one logical area at a time and run the full validation suite.
- Do not change unrelated entity behavior, polling intervals, webhook behavior, or write ranges as collateral cleanup.
- Keep `main` release-ready; validate changes on a dedicated feature branch and do not tag or release without explicit approval.
