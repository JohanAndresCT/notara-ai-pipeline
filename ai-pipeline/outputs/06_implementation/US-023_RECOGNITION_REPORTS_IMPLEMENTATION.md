# P06.23 US-023 — Report a Recognized Score Problem

| Field | Value |
|---|---|
| Story | US-023 (requester-described; not yet reconciled into the canonical backlog) |
| Status | `IMPLEMENTED_WITH_GAPS` |
| Date | 2026-12-01 |
| Scope authority | Requester clarified the initial story into a report flow; formal P02–P05 reconciliation remains pending |
| Prompt | `ai-pipeline/prompts/06_implementation/P06.23_US-023_review_and_correct_recognized_score.md` |

## Delivered

- Added the orange **Reportar un problema** action to score create and edit forms. It is unavailable for ordinary text/ABC entry and appears only after successful image recognition.
- Added an accessible dialog with an optional comment, explicit local-storage disclosure, and cancel/save actions. Cancel does not submit or persist anything.
- Added authenticated, CSRF-protected `POST /api/v1/scores/recognition-reports/`. Explicit submission stores a versioned per-report directory containing the original image, sanitized model JSON, and `report.json` with the generated ABC, current score content/format, comment, request ID, image digest, and review status.
- Reports are marked `pending_manual_review` and `training_eligible: false`. Submission does not invoke inference, upload training data, or publish the score.
- Added input validation, atomic directory publication, temporary-directory backend tests, create/edit browser coverage, report documentation, and an empty default reports folder.

## Verification

| Check | Result |
|---|---|
| Full backend suite | 201 tests ran; passed with 2 skipped; Django system check clean. This run preceded the final added report-field boundary test. |
| Focused image-recognition/report tests | 27 passed, including invalid/mismatched model output, oversized JSON and text fields, missing image, authentication, CSRF, sanitization, and no inference during save. |
| Frontend typecheck | `pnpm run typecheck` passed. |
| Frontend production build | `pnpm run build` passed; Vite reported the existing 1.08 MB minified chunk warning. |
| Browser tests | 2 targeted Playwright tests passed: create flow, cancel/no-submit, successful multipart submission, responsive widths 360/768/1280, keyboard focus handling, and edit-page visibility. |
| Pylance | No diagnostics in the changed Python report and test files. |

All automated inference/report-flow checks use mocked model responses. No live Roboflow request was made. Tests write reports only to temporary directories; production storage persistence, access controls, and retention were not exercised.

## Open gaps

- P02 v5.6 excludes image recognition, and P03–P05 do not define US-023 acceptance IDs, priority, plan, UX flow, or architecture contract. Reconcile those artifacts before treating this as baselined/release-accepted scope; no canonical IDs or estimates were invented.
- The default report directory is local. Configure private, persistent, access-controlled storage and a retention policy before relying on reports in deployment.
- Model output and user corrections are not verified ground truth. Manual curation is required before any future training use.

No database migration or live-model change was required.
