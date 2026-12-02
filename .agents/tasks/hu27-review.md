# Instrument recognition from score image or PDF (HU27)

A new `/api/v1/scores/recognize-instrument/` endpoint accepts a JPEG, PNG, WEBP, or PDF upload, validates it via magic bytes, converts PDFs to JPEG in memory using `pdf2image`, sends the result to Roboflow for inference, and returns a mapped Notara instrument name or `null` when confidence is below the 0.80 threshold. The frontend gets an `InstrumentRecognizer` component that pre-validates client-side, calls the endpoint, and populates the instrument `<select>` on success. Test coverage reaches all 9 spec cases.

**Watch for:** The verify file is present and records 127/0/1 (confirmed). URL ordering is satisfied — `recognize-instrument/` precedes `<int:score_id>/` in both `api/` and `api/v1/` stacks (confirmed). The `recognizeInstrument` frontend function returns `{instrument: null}` on 400/503 instead of throwing, consistent with the spec requirement and the component's expectation (confirmed).

**Verdict**: APPROVED

---

## High-level view

File validation happens in `validate_file`, which reads 12 bytes for the magic-byte check before reading the rest, capping at 10 MB + 1 byte to detect overflow without loading the entire file. JPEG, PNG, WEBP, and PDF are all covered. PDF-to-JPEG conversion calls `convert_from_bytes` entirely in memory — no `open()`, no `default_storage.save()`, no Django file storage.

The Roboflow call in `call_roboflow` base64-encodes the bytes, POSTs to the standard inference URL, and raises `RuntimeError("timeout")` for both `Timeout` and `ConnectionError`. The view maps any `RuntimeError` to 503 `AI_SERVICE_UNAVAILABLE`, so both error variants reach the frontend as the same code. The API key is read from `settings.ROBOFLOW_API_KEY` and never appears in a log call.

The confidence threshold and label mapping live in `parse_roboflow_result`: best prediction by confidence, compare against 0.80, lowercase lookup in `INSTRUMENT_MAP`. Both below-threshold and unmapped-label cases return `None`.

The frontend `recognizeInstrument` absorbs all HTTP errors by returning `{instrument: null}`. `InstrumentRecognizer` does client-side type and size checks before calling the API, shows a loading state while the call is in-flight, disables the file input and gates the publish/save button via `onLoadingChange`, and surfaces three distinct status messages. The M-12 consent notice is present verbatim.

---

<details>
<summary>Issues (0)</summary>

No blocking findings.

</details>

---

<details>
<summary>Details</summary>

## Verification record

`hu27-verify.md` is present and records iteration 2 results: 127 tests, 0 failures, 1 skipped (PostgreSQL introspection on SQLite CI), and `tsc --noEmit` with 0 errors. The five issues fixed in iteration 2 are documented: FILE_MISSING/INVALID_FILE_TYPE split, controlled `instrument` state in `ScoreCreatePage`, publish-button gating via `onLoadingChange`, `ROBOFLOW_TIMEOUT_SECONDS` in settings, and this verify file itself. All 9 spec test cases are listed as passing.

## Magic-byte validation and size cap

`validate_file` reads 12 bytes first (`file_obj.read(12)`), then `seek(0)` and re-reads up to `max_bytes + 1`. The WEBP check correctly gates on `header[8:12] == b"WEBP"` in addition to the leading `RIFF` signature. The 10 MB check reads exactly `max_bytes + 1` bytes and fails if `len(data) > max_bytes` — a file of exactly 10 MB passes, one byte over fails. Unknown magic → `ValueError("INVALID_FILE_TYPE")` → 400.

## PDF conversion path

`convert_from_bytes` is called with `first_page=1, last_page=1, fmt="jpeg"`, result saved to a `BytesIO` buffer via `pages[0].save(buf, format="JPEG")`, and `buf.getvalue()` returned. No temporary files, no Django file storage, no `open()`. The test `test_pdf_conversion` patches `convert_from_bytes` and asserts that bytes passed to `call_roboflow` start with `\xff\xd8\xff`.

## Roboflow call and credential handling

