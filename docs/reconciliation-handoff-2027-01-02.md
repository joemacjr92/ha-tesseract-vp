# Reconciliation handoff: main v0.1.2 into feature-validation

**Repository:** `joemacjr92/ha-tesseract-vp`  
**Updated:** 2027-01-02  
**Working branch:** `feature-validation`  
**Release branch:** `main`  
**Historical reconciliation PR:** [#9 — Reconcile main v0.1.2 release into feature-validation](https://github.com/joemacjr92/ha-tesseract-vp/pull/9)

## Current status — reconciliation complete; promotion preparation remains

The file-by-file reconciliation of the main v0.1.2 changes into `feature-validation` is **complete**. All production-file and test-file decisions below are closed. No production or test-file replacements were made as part of the final reconciliation review.

The current task is no longer reconciliation. It is to verify the live GitHub comparison, update this handoff as necessary, establish promotion safety, and prepare a correctly directed pull request:

- **Promotion PR head:** `feature-validation`
- **Promotion PR base:** `main`

Do not merge, tag, release, publish, or dispatch release workflows without explicit user approval. Creating a promotion PR is not permission to merge it.

## Mandatory operating rules

- Remote GitHub is authoritative; inspect live remote state before decisions.
- Work on `feature-validation` for any required cleanup or documentation corrections.
- Treat `main` as the protected release branch; do not directly edit or push to it.
- Do not merge, promote, tag, release, publish, or dispatch release workflows without explicit approval.
- Do not cherry-pick or merge old commits merely to make branch histories look cleaner.
- Do not repeat completed reconciliation work or reopen closed decisions without new evidence.
- Inspect actual code, tests, workflows, and documentation before making claims.
- Distinguish completed work, recommendations, actions actually performed, and actions requiring approval.
- Keep changes narrow and reviewable; do not make broad process changes without discussion.

## Live GitHub state last verified on 2027-01-02

| Item | Verified value |
|---|---|
| `feature-validation` | `9b69b631b29bb621438ef355177ad7ca696c7488` |
| `main` | `0e1f69afcf251c36279c499ecc98431c643cb6ce` |
| Merge base | `2224aed24db89370a72c51821a4b36af263ad8e0` |
| Feature branch ahead | 126 commits |
| Feature branch behind | 1 commit |
| Default branch | `main` |
| PR #9 | Closed, not merged |
| Other open PRs | None found during this inspection |

These refs and comparison must be rechecked before promotion because remote state can change. The one-commit divergence is intentional at the history level after the manual reconciliation; do not resolve it by blindly cherry-picking main's v0.1.2 commit or reopening PR #9.

### PR #9 — resolved and superseded

[PR #9](https://github.com/joemacjr92/ha-tesseract-vp/pull/9) had the obsolete reverse direction: head `main`, base `feature-validation`. The reconciliation was completed manually while preserving the newer feature-branch implementations. The user explicitly approved closing PR #9. GitHub confirmed **closed** and **merged: false**. The closure explanation was posted.

Do not reopen or merge PR #9.

## Completed reconciliation decisions — closed

The direction of review was `main` → `feature-validation`. The decision was to preserve the newer feature-branch implementations wherever appropriate.

### Production files

| File | Final decision | Rationale |
|---|---|---|
| `coordinator.py` | Keep `feature-validation` | Preserve newer coordinator implementation and regression behavior. |
| `events.py` | Identical; no change | No reconciliation needed. |
| `button.py` | Keep `feature-validation` | Preserve endpoint-specific availability and action-state refresh behavior. |
| `number.py` | Keep `feature-validation` | Preserve `_availability_endpoints = ("status",)` for both `TesseractTargetNitsNumber` and `TesseractPictureNumber`. |
| `select.py` | Keep `feature-validation` | Preserve newer implementation. |
| `services.py` | Keep `feature-validation` | Preserve newer implementation. |
| `signal_parser.py` | Keep `feature-validation` | Preserve newer implementation. |
| `manifest.json` | Keep `feature-validation` | Preserve branch metadata/version. |
| `README.md` | Keep `feature-validation` | Preserve Marketplace-prepared README; do not replace with older main version. |
| `config_flow.py` | Keep `feature-validation` | Preserve reconfiguration, duplicate unique-ID protection, and safer webhook update/removal/verification. Main's optional name-endpoint fallback is already covered. |

### Test files

| File | Final decision | Rationale |
|---|---|---|
| `tests/test_home_assistant.py` | Keep `feature-validation` | Newer branch contains additional defensive, reconfiguration, and webhook regression coverage. |
| `tests/test_api.py` | Identical; no change | Review complete. |
| `tests/test_coordinator.py` | Keep `feature-validation` | Feature branch contains additional regression coverage. |
| `tests/test_events.py` | Identical; no change | Review complete. |
| `tests/test_signal_parser.py` | Identical; no change | Review complete. |
| `tests/test_number_limits.py` | Identical; no change | Independently fetched from both branches; both returned blob SHA `d681d098bfe79fce79fde11ccad90de69bb0cd2d`. It is already present and identical. |

**All production-file and test-file decisions are finished.** Do not add `tests/test_number_limits.py`; do not repeat the individual file reviews absent new evidence.

### Additional preserved implementation details

For `config_flow.py`, feature-validation includes:
- Reconfiguration of host/port without replacing the config entry.
- Duplicate unique-ID checking.
- Preservation of the Home Assistant webhook destination while changing the Cube address.
- Safe webhook registration replacement/removal.
- Verification of the Cube's resulting webhook URL list and clear failure reporting.
- Optional device-name handling: setup can continue when `get_name()` fails if `get_events(0)` succeeds and parses.

For `tests/test_home_assistant.py`, feature-validation's webhook-disable test verifies removal of the old Cube registration while retaining other registered URLs. Feature-only tests cover reconfiguration, avoiding registration of a saved URL not registered on the Cube, Cube unavailability during webhook changes, and safe replacement of an existing registration. Defensive coverage identified during the original PR review is already present on feature-validation.

The earlier review also compared the main-only number-limit test coverage (bounds validation, target-nits limits, picture-number conversion, round trips, precision, native steps, and non-finite values). The final live comparison established that this file is already identical on both branches; no action is outstanding.

## Validation status last verified

Latest inspected workflow run:

[Run 53318516464](https://github.com/joemacjr92/ha-tesseract-vp/actions/runs/53318516464)  
Branch: `feature-validation`  
SHA: `9b69b631b29bb621438ef355177ad7ca696c7488`

Overall workflow conclusion: **failure**, caused by repository-level HACS metadata validation, not code checks.

| Check | Result |
|---|---|
| Hassfest | Passed |
| Ruff | Passed |
| JSON validation | Passed |
| Pytest | Passed |
| HACS validation | Failed on repository metadata |

The HACS job log identified:
1. License not recognized on the default branch.
2. Repository description missing.
3. Valid repository topics missing.

Do not describe pytest, lint, Hassfest, or JSON validation as failing. Do not weaken tests or alter working production code to address repository metadata findings. Recheck latest workflow runs and PR-specific checks before promotion; this recorded run is a historical snapshot, not a claim that it is still the latest run.

## HACS / Marketplace preparation

Completed:
- User approved MIT licensing; `LICENSE` is present on `feature-validation`.
- User rejected the Java logo.
- A generic black-and-white icon was selected; the brand icon check passed.
- README and Marketplace validation work was completed for the intended v0.1.3 submission.
- Integration-level HACS checks passed.

Last inspected repository metadata:
- Repository description: empty.
- Repository topics: empty.
- GitHub license detection on default branch `main`: null.
- MIT `LICENSE` exists on `feature-validation`, not on `main`.

Suggested repository description (not yet applied):
`Home Assistant integration for monitoring and controlling Tesseract VP video processors.`

Suggested topics (not yet applied):
- `home-assistant`
- `home-assistant-integration`
- `tesseract-vp`
- `video-processor`

Do not change repository metadata or `main` without discussing the implications and obtaining the user's approval. Promotion may make the MIT license visible on the default branch, but verify the resulting GitHub metadata rather than assuming.

## Release and workflow policy

Last inspected release/tag state:
- Published release: `v0.1.2`.
- Existing tags: `v0.1.0`, `v0.1.1`, `v0.1.2`.
- No `v0.1.3` tag.
- Both branches' manifest version was `0.1.2` at the time inspected.
- The feature README describes v0.1.3 as the intended Marketplace submission target, still in development.

The intended next Marketplace submission is v0.1.3, but promotion to `main` does not mean v0.1.3 is ready to release.

The inspected `.github/workflows/build-integration.yml` packaging workflow triggers on published GitHub releases and manual workflow dispatch; a promotion PR itself does not trigger a release. The manual build path has branch restrictions. Reinspect workflow files before promotion in case they have changed.

Keep these activities separate:
1. Code promotion to `main`.
2. Release/tag creation.
3. HACS Marketplace submission.

Do not tag, publish, or dispatch release workflows without explicit approval.

## Remaining work — promotion preparation only

1. Recheck live remote refs, compare result, merge base, PR #9, open PRs, latest workflow runs, repository metadata, and releases/tags.
2. Correctly assess the `feature-validation` → `main` GitHub compare result. Review the actual changed-file list and patches for unexpected deletions, reversions, accidental documentation regressions, and the treatment of the main-only v0.1.2 commit. Distinguish historical ancestry differences from unresolved content differences; do not assume matching current file contents imply matching PR diffs.
3. Confirm that the approved MIT license and Marketplace-prepared assets/docs are included in the proposed promotion.
4. Inspect current workflow configuration and determine whether the proposed merge strategy can trigger any unwanted release or publish action.
5. Re-run or inspect validation on the final feature branch and establish the exact checks expected on the promotion PR.
6. Only when the diff is understood and promotion is genuinely ready, prepare a PR with **head `feature-validation` and base `main`**. Its description should summarize the promotion, validation, Marketplace preparation, and note that reverse-direction PR #9 was closed as superseded.
7. Present the PR diff, mergeability, CI results, and any metadata implications for user review. Creating the PR is not permission to merge.
8. Wait for explicit user approval before merging. Do not merge automatically.

If comparison reveals a real problem, explain the concrete evidence and propose the smallest safe correction on `feature-validation`. Do not reopen completed file decisions merely because files appear in a historical comparison.

## Working style for the next session

Continue from this document and the live remote repository. The reconciliation is complete; focus on promotion preparation. Do not ask the user to repeat decisions recorded here. Be concise, evidence-led, and incremental. State what was checked, what is recommended, what was actually changed, and what still requires approval. Keep `main` untouched until explicit promotion approval.
