# P06.22 US-022 — Get a Draft Score from a Picture

| Field | Value |
|---|---|
| Story | US-022 / HU22 (requester-provided; not reconciled into the current canonical P02-P05 baseline) |
| Status | `IMPLEMENTED_WITH_GAPS` |
| Record type | Retrospective as-built record; documentation only, no code changed in this pass |
| Date | 2026-12-02 |
| Prompt | `ai-pipeline/prompts/06_implementation/P06.22_US-022_get_draft_score_from_picture.md` v1.2 |

## Summary

The create and edit forms offer image upload and camera capture. A selected image is previewed; only explicit confirmation calls the authenticated image-recognition endpoint. Successful conversion inserts an editable ABC draft. The recognition flow does not retain the uploaded image; the separate US-023 report flow retains it only after explicit report submission.

The backend validates supported image types, byte and pixel limits, calls the configured Roboflow note and staff models with server-side credentials, combines detections, validates converter input, and converts detections to ABC. It returns the ABC, request ID, and sanitized model output. Conversion and recognition errors are returned to the user; existing score content is not replaced on a failed request.

## Traceability and implementation

| User-provided behavior | Evidence in repository |
|---|---|
| Upload/camera controls and preview/cancel before inference | `frontend/src/ScoreImageImporter.tsx`; upload and camera handlers; confirmation dialog |
| Explicit confirmation before inference | `ScoreImageImporter.confirmImage()` calls `onConvert()` only from the confirmation button |
| Editable recognized draft and failure preservation | `ScoreImageImporter.tsx`; `frontend/src/ScoreCreatePage.tsx`; `frontend/src/ScoreEditPage.tsx` |
| Server-side image validation, authentication, and CSRF | `backend/scores/image_recognition.py`; `backend/scores/views.py`; `/api/v1/scores/recognize-image/` |
| Two-model inference and merge | `backend/scores/image_recognition.py`; configured note and staff model IDs; API key remains server-side and is transported in an authorization header |
| Detection-to-ABC conversion and converter preflight | `backend/scores/abc_converter.py`; `backend/scores/image_recognition.py` |
| Optional report context without ordinary image retention | `frontend/src/lib/api.ts`; US-023 report flow and `backend/scores/recognition_reports.py` |

No canonical FR/AC/BR/FLOW/ADR IDs are assigned because the current upstream artifacts do not baseline this story.

## API and data behavior

- `POST /api/v1/scores/recognize-image/` requires an authenticated session and CSRF.
- Supported image formats: JPEG, PNG, WebP; configured default limits are 4 MiB and 40 million pixels.
- Configured default models: `sheet-music-player/13` and `sheet-music-9gkme/3`.
- The server calls both models on the same image, merges predictions, drops time-signature detections outside a staff's first 15% width, validates converter preflight, and converts to ABC.
- Output is restricted to the existing 1,000-character score limit and required ABC headers. Unsupported or invalid results fail rather than being presented as successful drafts.
- Ordinary recognition does not persist the image. Optional Roboflow debug JSON is separately configurable and sanitized. US-023 report persistence is a distinct, explicit user action.

## Verification evidence

| Check | Result |
|---|---|
| Backend regression suite | 201 tests ran, 2 skipped, no failures; Django system check clean. This run preceded the final additional US-023 boundary test. |
| Focused image-recognition/report tests | 27 passed after the final boundary test; coverage includes authentication/CSRF, image limits, invalid ABC, both-model calls, merge/converter behavior, and report isolation. |
| Browser checks | 2 targeted Playwright tests passed: create flow confirms cancel makes no inference, confirmation inserts editable ABC, and report behavior; edit flow confirms the report action follows successful recognition. Inference responses were mocked. |
| Frontend typecheck/build | `pnpm run typecheck` and `pnpm run build` passed; Vite reported a large minified chunk warning. |

No live Roboflow request or real-score accuracy evaluation was performed. Camera capture on physical desktop/mobile devices and deployed-storage behavior were not verified.

## Scope boundary and open items

- P02 v5.6 excludes OMR/image recognition; P03 v4.6 does not plan US-022; P04 v4.5 and P05 v4.6 exclude image upload and do not define its flow/contracts. P00/P01 and downstream P07-P10 also retain image/OMR exclusions. Reconcile those artifacts before claiming formally baselined or release-accepted scope.
- Roboflow output and conversion are not certified for real-world score accuracy. Evaluate on an authorized representative score corpus before making an accuracy claim.
- US-024 quality feedback and US-025 normal publication have prompts but remain unbaselined; their requested behaviors and dependencies need upstream decisions.

No application code, tests, configuration, or dependencies were changed while producing this record.
