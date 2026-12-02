# Implementation Log — MVP 3 / Sprint 3 (Score Image Recognition / OMR)

| Field | Value |
|---|---|
| Stage | P06 — Implementation (story increments) |
| Release | MVP 3 - Sprint 3 |
| Branch | `pipeline/mvp2-p00-context` |
| Date of this log | 2026-12-02 |
| Requirements source | `02_requirements/REQUIREMENTS.md` v6.0 §6.4, `product_backlog.json` v6.0 (EPIC-008) |
| Plan source | `03_planning/PRIORITIZATION.md` v5.0 §13 |
| Per-story records | US-022, US-023 and US-027 (file `US-028_METADATA_EXTRACTION_*.md`, working number) ; this log covers all 8 stories with official numbers |
| Agent records | `.agents/tasks/hu27-*`, `hu28-*`, `hu2930-*`, `hu31-*` (plans, reviews, verification) |

## 1. Story status (official numbering)

| Story | HU | Course story (slides 6–7) | Working no. | As-built status | Main code |
|---|---|---|---|---|---|
| US-022 | HU22 | Foto → borrador | HU22, "HU30" | IMPLEMENTED (two paths: two-model Roboflow + OpenCV; alternative OMR `music-score-detail/8`) | `image_recognition.py`, `abc_builder.py`, `note_analysis.py`, `omr.py`, `ScoreImageImporter.tsx`, `ScoreScanner.tsx` |
| US-023 | HU23 | Revisión y corrección | HU23 | PARTIAL — editing + private problem report implemented; side-by-side photo/result view missing (AC-137) | `recognition_reports.py`, `ScoreRecognitionReport.tsx` |
| US-024 | HU24 | Calidad de captura | HU24 | NOT IMPLEMENTED — blocked by Q-036 | Prompt `P06.24` only |
| US-025 | HU25 | Publicación | HU25 | IMPLEMENTED — existing publish flow + `tests_publish_recognized.py` | `ScoreCreatePage.tsx`, `ScoreEditPage.tsx`, `scores_view` |
| US-026 | HU26 | Sugerir instrumento | "HU27" | IMPLEMENTED (Gemini Vision) | `instrument_recognition.py`, `InstrumentRecognizer.tsx` |
| US-027 | HU27 | Extraer metadatos | "HU28" | PARTIAL — title, composer, metre, clef, tempo; **tonality missing** (AC-135) | same call as US-026; record `US-028_METADATA_EXTRACTION_*.md` |
| US-028 | HU28 | Preparar la imagen | "HU29" | PARTIAL — grayscale, binarise, deskew, denoise, uniform border crop; **no page/background detection** (AC-136) | `preprocessing.py` |
| US-029 | HU29 | Localizar incertidumbre | "HU30" + "HU31" | IMPLEMENTED — failed measures, confidence map, canvas overlay | `omr.py` (`failed_measures`, `_get_failed_regions`), `ScoreScanner.tsx` |

## 2. Endpoints (all require session + CSRF)

| Method | Path | Story | Response |
|---|---|---|---|
| POST | `/api/v1/scores/recognize-image/` (field `image`) | US-022 | `{abc, request_id, model_output}`; 400 invalid, 413 too large, 422 unrecognised, 503 provider |
| POST | `/api/v1/scores/recognition-reports/` | US-023 | `{report_id}`; stored under `SCORE_RECOGNITION_REPORTS_DIR` |
| POST | `/api/v1/scores/recognize-instrument/` (field `file`) | US-026, US-027 | `{instrument, title, composer, time_signature, clef, tempo}`; 503 `AI_SERVICE_UNAVAILABLE` |
| POST | `/api/v1/scores/omr/` (field `file`) | US-028, US-022 (OMR path), US-029 | `{abc, failed_measures, confidence_map, failed_regions}`; 503 `OMR_SERVICE_UNAVAILABLE` |

## 3. Story records

### US-026 — Recognize instrument from a score image or PDF (HU26)

- Upload validated by magic bytes (JPG, PNG, WEBP, PDF ≤ 10 MB, BR-034); PDFs converted to JPEG in memory with `pdf2image` (first page only, EDGE-038). Nothing is persisted (BR-035).
- First iteration used Roboflow classification (`hu27-plan.md`); replaced by **Gemini Vision** (`hu27-gemini-plan.md`) because no suitable instrument-classification model was available. The same call now serves HU27 (AC-105).
- Instrument mapped to the Notara catalogue; unknown or low-confidence values return `null` and the field is left unchanged (AC-098; Q-031 default 0.80, Q-032 mapping documented in the HU26 plan).
- `InstrumentRecognizer.tsx` shows notice M-12, loading state and disables publish while analysing (AC-100, AC-102).
- **Fix 2026-12-02:** `gemini-3.5-flash-lite` rejects `thinkingConfig.thinkingBudget = 0` with HTTP 400, which made every call fail with 503. Changed to `thinkingLevel: "minimal"` in `instrument_recognition.py`. Local timeout raised to `GEMINI_TIMEOUT_SECONDS=30` because image analysis exceeds 8 s.

