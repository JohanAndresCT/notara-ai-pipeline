# HU28 — Score Metadata Extraction via Gemini Vision

HU28 extends the HU27 instrument-recognition endpoint so that one Gemini Vision call returns six metadata fields (instrument, title, composer, time_signature, clef, tempo). `call_gemini_vision` was rewritten to return a dict instead of a bare string, the view passes that dict straight through as a JSON response, the TypeScript `recognizeInstrument` helper adopts a `ScoreMetadata` interface, and `InstrumentRecognizer` calls a new `onMetadataChange` callback. Both `ScoreCreatePage` and `ScoreEditPage` apply the two form-mappable fields (instrument, title) with a guard that prevents overwriting a non-empty title.

**Watch for:** The spec references a test named `test_all_metadata_null`; the actual test is named `test_all_null_metadata_instrument_recognised`. Behavior is correct; name does not match the spec.

**Verdict**: APPROVED

---

## High-level view

A single `call_gemini_vision` invocation runs in `recognize_instrument_view` and its result is serialised directly — no second HTTP call anywhere. The parse-error fallback returns the module-level `_NULL_METADATA` constant, so the function's return type is `dict` on every code path, including failure.

The endpoint response always carries all six keys. The TypeScript helper reconstructs an explicit `ScoreMetadata` object from the payload using `?? null` per key, so stray or absent keys cannot propagate into form state.

Q-033 and Q-034 are resolved in the implementation artifact: only `instrument` and `title` have form fields; the other four fields are shown in the summary string and silently discarded. `ScoreEditPage` uses a functional `setValues` setter to avoid stale closure state when applying metadata.

The 127-test backend suite passes (1 skip). TypeScript compiles clean.

---

<details>
<summary>Issues (1)</summary>

1. **Test name mismatch** — The spec (Section 8, step 8) names the test `test_all_metadata_null`; the implemented test is `test_all_null_metadata_instrument_recognised`. Rename it or document the deviation in the implementation artifact.

</details>

---

<details>
<summary>Details</summary>

### AC-105: single Gemini call per upload — confirmed

`recognize_instrument_view` calls `call_gemini_vision` exactly once. No code path in the view or in `call_gemini_vision` issues a second request. The view test patches `scores.views.call_gemini_vision` with a full dict and asserts all six response keys, confirming the view does not supplement the result with any further call.

### `call_gemini_vision` dict return on all paths — confirmed

Three return points:
- Parse failure: `return _NULL_METADATA` — a module-level dict.
- Normal path: an explicit dict literal with all six keys.
- Error paths (HTTPError, URLError, TimeoutError, OSError): `raise RuntimeError("timeout")`, caught by the view — not a return, so there is no path that returns `None` or a string.

### Title non-overwrite guard — confirmed

`ScoreCreatePage` guards with `if (meta.title !== null && !title.trim())`. `ScoreEditPage` uses a functional setter:
```tsx
...(meta.title !== null && !v.title.trim() ? { title: meta.title } : {})
```
The functional form reads `v.title` from the latest state snapshot rather than a captured closure value, so a race between user typing and the async Gemini response cannot overwrite content the user entered after selecting the file.

### New tests: partial fill and all-null — confirmed with naming note

`test_partial_fill_some_fields_null` supplies instrument, title, and time_signature as non-null; composer, clef, tempo as `null`. Asserts each of the six keys individually.

`test_all_null_metadata_instrument_recognised` supplies only `{"instrument": "flute"}` and asserts `result["instrument"] == "Flauta"` with all five other keys `None`. This covers the behavior the spec calls `test_all_metadata_null`, but under a different name — a minor spec deviation.

</details>

---

<details>
<summary>File map</summary>

| File | Change |
|------|--------|
| `backend/scores/instrument_recognition.py` | New `_SYSTEM_PROMPT`; `responseSchema` extended; `_NULL_METADATA` constant; `_clean()` helper; `call_gemini_vision` returns `dict` |
| `backend/scores/views.py` | `recognize_instrument_view` returns all six metadata keys |
| `backend/scores/tests_recognize_instrument.py` | Existing tests updated to dict shape; three new unit tests; two new view tests |
| `frontend/src/lib/api.ts` | `ScoreMetadata` interface and `NULL_METADATA` constant; `recognizeInstrument` returns `Promise<ScoreMetadata>` |
| `frontend/src/InstrumentRecognizer.tsx` | `onMetadataChange` prop; updated summary string and nothing-found message |
| `frontend/src/ScoreCreatePage.tsx` | `onMetadataChange` handler applies instrument and conditionally title |
| `frontend/src/ScoreEditPage.tsx` | `onMetadataChange` handler with functional setter; applies instrument and conditionally title |

</details>
