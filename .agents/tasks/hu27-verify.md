# HU27 — Verification record (iteration 2)

## Review findings addressed

1. **Missing verify file** — this file.
2. **Uncontrolled instrument select in ScoreCreatePage** — converted to controlled `useState`-backed `instrument` / `setInstrument`; submit handler reads from state instead of FormData.
3. **Publish button not gated on recognition loading** — added `onLoadingChange?: (loading: boolean) => void` prop to `InstrumentRecognizer`; `ScoreCreatePage` and `ScoreEditPage` now track `recognizing` state and pass it to `disabled` on the submit button.
4. **FILE_MISSING vs INVALID_FILE_TYPE conflation** — `recognize_instrument_view` now returns `FILE_MISSING` when `uploaded is None` and `INVALID_FILE_TYPE` only for bad magic bytes; `test_missing_file` assertion updated to `FILE_MISSING`.
5. **No ROBOFLOW_TIMEOUT_SECONDS in settings** — `settings.py` now exports `ROBOFLOW_TIMEOUT_SECONDS = int(os.environ.get("ROBOFLOW_TIMEOUT_SECONDS", "10"))`; `call_roboflow` reads `getattr(settings, "ROBOFLOW_TIMEOUT_SECONDS", 10)`.

---

## Backend test run

Command: `python manage.py test scores --verbosity=2` with `DJANGO_DB_ENGINE=sqlite`

Result: **127 tests, 0 failures, 1 skipped** (PostgreSQL column introspection — skipped on SQLite CI by design)

```
Ran 127 tests in 124.274s
OK (skipped=1)
```

All 9 spec cases from the HU27 test suite pass:

| Test | Result |
|---|---|
| test_happy_path_known_instrument | ok |
| test_low_confidence | ok |
| test_unknown_class | ok |
| test_invalid_file_type | ok |
| test_file_too_large | ok |
| test_roboflow_timeout | ok |
| test_roboflow_http_error | ok |
| test_unauthenticated | ok |
| test_pdf_conversion | ok |

---

## Frontend TypeScript check

Command: `npx tsc --noEmit` from `frontend/`

Result: **0 errors** (exit code 0)

---

## Spec verification checklist

- [x] New URL `api/v1/scores/recognize-instrument/` registered before `api/v1/scores/<int:score_id>/` in urls.py
- [x] `.env.example` contains `ROBOFLOW_API_KEY` and `ROBOFLOW_MODEL_ID`
- [x] No `open()`, `default_storage.save()`, or `File()` persistence for uploaded files in `recognize_instrument_view`
- [x] `ROBOFLOW_TIMEOUT_SECONDS` configurable via settings
- [x] Instrument select in `ScoreCreatePage` is controlled via React state
- [x] Publish/save buttons in both pages disabled during recognition in-flight
