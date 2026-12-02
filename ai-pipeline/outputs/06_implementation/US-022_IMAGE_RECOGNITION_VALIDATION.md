# US-022 Get a Draft Score from a Picture — Validation Report

| Field | Value |
|---|---|
| Validator | `P06_code_review.md` v2.0 (retrospective as-built evidence review) |
| Date | 2026-12-02 |
| Overall result | `PASS_WITH_WARNINGS` |
| Execution status | `PARTIAL` |
| DoD status | `PENDING_REVIEW` (upstream scope reconciliation and real-model/device acceptance remain open) |

The criteria below restate requester-provided US-022 behavior and are not canonical AC IDs.

## Acceptance criteria

| Criterion | Result | Evidence |
|---|---|---|
| Upload/camera selection gives a preview and allows cancellation before inference | PASS_WITH_LIMITATION | `ScoreImageImporter.tsx` implements file preview, camera preview, capture, and cancel. Browser E2E verifies file selection/cancel with zero inference calls; physical-device camera behavior was not run. |
| Confirmation sends one image for recognition | PASS | Playwright mocked endpoint observed one request after confirmation and none after cancel. |
| Valid conversion inserts an editable ABC draft | PASS | Playwright verifies the returned ABC is placed in the score editor; backend test verifies successful response includes ABC and request ID. |
| Existing content is preserved on cancel and recognition failure | PASS_WITH_LIMITATION | Cancel path is exercised with an empty form; component applies `onLoad` only after successful conversion. Existing populated-content failure preservation is covered by code path, not a dedicated browser assertion in this run. |
| Input and model failures are rejected explicitly | PASS | Backend tests cover unsupported/invalid and oversized images, unconfigured models, invalid/oversized ABC output, rejected predictions, and unavailable inference. |
| Both configured models are called and their results are converted | PASS_WITH_LIMITATION | Backend tests mock both models, verify same-image calls, header-based authentication, merged detections, and converter outcomes. No live model or real-score accuracy check was run. |
| Image is not retained by ordinary inference; reports remain a separate opt-in | PASS | Recognition endpoint returns data without writing the uploaded image; separate US-023 report tests verify explicit persistence. |
| Normal score publication rules still apply | PASS_WITH_LIMITATION | Returned output is checked against ABC structure and the 1,000-character limit before insertion. End-to-end publication from a recognized draft was not verified as a dedicated US-022 acceptance check. |

## Verification

- Full backend suite: 201 tests, 2 skipped, no failures; Django system check clean. Run preceded the final additional US-023 boundary test.
- Focused image-recognition/report tests: 27 passed after that boundary test.
- Targeted Playwright create/edit tests: 2 passed with mocked inference.
- Frontend typecheck and production build passed; Vite emitted a large-chunk warning.
- No live Roboflow call, real-image accuracy corpus, physical camera check, or deployment storage check was performed.

## Findings

| ID | Severity | Finding | Evidence | Recommendation |
|---|---|---|---|---|
| IMPL-VAL-022-01 | MEDIUM | US-022 is outside current P02-P05 scope and lacks canonical acceptance IDs and supporting flow/contracts. | P02 v5.6, P03 v4.6, P04 v4.5, P05 v4.6, and P00/P01 exclusions. | Reconcile requirements, backlog, plan, UX, architecture and downstream prompts before claiming canonical acceptance. |
| IMPL-VAL-022-02 | MEDIUM | Live model accuracy and real score-photo performance are unverified. | Automated inference is mocked; no authorized representative score corpus was evaluated. | Define an evaluation corpus and quality threshold through the approved requirements process, then run an authorized integration evaluation. |
| IMPL-VAL-022-03 | LOW | Physical camera checks and end-to-end publication from a recognized draft were not performed. | Browser evidence covers upload flow and mocked ABC insertion only. | Verify camera on supported devices and trace the recognized draft through ordinary publication when the corresponding US-025 scope is approved. |

## Decision

`PASS_WITH_WARNINGS` for the tested as-built upload, mocked-recognition, and editable-draft behavior. Execution remains `PARTIAL`, and DoD `PENDING_REVIEW`; this does not certify Roboflow accuracy, formal P02-P05 approval, device camera acceptance, production storage, or release readiness.
