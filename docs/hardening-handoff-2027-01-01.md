# Tesseract VP Home Assistant Integration — Hardening Handoff

**Date:** 2027-01-01  
**Repository:** [joemacjr92/ha-tesseract-vp](https://github.com/joemacjr92/ha-tesseract-vp)  
**Working branch:** `feature-validation`  
**Release branch:** `main` (do not modify without explicit approval)

## Purpose

Continue the defensive-gate audit of the native Tesseract VP Home Assistant integration. The goal is to identify validation/fallback logic that is broader than the actual API contract requires, and that can reject usable state or reduce responsiveness. Do not weaken safety checks indiscriminately.

## Branch and workflow rules

- GitHub remote is authoritative. Fetch the current remote branch and inspect actual code before making assumptions.
- Work only on `feature-validation` unless explicitly authorized otherwise.
- `main` is release-ready and must remain untouched unless the user explicitly approves a promotion.
- Do not merge, tag, release, open a PR, or trigger a release action without explicit approval.
- Work one audit area at a time. Investigate first, explain the gate and its trade-off, propose the smallest change, then implement after approval.
- Add regression tests for behavior changes. Run focused tests and the full validation suite.
- Update `docs/defensive-gate-audit.md` as each area is investigated or completed.
- Avoid unrelated refactors and scope expansion.

## Completed hardening areas

### 1. Picture Delay refresh lifecycle

Implementation is in `custom_components/tesseract_vp/coordinator.py`; tests are in `tests/test_coordinator.py`.

- Refreshes `/api/hdmi` and `/api/status` as a paired snapshot on initial refresh, input-signature change, valid webhook notification, and periodic cadence.
- A webhook is a refresh trigger, not the source of measured `lag_us`.
- Publishes Picture Delay only from a successful paired read; if either read fails, the value becomes unavailable until recovery.
- Does not gate publication on controller state such as `held` or `settling`.
- Removes separate HDMI/status timers.
- Implementation commit recorded in the audit: `9156244535ddbec4b1395e9ad1560fab52a5453a`.

### 2. Event history recovery

Implementation is in `custom_components/tesseract_vp/events.py` and `coordinator.py`.

- Valid current-state snapshot is parsed independently from retained event history.
- Malformed records, invalid/missing IDs, duplicate/out-of-order IDs, or IDs beyond `last` make the history batch unreliable without discarding otherwise valid state.
- An unreliable batch dispatches no partial HA events; coordinator advances to the authoritative `last` cursor as a new baseline.
- Cursor gaps also suppress partial dispatch. A later valid contiguous batch resumes delivery.
- Valid unknown event types are accepted as generic events.
- Trade-off: events in an unreliable batch or retention gap are intentionally not replayed, but state remains usable and subsequent events recover.
- Latest recorded implementation commit: `783a113e2133cd9acb3c055e4863b3679e0720bb`.

### 3. Webhook fallback and event polling cadence

Implementation is in `custom_components/tesseract_vp/coordinator.py` and `services.py`; tests are in `tests/test_coordinator.py` and `tests/test_home_assistant.py`.

- Event polling remains fixed at `EVENT_POLL_INTERVAL = 2s`, regardless of webhook registration, test receipts, or playback notifications.
- Removed the adaptive 2s → 15s → 2s state machine, webhook/event-ID correlation, three-second mismatch grace, and 180-second URL-presence check that existed only to restore fast polling.
- Valid playback/picture-state webhooks still trigger a coalesced coordinator refresh after 200 ms and a paired Picture Delay refresh.
- `type="test"` webhook receipts still increment the receipt counter for the explicit test service but do not request a Picture Delay refresh.
- Registration, test, and unregistration services remain. URL-list readback and preservation of unrelated webhook URLs remain.
- Trade-off: one `/api/events` request every two seconds even when webhooks work. This bounds event-discovery latency independently of webhook delivery but increases API request frequency relative to the old 15-second mode.
- Implementation commits:
  - `ff9a4a55957f2a71c39a6130f8529b3c19283116` — fixed polling in coordinator.
  - `4e7c65b9db5bb383dba543321d8fad85e82b5956` — remove obsolete service reset.
  - `1cca38d9480b150e0dd08e01e85056b19be3aaf4` — coordinator tests.
  - `11a5c0c46b79543de8506d253e3982015b2c3157` — service tests.
  - `8c0e325801522870a8c69564da6727320e958378` — audit section.
  - `f7c89c4cf8ac244fbf5d8234e7abd118eb0955d0` — audit progress refresh.

## Latest validation status

GitHub Actions run [Validate #380](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53247268490):

- Ruff: passed.
- JSON validation: passed.
- Hassfest: passed.
- Pytest step: completed successfully. At last inspection, the job was still finishing post-job cleanup; verify the final run conclusion before reporting the whole workflow as passed.
- No live-device test has yet confirmed the Cube's load under continuous two-second `/api/events` polling. That remains an operational validation item.

## Next audit item: scene inventory validation

Start here. The audit currently describes a possible all-or-nothing scene inventory validation gate, but this has not yet been re-verified against the current remote implementation.

Before editing:

1. Fetch current `feature-validation` head and inspect the actual scene parsing, coordinator refresh, entity setup, service execution, and related tests.
2. Identify the exact validation gate and whether a single malformed scene entry rejects the entire inventory.
3. Inspect upstream Tesseract VP API documentation/code where available; do not assume an undocumented schema.
4. Explain what valid scene data might currently be rejected and what unsafe/ambiguous data the validation protects against.
5. Recommend the smallest safe policy. Prefer per-entry rejection if the top-level response and other entries remain trustworthy, but do not create runnable controls for entries that cannot be safely identified.
6. Propose tests before implementing.

Required test cases to consider:

- Mixed valid and invalid scene entries.
- Empty scene inventory.
- Missing, empty, or invalid scene names.
- Duplicate names and any ambiguity in service/entity targeting.
- Malformed top-level response.
- Existing valid scene execution remains unchanged.

After user approval, implement only the agreed change, run focused scene tests, then full CI, and update the audit.

## Remaining audit queue

After scene inventory, review these items individually:

1. **Setup validation** — `config_flow.py`, `api.py`, `events.py`. Determine whether `GET /api/name` is required capability validation or optional metadata, and whether setup should accept a valid state snapshot if retained history is malformed. Preserve a meaningful connectivity/capability check.
2. **Numeric controls** — `number.py`, `number_specs.py`. Compare fallback ranges, steps, scales, offsets, and API-reported limits with upstream documentation and observed device values. Check out-of-range values, malformed/reversed limits, zero/default semantics, fractional values, and step alignment. Keep finite/type/range checks on writes.
3. **API response shape** — `api.py`, `tests/test_api.py`. The shared request helper currently requires successful JSON responses to be dictionaries and handles `ok: false`. Verify endpoint-by-endpoint whether this is too strict; do not weaken the shared helper without evidence.
4. **Selectors and sensors / unknown values** — `select.py`, `sensor.py`, entity tests. Determine where unknown future values should remain visible without exposing unsupported write choices. Preserve distinction between unknown and known defaults.

## Prompt for the next chat

Use the prompt supplied alongside this document. The next chat should begin by checking the current remote branch and latest CI result, then investigate scene inventory validation only. Do not implement until the user approves the proposed change.
