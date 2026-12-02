# Implementation Plan — HU29 (US-029) + HU30 (US-030)

Project: notara-ai-pipeline (Django 5.2 REST backend + React 19/Vite/Tailwind v4 frontend).
Authoritative specs: `prompts/06_implementation/P06.X_US-029_score_image_preprocessing.md` and `P06.X_US-030_omr_roboflow_pipeline.md`.

This plan is also decomposed into FEAT artifacts under `.agents/tasks/hu2930-task/` (context.json + features/FEAT-001..003.json), which carry the same content with full step detail. The workflow executes the FEATs.

## Key decisions (with rationale)

1. **requirements.txt pins use `>=`, not `==`.** Local Python is 3.14 with cv2 5.0.0 / numpy 2.5.4 already importable; `opencv-python-headless==4.10.0.84` / `numpy==2.1.3` have no cp314 wheels and a `pip install -r` would fail. Record `opencv-python-headless>=4.10.0.84`, `numpy>=2.1.3`; do not run pip install (already satisfied).
2. **503 error body uses the existing `error_response` helper** (JSON `{code, message, errors}` with `code: "OMR_SERVICE_UNAVAILABLE"`), matching HU27's `AI_SERVICE_UNAVAILABLE` pattern, instead of inventing a new `{"error": ...}` shape.
3. **`_call_roboflow` returns None when `ROBOFLOW_MODEL_ID` or `ROBOFLOW_API_KEY` is empty** (no HTTP call), and `run_omr` then raises `RuntimeError("roboflow_unavailable")` → view maps to 503. Unconfigured environments degrade to "service unavailable" rather than crashing.
4. **`scanScore` throws a typed error on network/!ok and returns parsed body only on 200**, so the component can distinguish "service down" (message: "El reconocimiento no está disponible en este momento.") from "no symbols detected" (message: "No se pudieron reconocer los símbolos musicales..."), which the spec's return-null-always shape could not distinguish.
5. **ABC assembly is intentionally simple/monophonic** (per HU30 spec §5.1: PITCH_MAP y-heuristic + DURATION_MAP), documented in the module docstring; MVP-acceptable.
6. **New frontend component `ScoreScanner.tsx`** (default export) modeled on AbcFileLoader, placed in the existing `input-tools` group of both editor pages; it reuses each page's `insertAbc` (which sets content + switches format to ABC), so AC-115 falls out of existing behavior.

## Ordered items

- [ ] 1. **FEAT-001 — HU29 pre-processing module.**
      Create `backend/scores/preprocessing.py` (`preprocess_score_image`, `_deskew`, `_crop_borders`; grayscale → deskew ±15° → Otsu → fastNlMeansDenoising h=10 → border crop → JPEG q95; any exception returns original bytes + logs). Add `opencv-python-headless>=4.10.0.84` and `numpy>=2.1.3` to `backend/requirements.txt`. Create `backend/scores/tests_preprocessing.py` (6 tests: grayscale_binarization, deskew_small_angle, deskew_large_angle_skipped, denoising_preserves_lines, output_is_jpeg, corrupt_input_returns_original; synthetic images via numpy/cv2).
      Files: `backend/scores/preprocessing.py`, `backend/requirements.txt`, `backend/scores/tests_preprocessing.py`
      Verify: `cd backend && python manage.py test scores.tests_preprocessing -v 2` → 6 pass; then `python manage.py test scores` → all pass.

- [ ] 2. **FEAT-002 — HU30 backend OMR pipeline, endpoint, settings.**
      Create `backend/scores/omr.py` (`run_omr`, `_call_roboflow`, `_group_into_measures`, `_find_failed_measures`, `_assemble_abc`, `_estimate_pitch`, `_upload_failed_crops` in a daemon thread, LOW_CONF 0.60). Add `omr_view` to `backend/scores/views.py` (auth 401, CSRF, multipart `file`, `validate_file` → 400s, RuntimeError → 503 `OMR_SERVICE_UNAVAILABLE`). Register `path("api/v1/scores/omr/", omr_view, name="score-omr")` in `backend/notara_backend/urls.py` **before** the `<int:score_id>` route. Add `ROBOFLOW_API_KEY`, `ROBOFLOW_MODEL_ID`, `ROBOFLOW_TIMEOUT_SECONDS` (default 15), `ROBOFLOW_ACTIVE_LEARNING_URL` to `backend/notara_backend/settings.py`. Append the 4 keys to root `.env.example` (`ROBOFLOW_MODEL_ID=music-notation/1`, `ROBOFLOW_TIMEOUT_SECONDS=15`). Create `backend/scores/tests_omr.py` (8 tests, `_call_roboflow` / `run_omr` / `urlopen` mocked, following `tests_recognize_instrument.py`'s Client+CSRF+force_login patterns).
      Files: `backend/scores/omr.py`, `backend/scores/views.py`, `backend/notara_backend/urls.py`, `backend/notara_backend/settings.py`, `.env.example`, `backend/scores/tests_omr.py`
      Verify: `cd backend && python manage.py test scores.tests_omr -v 2` → 8 pass; full `python manage.py test scores` → all pass (HU27/HU28 untouched).

- [ ] 3. **FEAT-003 — HU30 frontend.**
      In `frontend/src/lib/api.ts`: `OmrResult` interface + `scanScore(file)` (CSRF + multipart POST `/api/v1/scores/omr/`; typed throw on network/!ok; null-shape only from a 200 with abc null). Create `frontend/src/ScoreScanner.tsx` (default export; button "Escanear partitura (OMR)"; accept jpg/png/webp/pdf ≤10 MB; confirm-on-replace; spinner + onLoadingChange; messages: approximation disclaimer, compases list, no-symbols, service-unavailable — exact Spanish copy in FEAT-003.json). Wire into `ScoreCreatePage.tsx` and `ScoreEditPage.tsx` `input-tools` groups, disabling publish/save while scanning.
      Files: `frontend/src/lib/api.ts`, `frontend/src/ScoreScanner.tsx`, `frontend/src/ScoreCreatePage.tsx`, `frontend/src/ScoreEditPage.tsx`
      Verify: `cd frontend && npx tsc --noEmit` → 0 errors.

- [ ] 4. **Convergence: cross-FEAT integration verification + review loop.**
      Full backend suite + tsc; fix seams (e.g. ABC output must pass the existing ABC validation regexes used by publish: X/T/M/L/K headers and a musical line with notes — `_assemble_abc`'s output must satisfy `ABC_MUSIC_LINE_PATTERN`); reviewer writes verdict to `.agents/tasks/hu2930-review.json` (`{"verdict": "APPROVED" | "CHANGES_REQUESTED"}`); loop until APPROVED, then merge/finalize (local commits only, no push).

## Hard constraints (restated for implementers)

- Do NOT modify `validate_file`, `INSTRUMENT_MAP`, or any HU27/HU28 code path.
- All UI copy in Spanish exactly as specified.
- Frontend: React 19, Tailwind v4, default exports, double quotes for strings with apostrophes.
- Never push; commit locally on the current branch.