### US-028 — Pre-process score image for OMR (HU28)

- `preprocess_score_image(bytes) -> bytes`: grayscale → adaptive binarisation → deskew (`_deskew`, skips angles > 45°) → denoise preserving staff lines → border crop → JPEG (AC-109–AC-112).
- Any OpenCV failure logs the error and returns the original bytes (AC-113).
- Dependencies: `opencv-python`, `numpy`. Production Docker image needs `libgl1`, `libglib2.0-0` (fixed in commit `4ecb0c8`, see P08).

### US-022 (alternative OMR path) and US-029 — OMR with Roboflow and failed-measure feedback (working no. "HU30")

- `run_omr`: pre-process (US-028) → `_call_roboflow` (POST `https://serverless.roboflow.com/{ROBOFLOW_MODEL_ID}`) → `_group_into_measures` (bar-lines or inferred) → `_assemble_abc` (`L:1/4`, `K:C`, pitch from vertical position) → `_find_failed_measures` (mean confidence < `LOW_CONF_THRESHOLD = 0.60`).
- Class map for model `music-score-detail/8` (durations, rests, clefs, accidentals) in `omr.py`.
- Crops of failed measures are uploaded to Roboflow Active Learning in a daemon thread when `ROBOFLOW_ACTIVE_LEARNING_URL` is set (AC-117; Q-035 open).
- `ScoreScanner.tsx`: "Escanear partitura (OMR)" button, confirm before replacing content, ABC field marked as AI-generated and disclaimer (AC-115, AC-118).
- **Configuration fix 2026-12-02:** `.env.example` pointed to `music-notation/1`, which does not exist on Roboflow (HTTP 404 → 503). Corrected to `music-score-detail/8`, the model the class map was written for.

### US-029 — Low-confidence regions overlay (HU29)

- `_call_roboflow` now returns `(predictions, img_w, img_h)`; `_get_failed_regions` converts failed measures to padded, clamped pixel boxes; `omr_view` adds `failed_regions` to the JSON.
- `ScoreScanner.tsx` draws the boxes on a `<canvas>` over the scanned image, lists "Regiones con baja confianza — revisa el ABC en estas secciones", and revokes the object URL on every exit path (AC-133, AC-134).
- Review findings fixed in `3428288` (test fixture class names, URL leak, debug `print`). Commit `b74ffc9` refined region detection.

### US-024 — Photo-quality feedback (HU24)

Not implemented. `P06.24` lists six decisions required before coding (thresholds, warn/block behaviour, guidance per condition, meaning of "multiple pages", where assessment runs, acceptance data). Tracked as Q-036.

### US-025 — Publish the recognized score (HU25)

No new code: the recognised ABC is inserted into the same create/edit form, and publication uses the existing US-004 endpoint and validation (BR-036, BR-037). Neither the image nor model output is attached to the score, and publishing does not submit a report (AC-132). A dedicated end-to-end test from recognition to publication is still missing.

## 4. Configuration (MVP 3)

| Variable | Used by | Value / default |
|---|---|---|
| `ROBOFLOW_API_KEY` | US-022 (both paths) | secret, server-side only |
| `ROBOFLOW_NOTES_MODEL_ID` / `ROBOFLOW_STAVES_MODEL_ID` | US-022 | `sheet-music-player/13` / `sheet-music-9gkme/3` |
| `ROBOFLOW_MODEL_ID` | US-022 (OMR path) | `music-score-detail/8` |
| `ROBOFLOW_TIMEOUT_SECONDS` | US-022 (OMR path) | 15 (30 recommended locally) |
| `ROBOFLOW_ACTIVE_LEARNING_URL` | US-022 (OMR path) | empty = disabled |
| `SCORE_RECOGNITION_REPORTS_DIR` | US-023 | `var/score-recognition-reports`; Railway `/data/score-recognition-reports` |
| `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_TIMEOUT_SECONDS` | US-026, US-027 | shared with MVP 2; 30 s recommended for vision |
| `POPPLER_PATH` | US-026 (PDF) | needed on Windows only |

## 5. Demo assets

`demo/` contains a score generator (`make_demo_scores.py`), four sample scores, an API smoke script (`probar_hu_mvp3.py`) and the demo script `GUION_DEMO.md`.
