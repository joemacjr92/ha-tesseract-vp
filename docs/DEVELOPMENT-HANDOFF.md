# Development Handoff — Tesseract VP Home Assistant Integration

**Repository:** https://github.com/joemacjr92/ha-tesseract-vp  
**Working branch:** `feature-validation`  
**Handoff date:** 2027-01-01  
**Code revision validated by CI:** `45c82f0b11e4f957487f16d2fb87a7391e3f5e69`  
**Current branch head (handoff documentation commit):** `f241b196132fc4940f6260237adc2c5e86224ea1`  
**Latest CI:** [Run 53248595578 — all jobs passed](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53248595578)

## 1. Current state

The defensive-gate hardening work is continuing on `feature-validation`. The latest setup-validation changes have passed the complete GitHub Actions validation workflow:

- pytest — passed
- Ruff — passed
- Home Assistant Hassfest — passed
- Integration JSON validation — passed

The latest commit is `45c82f0` (`Use host fallback for blank device names`), following `af690b2` (`Harden setup validation and tolerate unavailable event history`). No changes were made to `main`; no PR, merge, tag, or release was created.

## 2. Recently completed hardening

### Setup validation

The config flow no longer requires `GET /api/name`. That endpoint provides display metadata only. If it fails, returns no usable name, or returns a blank/whitespace-only name, the entry title falls back to `Tesseract VP (<host>)`. Unique identity remains based on host and port.

The initial `GET /api/events?since=0` remains required as the meaningful connectivity and initial-state capability check.

The event parser now tolerates a missing or non-list `events` history collection when the response still contains a valid non-negative `last` cursor and valid `state` object. It returns the state and cursor, suppresses the entire unreliable history batch, and sets `gap_detected=True`. The coordinator can establish a new cursor baseline; a subsequent valid contiguous batch resumes normal event dispatch.

The following remain strict:
- Event endpoint transport/API failure.
- Invalid/missing/negative/non-integer cursor.
- Missing or malformed state object.
- Invalid recognized state-field values.
- Existing event-record ordering and ID checks.

Regression coverage includes optional name lookup failure, missing/blank names, malformed/missing history collections, state preservation, suppression of unreliable events, recovery on a subsequent valid batch, invalid cursor rejection, and event-endpoint transport failure.

### Other completed defensive-gate areas

The audit document `docs/defensive-gate-audit.md` records the investigations and changes for:
- Picture Delay refresh lifecycle.
- Event handling and malformed individual history records.
- Webhook fallback and polling cadence.
- Saved scene inventory parsing.
- Setup validation.

For scene inventory specifically, malformed individual entries are skipped while valid entries remain usable; malformed top-level structure still preserves the existing inventory rather than destructively reconciling from invalid data. A valid empty inventory is still allowed to remove obsolete scene buttons.

See `docs/defensive-gate-audit.md` for implementation rationale and regression coverage.

## 3. Remaining audit work

Continue one item at a time. Recommended next item is **Numeric controls**.

1. **Numeric controls**
   - Review hard-coded fallback ranges, steps, and defaults.
   - Compare them with API-reported limits, upstream documentation/API definitions, and observed device values.
   - Identify where conservative fallback values could unnecessarily restrict legitimate controls.
   - Preserve validation that prevents unsafe or unsupported writes.
   - Propose the smallest change and tests before implementation.

2. **API response shape**
   - Review assumptions that endpoint responses must always be dictionaries/objects.
   - Distinguish endpoints where an object is essential from endpoints where partial/empty responses can safely be handled.
   - Keep endpoint-specific validation; do not globally weaken API response validation.

3. **Selectors and sensors**
   - Review handling of unknown, future, empty, and temporarily unavailable values.
   - Determine whether unknown values should remain visible as state, map to an explicit fallback, or affect availability.
   - Do not offer unsupported values as selectable write options.

4. **Live-device validation**
   - Validate the completed Picture Delay, event handling, webhook, scene inventory, and setup-validation behavior against supported Tesseract VP versions/hardware.
   - In particular, confirm setup and event recovery when retained history is absent or malformed, and confirm subsequent event delivery resumes correctly.

## 4. Working rules — must preserve

- Work only on `feature-validation`.
- `main` is release-ready and must remain untouched unless explicitly authorized.
- GitHub remote is authoritative; inspect the actual remote branch before making changes.
- Investigate one issue at a time.
- Explain what each defensive gate protects and what valid behavior it may reject.
- Before implementation, present the smallest proposed change and regression tests, then wait for explicit approval.
- Keep changes narrowly scoped; run focused tests and the full validation workflow.
- Update `docs/defensive-gate-audit.md` as each audit item is completed.
- No merge, PR, tag, release, or manual release action without explicit approval.

## 5. Suggested next action

Start with the **Numeric controls** section of `docs/defensive-gate-audit.md`. Inspect the current remote implementation, tests, API usage, and available upstream documentation. Produce an investigation-only report identifying each range/step/default gate, what it protects, what valid values it might reject, and the smallest safe proposal. Do not change code until approved.
