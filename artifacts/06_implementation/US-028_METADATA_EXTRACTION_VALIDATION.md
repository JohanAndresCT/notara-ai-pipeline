# US-028 — Score Metadata Extraction: Validation Record

**Story:** US-028 / HU28  
**Date:** 2026-12-01

---

## Acceptance Criteria Validation Table

| AC    | Criterion                                                                                   | Validation method                                                                                                              | Result  |
|-------|---------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------|---------|
| AC-103 | Title is pre-filled only when the form field is currently empty.                           | `ScoreCreatePage` / `ScoreEditPage` `onMetadataChange` handler: `meta.title !== null && !title.trim()` guard before `setTitle`. Covered by code review; no automated test needed (pure conditional logic). | PASS    |
| AC-104 | Each metadata field is applied independently; null fields do not overwrite existing values. | `_clean()` helper converts Gemini null/"null" strings to Python `None`; `NULL_METADATA` constant ensures all six keys are present even on error. `test_partial_fill_some_fields_null` and `test_all_null_metadata_instrument_recognised` cover this. | PASS    |
| AC-105 | Only one Gemini API call is made per upload.                                                | `call_gemini_vision` sends a single HTTP request returning all six fields. `recognize_instrument_view` calls it once. Verified by code review and test mocking. | PASS    |
| AC-106 | Service-unavailable error shows a user-friendly message.                                    | `InstrumentRecognizer` catch block sets "El análisis no está disponible en este momento. Completa los campos manualmente." `test_ai_service_timeout` / `test_ai_service_http_error` verify 503 response. | PASS    |
| AC-107 | Backend returns all six metadata keys on every 200 response.                               | `recognize_instrument_view` explicitly names all six keys in `JsonResponse`. `test_happy_path_known_instrument` and `test_all_null_metadata_response` verify keys are present. | PASS    |
| AC-108 | Frontend `ScoreMetadata` type matches backend response shape.                              | `ScoreMetadata` interface has the same six keys; `recognizeInstrument` maps `payload` through explicit `?? null` for each key, so missing keys become `null`. TypeScript type-check passes (`tsc --noEmit` exit 0). | PASS    |

---

## Backend Test Commands

```bash
# From backend/ with the virtualenv active:
python manage.py test scores

# Expected output:
# Ran 127 tests in ~125s
# OK (skipped=1)
```

The skipped test is an existing test unrelated to HU28 (a network-dependent
integration test guarded by a skip decorator).

---

## Frontend Type-Check Command

```bash
# From frontend/:
npx tsc --noEmit

# Expected: exits 0 with no output (no errors).
```

---

## Manual Smoke Test

1. Start the backend (`python manage.py runserver`) and the frontend dev server.
2. Log in and navigate to `/scores/new` (ScoreCreatePage).
3. Leave the **Título** field empty.
4. Under "Identificar instrumento desde partitura", upload a JPG/PNG image of a piano score.
5. Verify the status message shows: `Datos identificados: Instrumento: Piano · Compás: 4/4` (or whichever fields Gemini returns).
6. Verify the **Instrumento** select was set to the detected instrument.
7. Verify the **Título** field was pre-filled with the detected title (if any).
8. Now type a title manually in the **Título** field and upload the same image again.
9. Verify the **Título** field is NOT overwritten (AC-103).
10. Navigate to an existing score's edit page (`/scores/<id>/edit`).
11. Repeat steps 3–9 on the ScoreEditPage.
12. Test a PDF upload: upload a PDF score and verify the same behavior.
13. Simulate a network failure (disable the backend) and verify the error message
    "El análisis no está disponible en este momento. Completa los campos manualmente."
    appears in red.