`call_roboflow` sends the key in the `Authorization: Bearer` header. The key never appears in any `logger.*` call in `instrument_recognition.py`. On `Timeout` and `ConnectionError` it raises `RuntimeError("timeout")`; on `status_code >= 400` it raises `RuntimeError(f"HTTP {status_code}")`. The view catches any `RuntimeError` and returns 503 — the specific message string is never surfaced to the client.

## URL ordering

`api/v1/scores/recognize-instrument/` is registered at a position before `api/v1/scores/<int:score_id>/` in `urls.py`. The same ordering holds in the legacy `api/` namespace. Django matches in definition order, so the string route wins.

## Frontend API contract

`recognizeInstrument` obtains a CSRF token via `getCsrfToken()`, appends the file to `FormData`, and returns `{instrument: null}` on any non-OK response or fetch failure. The type `Promise<{ instrument: string | null }>` matches what `InstrumentRecognizer` destructures.

`InstrumentRecognizer` enforces `ALLOWED_TYPES` and `MAX_BYTES` before the fetch. The spinner ("Analizando...") is conditionally rendered while `loading` is true. The `input` element is `disabled` during loading or when the `disabled` prop is set. Three `statusMsg` paths: instrument found (success color), `instrument === null` (error color, manual-selection prompt), and caught error (error color, service-unavailable message).

## Test coverage

All 9 spec cases are covered:

1. Happy path — returns `instrument: "Piano"`
2. Low confidence — returns `instrument: null`
3. Unknown class — returns `instrument: null`
4. Invalid file type — 400 `INVALID_FILE_TYPE`
5. Oversized file — 400 `FILE_TOO_LARGE`
6. Roboflow timeout — 503 `AI_SERVICE_UNAVAILABLE`
7. Roboflow HTTP error — 503 `AI_SERVICE_UNAVAILABLE`
8. Unauthenticated — 401
9. PDF conversion — 200, JPEG magic confirmed in bytes passed to `call_roboflow`

Beyond the 9 spec cases: CSRF enforcement, missing file body (`FILE_MISSING`), all `INSTRUMENT_MAP` label entries, highest-confidence selection across multiple predictions, `call_roboflow` unit tests for success/timeout/connection-error/HTTP-400/HTTP-500, and `validate_file` unit tests for each accepted format.

## Settings

`settings.py` exports `ROBOFLOW_API_KEY`, `ROBOFLOW_MODEL_ID` (default `"instrument-classification/1"`), and `ROBOFLOW_TIMEOUT_SECONDS` (default `10`) from `os.environ`. `call_roboflow` reads the timeout via `getattr(settings, "ROBOFLOW_TIMEOUT_SECONDS", 10)`, which also works if the setting is absent.

</details>

---

<details>
<summary>File map</summary>

| File | Change |
|---|---|
| `backend/scores/instrument_recognition.py` | New module: magic-byte validation, PDF conversion, Roboflow call, label mapping |
| `backend/scores/views.py` | `recognize_instrument_view` added |
| `backend/notara_backend/urls.py` | `recognize-instrument/` registered before `<int:score_id>/` |
| `backend/requirements.txt` | `requests==2.32.4` and `pdf2image==1.17.0` added |
| `.env.example` | `ROBOFLOW_API_KEY`, `ROBOFLOW_MODEL_ID` documented |
| `backend/notara_backend/settings.py` | `ROBOFLOW_API_KEY`, `ROBOFLOW_MODEL_ID`, `ROBOFLOW_TIMEOUT_SECONDS` from env |
| `backend/scores/tests_recognize_instrument.py` | New test file covering all 9 spec cases plus extras |
| `frontend/src/lib/api.ts` | `recognizeInstrument` added |
| `frontend/src/InstrumentRecognizer.tsx` | New component with client-side validation, spinner, M-12 notice |
| `frontend/src/ScoreCreatePage.tsx` | `InstrumentRecognizer` integrated; instrument select controlled via `useState` |
| `frontend/src/ScoreEditPage.tsx` | `InstrumentRecognizer` integrated; `recognizing` gates save button |

</details>
