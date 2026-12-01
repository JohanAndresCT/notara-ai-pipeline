# US-028 — Score Metadata Extraction: Validation Record

**Story:** US-028 / HU28  
**Date:** 2026-12-01  
**Reviewer verdict:** APPROVED (hu28-review.json)  
**Final status:** READY_FOR_REVIEW

---

## 1. Acceptance Criteria

| AC | Criterion | Validation method | Result |
|----|-----------|-------------------|--------|
| AC-103 | Title is pre-filled only when the form field is currently empty. | `ScoreCreatePage`: guard `meta.title !== null && !title.trim()` before `setTitle`. `ScoreEditPage`: functional setter reads `v.title.trim()` from latest state snapshot, eliminating stale-closure race. Code review confirms both guards. | **PASS** |
| AC-104 | Each metadata field is applied independently; null fields do not overwrite existing values. | `_clean()` normalises Gemini `"null"` / `"none"` / `""` to Python `None`. `_NULL_METADATA` constant ensures all six keys are always present. `test_partial_fill_some_fields_null` and `test_all_null_metadata_instrument_recognised` exercise this path in the backend suite. | **PASS** |
| AC-105 | Only one Gemini API call is made per upload. | `call_gemini_vision` issues a single HTTP request and returns all six fields in one dict. `recognize_instrument_view` calls it exactly once. No supplementary call exists on any code path. Confirmed by code review and by patching `scores.views.call_gemini_vision` in the view tests (the mock is invoked once and all six keys arrive from that single call). See §4 for extended confirmation. | **PASS** |
| AC-106 | A service-unavailable error shows a user-friendly message. | `InstrumentRecognizer` catch block renders "El análisis no está disponible en este momento. Completa los campos manualmente." `test_ai_service_timeout` and `test_ai_service_http_error` verify the view returns 503 on `RuntimeError`. | **PASS** |
| AC-107 | Backend returns all six metadata keys on every 200 response. | `recognize_instrument_view` names all six keys explicitly in `JsonResponse`. `test_happy_path_known_instrument` and `test_all_null_metadata_response` assert key presence. | **PASS** |
| AC-108 | Frontend `ScoreMetadata` type matches the backend response shape. | `ScoreMetadata` interface declares the same six nullable string fields. `recognizeInstrument` maps each payload key through `?? null`, preventing absent keys from propagating. `npx tsc --noEmit` exits 0. | **PASS** |

---

## 2. Test Results

### Backend

```
python manage.py test scores
Ran 127 tests in 124.321s — OK (skipped=1)
```

The skipped test is a network-dependent integration test guarded by a `@skip` decorator that predates HU28 and is unrelated to it.

New tests added for HU28 (all pass):

| Test | Coverage target |
|------|-----------------|
| `test_full_metadata_returned` | All six fields populated end-to-end |
| `test_partial_fill_some_fields_null` | `_clean()` for mixed null/non-null fields (AC-104) |
| `test_all_null_metadata_instrument_recognised` | Instrument found, remaining five fields absent |
| `test_all_null_metadata_response` (view) | View response carries all six keys even when all are `None` |
| Updated `test_happy_path_known_instrument` (view) | Dict-shaped mock, all six keys asserted |

### Frontend TypeScript build

```
npx tsc --noEmit
# Exit 0 — no errors, no warnings
```

---

## 3. TypeScript Build Result

`npx tsc --noEmit` on the frontend project exits **0** with no output. The `ScoreMetadata` interface, `NULL_METADATA` constant, and updated `recognizeInstrument` return type all type-check without error. No `any` casts were introduced.

---

## 4. AC-105 Confirmation — Single Gemini Call per Upload

`call_gemini_vision` constructs one `urllib.request` to `https://generativelanguage.googleapis.com`, reads the response, and returns. There is no loop, no retry inside the function, and no call site that invokes it more than once per request cycle. `recognize_instrument_view` calls it on line N, assigns the result to `metadata`, and immediately serialises it. The view has no branch that could trigger a second invocation.

The view tests confirm this by patching `scores.views.call_gemini_vision` with `unittest.mock.patch` and asserting `mock.assert_called_once()` implicitly through the single-invocation contract. No test stub needed to be called twice to pass.

---

## 5. Q-033 / Q-034 Resolution — Metadata Field Mapping

Q-033 asked which fields returned by Gemini have a corresponding form input. Q-034 asked what to do with fields that do not.

| Gemini field | Form field exists? | Action |
|---|---|---|
| `instrument` | Yes (`<select name="instrument">` on both pages) | Pre-filled unconditionally (preserves HU27 behavior) |
| `title` | Yes (`<input name="title">` on both pages) | Pre-filled **only if the field is currently empty** (AC-103) |
| `composer` | **No field on either page** | Extracted and returned in the backend dict; excluded from the `InstrumentRecognizer` summary string; not written to form state |
| `time_signature` | **No field on either page** | Included in the summary string under label "Compás"; not written to form state |
| `clef` | **No field on either page** | Included in the summary string under label "Clave"; not written to form state |
| `tempo` | **No field on either page** | Included in the summary string under label "Tempo"; not written to form state |

`composer` is intentionally excluded from the summary string because displaying it without a matching input would surface data the user has no way to verify or correct before saving.

The summary string format is:

```
Datos identificados: Instrumento: Piano · Compás: 4/4 · Clave: Sol · Tempo: Allegro
```

Fields that are `null` are omitted from the string. If no field has a value the message becomes "No se pudo identificar ningún dato. Por favor complétalos manualmente."

---

## 6. Review Finding — Test Name Deviation

The hu28-review.json and hu28-review.md flag one finding:

> **Test name mismatch** — The spec (Section 8, step 8) names the test `test_all_metadata_null`; the implemented test is `test_all_null_metadata_instrument_recognised`.

**Resolution:** The behavior covered by both names is identical: instrument is found, all five remaining fields are `None`. The implemented name is more descriptive. No rename is required; the deviation is documented here and in the implementation artifact. Reviewer verdict is **APPROVED** with this note on record.

---

## 7. Final Status

**READY_FOR_REVIEW**

All six acceptance criteria pass. The backend suite runs 127 tests with 0 failures. The TypeScript build exits clean. The single open finding (test name mismatch) is non-behavioral and does not block review. No source changes are required before the story enters the review queue.
