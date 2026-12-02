# US-028 — Score Metadata Extraction: Implementation Record

**Story:** US-028 / HU28  
**Date:** 2026-12-01  
**Status:** READY_FOR_REVIEW  
**Constraint:** AC-105 — one Gemini call per upload, never two.

---

## Q-033 / Q-034 Resolution

### Form fields inspected

| Form page        | State key / path           | Input element                    |
|------------------|----------------------------|----------------------------------|
| ScoreCreatePage  | `title` (`useState`)       | `<input name="title">`           |
| ScoreCreatePage  | `instrument` (`useState`)  | `<select name="instrument">`     |
| ScoreCreatePage  | `description`              | uncontrolled (FormData only)     |
| ScoreCreatePage  | `format` (`useState`)      | format picker buttons            |
| ScoreCreatePage  | `content` (`useState`)     | `<textarea name="content">`      |
| ScoreEditPage    | `values.title`             | `<input id="edit-title">`        |
| ScoreEditPage    | `values.instrument`        | `<select id="edit-instrument">`  |
| ScoreEditPage    | `values.description`       | `<input id="edit-description">`  |
| ScoreEditPage    | `values.format`            | format picker buttons            |
| ScoreEditPage    | `values.content`           | `<textarea id="edit-content">`   |

### Metadata field → form field mapping

| Gemini field     | Form field?                              | Action applied                                      |
|------------------|------------------------------------------|-----------------------------------------------------|
| `instrument`     | Yes — `instrument` / `values.instrument` | Pre-filled unconditionally (HU27 behavior preserved)|
| `title`          | Yes — `title` / `values.title`           | Pre-filled **only if the field is currently empty** |
| `composer`       | **No field in either page**              | Extracted, included in summary string; not written to form state |
| `time_signature` | **No field in either page**              | Extracted, included in summary string; not written to form state |
| `clef`           | **No field in either page**              | Extracted, included in summary string; not written to form state |
| `tempo`          | **No field in either page**              | Extracted, included in summary string; not written to form state |

`composer` is included in the metadata dict returned by the backend and
in the `ScoreMetadata` TypeScript interface, but it is intentionally
excluded from the `InstrumentRecognizer` summary (no form field to receive
it and showing it without a matching input would be confusing).

---

## AC-105 Confirmation

`call_gemini_vision` performs a single HTTP call to the Gemini API and returns
all six fields in one response dict. `recognize_instrument_view` calls
`call_gemini_vision` exactly once per upload. No second call is made.

---

## Files Changed

### `backend/scores/instrument_recognition.py`

1. **`_SYSTEM_PROMPT`** — replaced with a prompt that requests all six fields
   (`instrument`, `title`, `composer`, `time_signature`, `clef`, `tempo`) and
   instructs the model to respond with `null` for any field it cannot determine.

2. **`responseSchema`** inside `generationConfig` — extended with all six
   STRING-typed fields; `confidence` (NUMBER) removed; `maxOutputTokens`
   raised from 256 to 512.

3. **`_NULL_METADATA`** — a module-level constant `dict` with all six keys set
   to `None`. Returned from every error/unknown path instead of `None` literals,
   so callers always receive a consistent dict shape regardless of Gemini's
   response quality.

4. **`_clean()` helper** — an inner function inside `call_gemini_vision` that
   normalises Gemini's string fields: returns `None` when the value is Python
   `None`, the JSON literal `"null"`, `"none"`, or an empty string; otherwise
   returns the stripped string. This prevents "null" or "None" strings from
   leaking into form state.

5. **`call_gemini_vision` return type** — changed from `str | None` to `dict`.
   The function now returns a dict with keys `instrument`, `title`, `composer`,
   `time_signature`, `clef`, `tempo`. The `INSTRUMENT_MAP` is still applied to
   `instrument`; confidence gating is still applied to `instrument` only.

### `backend/scores/views.py`

`recognize_instrument_view` — `call_gemini_vision` now returns a dict. The
view unpacks all six keys and returns them directly via `JsonResponse`. The
`confidence` field extraction was removed (confidence is no longer in the
response schema).

### `backend/scores/tests_recognize_instrument.py`

- Updated `test_success_known_instrument`: mock now provides all six fields;
  assertions check `result["instrument"]` and the other five keys.
- Updated `test_unknown_instrument_returns_none`, `test_unmapped_instrument_returns_none`,
  `test_low_confidence_returns_none`: assertions changed to `result["instrument"]`
  and verify all other keys are `None`.
- Added `test_full_metadata_returned`: all six fields populated, asserts each.
- Added `test_partial_fill_some_fields_null`: some fields `null` from Gemini,
  verifies `_clean()` returns `None` for those.
- Added `test_all_null_metadata_instrument_recognised`: instrument found, rest
  absent, verifies they come back as `None`.
- Updated view tests: `test_happy_path_known_instrument` mock returns a full
  dict; asserts all six keys are present.
- Added `test_all_null_metadata_response` view test.
- Updated `test_low_confidence`, `test_unknown_class`, `test_pdf_conversion`
  mocks to return properly shaped dicts.

### `frontend/src/lib/api.ts`

- Added `ScoreMetadata` interface (exported) with six nullable string fields.
- Added `NULL_METADATA` constant (module-private).
- `recognizeInstrument` return type changed from `Promise<{ instrument: string | null }>`
  to `Promise<ScoreMetadata>`. All error/network paths return `NULL_METADATA`.

### `frontend/src/InstrumentRecognizer.tsx`

- Added `onMetadataChange?: (metadata: ScoreMetadata): void` prop.
- After a successful Gemini response, `onMetadataChange` is called with the
  full metadata; `onInstrument` is still called for backward compatibility.
- Summary string logic: builds a list of non-null fields (instrument, title,
  time_signature, clef, tempo — composer excluded) with label: value pairs
  joined by " · ". Prefix changed from "Instrumento identificado:" to
  "Datos identificados:" to trigger the success colour correctly.
- Nothing-found message changed to "No se pudo identificar ningún dato.
  Por favor complétalos manualmente."
- Color check updated from `startsWith("Instrumento")` to `startsWith("Datos")`.

### `frontend/src/ScoreCreatePage.tsx`

`InstrumentRecognizer` now receives `onMetadataChange`:
- Sets `instrument` if non-null.
- Sets `title` only when `title.trim()` is currently empty (AC-103).
- `composer`, `time_signature`, `clef`, `tempo` silently skipped (Q-033/Q-034).

### `frontend/src/ScoreEditPage.tsx`

`InstrumentRecognizer` now receives `onMetadataChange`:
- Sets `values.instrument` if non-null, using functional `setValues` to avoid
  stale closure.
- Sets `values.title` only when `v.title.trim()` is currently empty (AC-103),
  also using functional `setValues`.
- `onInstrument` callback updated to functional form `(v) => ({ ...v, instrument })`.
- `composer`, `time_signature`, `clef`, `tempo` silently skipped (Q-033/Q-034).

---

## Test Results

```
Backend: Ran 127 tests in 124.321s — OK (skipped=1)
Frontend: npx tsc --noEmit — exit 0, no errors
```
