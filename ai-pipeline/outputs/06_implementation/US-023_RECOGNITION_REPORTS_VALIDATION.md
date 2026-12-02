# US-023 Report a Recognized Score Problem — Validation Report

| Field | Value |
|---|---|
| Validator | `P06_code_review.md` v2.0 (story-mode evidence review) |
| Date | 2026-12-01 |
| Overall result | `PASS_WITH_WARNINGS` |
| Execution status | `PARTIAL` |
| DoD status | `PENDING_REVIEW` (canonical scope reconciliation and deployment-storage checks remain open) |

The criteria below describe requester-clarified behavior; they are not canonical AC IDs.

## Acceptance criteria

| Criterion | Result | Evidence |
|---|---|---|
| Action is hidden for text/ABC-only entry and shown after image recognition on create and edit | PASS | Playwright create and edit tests; each starts with no report action and verifies visibility after mocked recognition. |
| Cancel stores nothing; explicit submission sends the report package | PASS | Playwright verifies cancel makes no report request, then checks the image, model JSON, ABC, and comment in the successful multipart request. Backend verifies written package contents. |
| Saved package has a versioned format and is not automatically training-eligible | PASS | Backend test checks the image, sanitized `model_output.json`, schema/version, corrected content, comment, `pending_manual_review`, and `training_eligible: false`; no web retrieval endpoint is added. |
| Report validation and access controls | PASS | 27 focused backend tests cover invalid/mismatched and oversized model output, oversized text, missing/invalid/oversized images, authentication, CSRF, and no package on invalid input. |
| Report submission does not call inference | PASS | `test_saves_opt_in_report_package_without_calling_model` asserts the inference client is not called. |
| Keyboard, accessible dialog, and requested viewport widths | PASS | Playwright uses the named dialog and label, exercises focus wrapping with Tab/Shift+Tab, and checks button bounds at 360, 768, and 1280 px. |

## Verification

- Full backend run: 201 tests, 2 skipped, no failures; Django system check clean. This completed before one final boundary-validation test was added.
- Focused backend run after that test: 27 tests passed.
- `pnpm run typecheck`: passed.
- `pnpm run build`: passed with a Vite large-chunk warning (1.08 MB minified chunk).
- Targeted Playwright run after the UI changes: 2 tests passed for create and edit flows.
- Pylance diagnostics: none in `recognition_reports.py` and `tests_image_recognition.py`.

The suite uses mocked model responses and temporary report directories. No live Roboflow call, production-volume persistence check, or deployment retention/access-control verification was performed.

## Findings

| ID | Severity | Finding | Required action |
|---|---|---|---|
| IMPL-VAL-023-01 | MEDIUM | The story is outside the current P02–P05 baseline: image recognition is excluded, and US-023 lacks canonical acceptance IDs and supporting flow/contracts. | Reconcile requirements, priority, UX, architecture, and release scope before claiming canonical acceptance. |
| IMPL-VAL-023-02 | MEDIUM | Local report storage is implemented, but deployment persistence, access control, and retention are not configured or verified. | Configure and verify private persistent storage and a retention policy before deployment. |
| IMPL-VAL-023-03 | LOW | Real Roboflow/model behavior was not exercised in this feature verification. | Run a separately authorized integration check if live-model acceptance is required; do not use user reports as labels without manual curation. |

## Decision

`PASS_WITH_WARNINGS` for the implemented requester-clarified behavior. Execution remains `PARTIAL` and DoD `PENDING_REVIEW` because the canonical planning artifacts and deployment-storage controls remain unresolved. This report does not certify live-model accuracy, training readiness, release approval, or production persistence.
