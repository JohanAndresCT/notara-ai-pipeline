# HU29 / HU30 Delivery Summary

## Verification results (final run)

| Suite | Result |
|---|---|
| `DJANGO_DB_ENGINE=sqlite python manage.py test scores` (142 tests) | ✅ OK, 1 skipped |
| `npx tsc --noEmit` (frontend) | ✅ No errors |

---

## Commits on `main` (most recent first)

```
86ac83a fix: address HU29/HU30 review findings (AC-118 AI mark, 1000-char OMR guard, model default)
321d50b fix(scores): raise Gemini maxOutputTokens to 1024 to stop MAX_TOKENS truncation
384cc69 feat(frontend): HU30 scan-score OMR button and wiring (FEAT-003)
32ef43b feat(scores): HU30 Roboflow OMR endpoint and pipeline (FEAT-002)
834ff06 feat(scores): HU29 image pre-processing pipeline (FEAT-001)
```

---

## Files created

| File | Purpose |
|---|---|
| `backend/scores/preprocessing.py` | HU29 — OpenCV pipeline: grayscale→binarize→deskew→denoise, returns JPEG bytes |
| `backend/scores/tests_preprocessing.py` | 8 unit tests for preprocessing (AC-109–113) |
| `backend/scores/omr.py` | HU30 — Roboflow symbol detection, measure grouping, ABC assembly, failed-measure detection, Active Learning fire-and-forget upload |
| `backend/scores/tests_omr.py` | 8 unit tests for OMR pipeline and endpoint (all external calls mocked) |
| `frontend/src/ScoreScanner.tsx` | HU30 — "Escanear partitura (OMR)" button with file picker, loading state, failed-measure feedback |

## Files modified

| File | Change |
|---|---|
| `backend/scores/views.py` | Added `omr_view` (POST `/api/v1/scores/omr/`) |
| `backend/notara_backend/urls.py` | Registered `api/v1/scores/omr/` route |
| `backend/notara_backend/settings.py` | Added `ROBOFLOW_API_KEY`, `ROBOFLOW_MODEL_ID`, `ROBOFLOW_TIMEOUT_SECONDS`, `ROBOFLOW_ACTIVE_LEARNING_URL` settings |
| `backend/requirements.txt` | Added `opencv-python-headless` and `numpy` |
| `frontend/src/lib/api.ts` | Added `scanScore()`, `OmrResult`, `OmrServiceError` |
| `frontend/src/ScoreCreatePage.tsx` | Mounted `<ScoreScanner>`, added AI-generated field mark (AC-118) |
| `frontend/src/ScoreEditPage.tsx` | Same as above |
| `frontend/src/index.css` | `.ai-generated` styles for OMR-scanned ABC field (AC-118) |
| `.env.example` | HU30 Roboflow block |

---

## Endpoints created

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/api/v1/scores/omr/` | Required (session cookie + CSRF) | Accepts image/PDF (≤ 10 MB). Returns `{abc, failed_measures, confidence_map}`. 503 if Roboflow is unavailable. |

The existing `/api/v1/scores/recognize-instrument/` endpoint is unchanged.

---

## Environment variables to configure in `.env`

```dotenv
# HU30: Roboflow OMR — symbol-detection model that converts a score photo to ABC.
# Get key and model ID at https://roboflow.com
ROBOFLOW_API_KEY=            # required; OMR endpoint returns 503 without it
ROBOFLOW_MODEL_ID=music-notation/1   # default works for the public music-notation model
ROBOFLOW_TIMEOUT_SECONDS=15  # optional; seconds to wait for Roboflow HTTP response
ROBOFLOW_ACTIVE_LEARNING_URL=        # optional; upload URL for failed-measure crops (Active Learning)
```

---

## Manual test steps

1. **Start the backend**
   ```bash
   cd backend
   DJANGO_DB_ENGINE=sqlite ./venv/Scripts/python manage.py runserver 8000
   ```

2. **Log in** via `/api/v1/auth/login/` (or use the React frontend).

3. **Test the OMR endpoint directly**
   ```bash
   # Obtain CSRF token first
   curl http://localhost:8000/api/v1/csrf/   # → {"csrfToken": "..."}

   curl -X POST http://localhost:8000/api/v1/scores/omr/ \
     -b "sessionid=<your-session>" \
     -H "X-CSRFToken: <token>" \
     -F "file=@/path/to/score.jpg"
   # Expected: HTTP 200 {"abc":"X:1\n...","failed_measures":[...],"confidence_map":{...}}
   ```

4. **Test the frontend button**
   - Open Create Score or Edit Score page.
   - Click "Escanear partitura (OMR)", pick a score image (JPEG/PNG/PDF).
   - The ABC field fills with the recognized notation and shows a purple "Generado por IA (OMR)" label (AC-118).
   - If any measures were low-confidence, a warning names the measure numbers.

5. **Test the pre-processing alone** (unit)
   ```bash
   DJANGO_DB_ENGINE=sqlite ./venv/Scripts/python manage.py test scores.tests_preprocessing
   ```

6. **Verify Active Learning** (optional): set `ROBOFLOW_ACTIVE_LEARNING_URL` to your Roboflow project upload URL; upload a score with a deliberately blurry measure; the backend log should show a `WARNING scores.omr` entry if the upload fails (network error) but the endpoint still returns 200.
