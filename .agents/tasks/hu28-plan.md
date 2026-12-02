# Implementation Plan — HU28: Extract Score Metadata from a Score Image or PDF

**Story:** US-028 / HU28  
**Constraint:** AC-105 — one Gemini call per upload, never two.  
**Base:** HU27 is fully implemented; `call_gemini_vision` already works in
`backend/scores/instrument_recognition.py` and returns `str | None`.

---

## Q-033 / Q-034 Resolution

Inspection of `ScoreCreatePage.tsx` and `ScoreEditPage.tsx` reveals the following controlled inputs:

| Form page       | State key / path          | Input element             |
|-----------------|---------------------------|---------------------------|
| ScoreCreatePage | `title` (`useState`)      | `<input name="title">`    |
| ScoreCreatePage | `instrument` (`useState`) | `<select name="instrument">` |
| ScoreCreatePage | description               | uncontrolled (FormData only) |
| ScoreCreatePage | `format` (`useState`)     | format picker buttons     |
| ScoreCreatePage | `content` (`useState`)    | `<textarea name="content">` |
| ScoreEditPage   | `values.title`            | `<input id="edit-title">` |
| ScoreEditPage   | `values.instrument`       | `<select id="edit-instrument">` |
| ScoreEditPage   | `values.description`      | `<input id="edit-description">` |
| ScoreEditPage   | `values.format`           | format picker buttons     |
| ScoreEditPage   | `values.content`          | `<textarea id="edit-content">` |

**HU28 metadata field → form field mapping (Q-033 / Q-034):**

| Gemini field     | Form field?                              | Action                                      |
|------------------|------------------------------------------|---------------------------------------------|
| `instrument`     | Yes — `instrument` / `values.instrument` | Pre-fill (already done by HU27; now via dict) |
| `title`          | Yes — `title` / `values.title`           | Pre-fill **only if currently empty**         |
| `composer`       | **No field in either page**              | Skip; logged in implementation artifact     |
| `time_signature` | **No field in either page**              | Skip; logged in implementation artifact     |
| `clef`           | **No field in either page**              | Skip; logged in implementation artifact     |
| `tempo`          | **No field in either page**              | Skip; logged in implementation artifact     |

The only form fields that can receive pre-filled data are `instrument` and
`title`. The other four fields (`composer`, `time_signature`, `clef`, `tempo`)
are still extracted and returned by the backend so they appear in the status
summary string shown by `InstrumentRecognizer`; they are not written to any
form state.

---

## Items

Items 1–3 are backend; items 4–6 are frontend; item 7 creates the artifacts.
Run backend tests from `backend/` with:
```
python manage.py test scores --settings=notara_backend.settings
```
Run frontend type-check from `frontend/` with:
```
pnpm exec tsc --noEmit
```

---

- [ ] 1. Extend `_SYSTEM_PROMPT`, `responseSchema`, and `call_gemini_vision` return type in `instrument_recognition.py`.

  **What to do:**  
  Replace the existing `_SYSTEM_PROMPT` string and the `responseSchema` block
  inside `call_gemini_vision` to request all six fields in one call. Change the
  function's return type from `str | None` to `dict` with keys `instrument`,
  `title`, `composer`, `time_signature`, `clef`, and `tempo` (all `str | None`).
  `INSTRUMENT_MAP` is still applied to the `instrument` field. All other fields
  are returned verbatim from Gemini (stripped strings or `None`).

  **New `_SYSTEM_PROMPT`** (replace the existing constant):
  ```python
  _SYSTEM_PROMPT = (
      "Eres un experto en lectura de partituras musicales. "
      "Analiza la imagen de la partitura y extrae la siguiente información:\n"
      "- instrument: el instrumento para el que está escrita (en inglés o español, "
      "minúsculas). Valores: piano, guitar, violin, flute, trumpet, saxophone, "
      "guitarra, violín, flauta, trompeta, saxofón. Si no puedes determinarlo, "
      "responde null.\n"
      "- title: el título de la obra si aparece en la partitura. Si no aparece, null.\n"
      "- composer: el nombre del compositor si aparece. Si no aparece, null.\n"
      "- time_signature: el compás en formato 'numerador/denominador' (ej. '4/4', "
      "'3/4', '6/8'). Si no puedes leerlo, null.\n"
      "- clef: la clave en español (ej. 'Sol', 'Fa', 'Do'). Si no puedes leerla, null.\n"
      "- tempo: la indicación de tempo tal como aparece (ej. 'Allegro', '♩=120', "
      "'Andante'). Si no aparece, null.\n"
      "Responde SOLO con el JSON pedido. Para cualquier campo no determinable "
      "con certeza, usa null."
  )
  ```

  **New `responseSchema`** (replace the existing dict inside `generationConfig`):
  ```python
  "responseSchema": {
      "type": "OBJECT",
      "properties": {
          "instrument":     {"type": "STRING"},
          "title":          {"type": "STRING"},
          "composer":       {"type": "STRING"},
          "time_signature": {"type": "STRING"},
          "clef":           {"type": "STRING"},
          "tempo":          {"type": "STRING"},
      },
      "required": ["instrument"],
  },
  ```

  **New `generationConfig.maxOutputTokens`:** increase from 256 to 512 to
  accommodate the larger response.

  **New return logic** (replace the section from `label = …` to the final
  `return INSTRUMENT_MAP.get(label)` line):
  ```python
  label = str(answer.get("instrument") or "").lower().strip()
  mapped_instrument: str | None = None
  if label and label != "null" and label != "unknown":
      confidence = answer.get("confidence")
      if confidence is None or float(confidence) >= CONFIDENCE_THRESHOLD:
          mapped_instrument = INSTRUMENT_MAP.get(label)

  def _clean(val: object) -> str | None:
      if val is None or str(val).strip().lower() in ("null", "none", ""):
          return None
      return str(val).strip()

  return {
      "instrument":     mapped_instrument,
      "title":          _clean(answer.get("title")),
      "composer":       _clean(answer.get("composer")),
      "time_signature": _clean(answer.get("time_signature")),
      "clef":           _clean(answer.get("clef")),
      "tempo":          _clean(answer.get("tempo")),
  }
  ```

  Also update the error-path `return None` lines (the two `return None` returns
  that happen on bad payload or unknown/low-confidence instrument). Both must
  now return the full null dict:
  ```python
  _NULL_METADATA: dict = {
      "instrument": None, "title": None, "composer": None,
      "time_signature": None, "clef": None, "tempo": None,
  }
  ```
  Define `_NULL_METADATA` as a module-level constant just above `call_gemini_vision`
  and use it everywhere a `None` was previously returned.

  **Update the function signature and docstring** to reflect the new return type:
  ```python
  def call_gemini_vision(image_bytes: bytes) -> dict:
  ```

  **Files:** `backend/scores/instrument_recognition.py`

  **Verify:** `python manage.py test scores.tests_recognize_instrument --settings=notara_backend.settings` — existing tests that check `result == "Violín"` will fail (now it's `result["instrument"] == "Violín"`); that is expected and will be fixed in item 3.

---

- [ ] 2. Update `recognize_instrument_view` in `views.py` to return the full metadata dict.

  **What to do:**  
  The view currently does `instrument = call_gemini_vision(image_bytes)` and
  returns `JsonResponse({"instrument": instrument})`. Change it to unpack the
  returned dict and return all six keys.

  **New view body** (replace from `try: instrument = …` to `return JsonResponse({"instrument": instrument})`):
  ```python
  try:
      metadata = call_gemini_vision(image_bytes)
  except RuntimeError:
      return error_response("AI_SERVICE_UNAVAILABLE", "El servicio de análisis no está disponible.", 503)
  return JsonResponse({
      "instrument":     metadata["instrument"],
      "title":          metadata["title"],
      "composer":       metadata["composer"],
      "time_signature": metadata["time_signature"],
      "clef":           metadata["clef"],
      "tempo":          metadata["tempo"],
  })
  ```

  No other views are touched. The endpoint URL and HTTP method stay the same.

  **Files:** `backend/scores/views.py`

  **Verify:** `python manage.py check --settings=notara_backend.settings` passes (no import or syntax errors).

---

- [ ] 3. Extend `tests_recognize_instrument.py` to cover the new dict return shape.

  **What to do:**  
  Update every existing `CallGeminiVisionTests` test that asserts on the old
  `str` return value and add new test cases. Update `RecognizeInstrumentViewTests`
  happy path to assert the extended response keys.

  **Changes to `CallGeminiVisionTests`:**

  - `test_success_known_instrument`: change assertion from
    `self.assertEqual(result, "Violín")` to
    `self.assertEqual(result["instrument"], "Violín")`.

  - `test_unknown_instrument_returns_none`: change assertion from
    `self.assertIsNone(result)` to
    `self.assertIsNone(result["instrument"])`. Also assert the other keys exist
    and are `None`:
    ```python
    for key in ("title", "composer", "time_signature", "clef", "tempo"):
        self.assertIsNone(result[key])
    ```

  - `test_unmapped_instrument_returns_none`: same change as above.

  - `test_low_confidence_returns_none`: same change as above.

  - `test_timeout_raises_runtime_error` and `test_http_error_raises_runtime_error`
    and `test_api_key_not_logged`: no change needed (they test exceptions, not
    return values).

  **New test cases to add inside `CallGeminiVisionTests`:**

  ```python
  @patch("scores.instrument_recognition.urllib.request.urlopen")
  def test_full_metadata_returned(self, mock_urlopen):
      """All six fields populated by Gemini are returned in the dict."""
      payload = self._gemini_payload({
          "instrument": "piano",
          "title": "Für Elise",
          "composer": "Beethoven",
          "time_signature": "3/8",
          "clef": "Sol",
          "tempo": "Poco moto",
      })
      mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
      mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
      with patch("scores.instrument_recognition.json.load", return_value=payload):
          result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
      self.assertEqual(result["instrument"], "Piano")
      self.assertEqual(result["title"], "Für Elise")
      self.assertEqual(result["composer"], "Beethoven")
      self.assertEqual(result["time_signature"], "3/8")
      self.assertEqual(result["clef"], "Sol")
      self.assertEqual(result["tempo"], "Poco moto")

  @patch("scores.instrument_recognition.urllib.request.urlopen")
  def test_partial_fill_some_fields_null(self, mock_urlopen):
      """Fields absent from Gemini response come back as None; others are populated."""
      payload = self._gemini_payload({
          "instrument": "guitar",
          "title": "Romance Anónimo",
          "composer": None,
          "time_signature": "3/4",
          "clef": None,
          "tempo": None,
      })
      mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
      mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
      with patch("scores.instrument_recognition.json.load", return_value=payload):
          result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
      self.assertEqual(result["instrument"], "Guitarra")
      self.assertEqual(result["title"], "Romance Anónimo")
      self.assertIsNone(result["composer"])
      self.assertEqual(result["time_signature"], "3/4")
      self.assertIsNone(result["clef"])
      self.assertIsNone(result["tempo"])

  @patch("scores.instrument_recognition.urllib.request.urlopen")
  def test_all_null_metadata_instrument_recognised(self, mock_urlopen):
      """Instrument recognised but all other fields null — partial fill AC-104."""
      payload = self._gemini_payload({"instrument": "flute"})
      mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
      mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
      with patch("scores.instrument_recognition.json.load", return_value=payload):
          result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
      self.assertEqual(result["instrument"], "Flauta")
      for key in ("title", "composer", "time_signature", "clef", "tempo"):
          self.assertIsNone(result[key])
  ```

  **Changes to `RecognizeInstrumentViewTests.test_happy_path_known_instrument`:**

  Extend the assertion to also check the new keys are present in the response:
  ```python
  def test_happy_path_known_instrument(self):
      data = _real_jpeg_bytes()
      full_dict = {
          "instrument": "Piano", "title": "Für Elise", "composer": "Beethoven",
          "time_signature": "3/8", "clef": "Sol", "tempo": "Poco moto",
      }
      with patch("scores.views.call_gemini_vision", return_value=full_dict):
          response = self._post_file(data)
      self.assertEqual(response.status_code, 200)
      body = response.json()
      self.assertEqual(body["instrument"], "Piano")
      self.assertEqual(body["title"], "Für Elise")
      self.assertEqual(body["time_signature"], "3/8")
      self.assertIn("composer", body)
      self.assertIn("clef", body)
      self.assertIn("tempo", body)
  ```

  Also add one new view test for the all-null metadata case:
  ```python
  def test_all_null_metadata_response(self):
      data = _real_jpeg_bytes()
      null_dict = {
          "instrument": None, "title": None, "composer": None,
          "time_signature": None, "clef": None, "tempo": None,
      }
      with patch("scores.views.call_gemini_vision", return_value=null_dict):
          response = self._post_file(data)
      self.assertEqual(response.status_code, 200)
      body = response.json()
      self.assertIsNone(body["instrument"])
      self.assertIsNone(body["title"])
  ```

  Also fix the `test_low_confidence`, `test_unknown_class`, `test_pdf_conversion`,
  and `test_low_confidence` view tests whose `return_value` for
  `call_gemini_vision` is currently `None` or a plain string — change each to
  return a dict:
  - `return_value=None` → `return_value={"instrument": None, "title": None, "composer": None, "time_signature": None, "clef": None, "tempo": None}`
  - `return_value="Piano"` → `return_value={"instrument": "Piano", "title": None, "composer": None, "time_signature": None, "clef": None, "tempo": None}`
  - `return_value="Flauta"` → same pattern with `"instrument": "Flauta"`

  **Files:** `backend/scores/tests_recognize_instrument.py`

  **Verify:** `python manage.py test scores.tests_recognize_instrument --settings=notara_backend.settings` — all tests pass with zero errors.

---

- [ ] 4. Add `ScoreMetadata` interface and update `recognizeInstrument` return type in `api.ts`.

  **What to do:**  
  Replace the existing `recognizeInstrument` function (the HU27 version that
  returns `Promise<{ instrument: string | null }>`) with a version that returns
  `Promise<ScoreMetadata>`. Add the `ScoreMetadata` interface export immediately
  before the function.

  **New interface** (add after the `// HU27` comment and before the function):
  ```typescript
  export interface ScoreMetadata {
    instrument: string | null;
    title: string | null;
    composer: string | null;
    time_signature: string | null;
    clef: string | null;
    tempo: string | null;
  }
  ```

  **New null constant** (use in error paths instead of object literals):
  ```typescript
  const NULL_METADATA: ScoreMetadata = {
    instrument: null, title: null, composer: null,
    time_signature: null, clef: null, tempo: null,
  };
  ```

  **Updated function signature and body** — keep the same fetch logic but
  change the return type annotation and the payload cast:
  ```typescript
  export async function recognizeInstrument(file: File): Promise<ScoreMetadata> {
    let csrfToken: string;
    try {
      csrfToken = await getCsrfToken();
    } catch {
      return NULL_METADATA;
    }
    const body = new FormData();
    body.append("file", file);
    let response: Response;
    try {
      response = await fetch("/api/v1/scores/recognize-instrument/", {
        method: "POST",
        credentials: "include",
        headers: { "X-CSRFToken": csrfToken },
        body,
      });
    } catch {
      return NULL_METADATA;
    }
    if (!response.ok) return NULL_METADATA;
    const payload = (await response.json().catch(() => ({}))) as Partial<ScoreMetadata>;
    return {
      instrument:     payload.instrument     ?? null,
      title:          payload.title          ?? null,
      composer:       payload.composer       ?? null,
      time_signature: payload.time_signature ?? null,
      clef:           payload.clef           ?? null,
      tempo:          payload.tempo          ?? null,
    };
  }
  ```

  **Files:** `frontend/src/lib/api.ts`

  **Verify:** `cd frontend && pnpm exec tsc --noEmit` — no TypeScript errors.

---

- [ ] 5. Update `InstrumentRecognizer.tsx` to accept `onMetadataChange` and show a metadata summary.

  **What to do:**  
  Add an `onMetadataChange` callback prop. After a successful call, invoke both
  `onInstrument` (kept for backward compatibility so callers that only use
  `onInstrument` need no change) and `onMetadataChange`. Build a summary string
  from the non-null fields to replace or extend the current status message.

  **Updated `Props` type:**
  ```tsx
  import { recognizeInstrument, type ScoreMetadata } from "./lib/api";

  type Props = {
    onInstrument: (instrument: string) => void;
    onMetadataChange?: (metadata: ScoreMetadata) => void;
    onLoadingChange?: (loading: boolean) => void;
    disabled?: boolean;
  };
  ```

  **Updated success branch** inside `handleChange` (replace from
  `const { instrument } = await recognizeInstrument(file);` to the closing
  `else { setStatusMsg(…) }`):
  ```tsx
  const metadata = await recognizeInstrument(file);

  // Build the summary string from non-null fields (AC-104: skip null fields).
  const FIELD_LABELS: [keyof ScoreMetadata, string][] = [
    ["instrument",     "Instrumento"],
    ["title",          "Título"],
    ["time_signature", "Compás"],
    ["clef",           "Clave"],
    ["tempo",          "Tempo"],
    // composer is intentionally omitted from the summary (no form field)
  ];
  const parts = FIELD_LABELS
    .filter(([key]) => metadata[key] !== null)
    .map(([key, label]) => `${label}: ${metadata[key]}`);

  if (parts.length > 0) {
    onMetadataChange?.(metadata);
    if (metadata.instrument !== null) {
      onInstrument(metadata.instrument);
    }
    setStatusMsg("Datos identificados: " + parts.join(" · "));
  } else {
    setStatusMsg("No se pudo identificar ningún dato. Por favor complétalos manualmente.");
  }
  ```

  The error branch (network/service unavailable) stays the same, only the
  message text changes to match AC-106:
  ```tsx
  catch {
    setStatusMsg("El análisis no está disponible en este momento. Completa los campos manualmente.");
  }
  ```

  Also update the success/failure color logic in the JSX: the current check is
  `statusMsg.startsWith("Instrumento")` — change it to
  `statusMsg.startsWith("Datos")` to match the new message prefix.

  **Files:** `frontend/src/InstrumentRecognizer.tsx`

  **Verify:** `cd frontend && pnpm exec tsc --noEmit` — no errors. Visually, uploading a score image should produce a status line like "Datos identificados: Instrumento: Piano · Compás: 4/4".

---

- [ ] 6. Update `ScoreCreatePage.tsx` and `ScoreEditPage.tsx` to apply `onMetadataChange`.

  **What to do:**  
  Pass an `onMetadataChange` callback to `InstrumentRecognizer` in both pages.
  The callback applies `instrument` unconditionally (preserving HU27 behavior)
  and `title` only when the title field is currently empty (AC per prompt: never
  overwrite non-empty title). The other four metadata fields have no form fields
  and are silently ignored (Q-034 documented above).

  **ScoreCreatePage.tsx — `InstrumentRecognizer` JSX update:**

  Current:
  ```tsx
  <InstrumentRecognizer
    onInstrument={(detected) => {
      setInstrument(detected);
    }}
    onLoadingChange={setRecognizing}
    disabled={isPublishing}
  />
  ```

  Replace with:
  ```tsx
  <InstrumentRecognizer
    onInstrument={(detected) => setInstrument(detected)}
    onMetadataChange={(meta) => {
      if (meta.instrument !== null) setInstrument(meta.instrument);
      // Apply title only when the field is currently empty (AC-103, do not overwrite user input).
      if (meta.title !== null && !title.trim()) setTitle(meta.title);
      // composer, time_signature, clef, tempo: no form fields — skipped (Q-033/Q-034).
    }}
    onLoadingChange={setRecognizing}
    disabled={isPublishing}
  />
  ```

  **ScoreEditPage.tsx — `InstrumentRecognizer` JSX update:**

  Current:
  ```tsx
  <InstrumentRecognizer
    onInstrument={(instrument) => setValues({ ...values, instrument })}
    onLoadingChange={setRecognizing}
    disabled={saving}
  />
  ```

  Replace with:
  ```tsx
  <InstrumentRecognizer
    onInstrument={(instrument) => setValues((v) => ({ ...v, instrument }))}
    onMetadataChange={(meta) => {
      setValues((v) => ({
        ...v,
        ...(meta.instrument !== null ? { instrument: meta.instrument } : {}),
        // Apply title only when the field is currently empty (AC-103).
        ...(meta.title !== null && !v.title.trim() ? { title: meta.title } : {}),
        // composer, time_signature, clef, tempo: no form fields — skipped (Q-033/Q-034).
      }));
    }}
    onLoadingChange={setRecognizing}
    disabled={saving}
  />
  ```

  Note: use the functional form of `setValues` (`(v) => …`) in ScoreEditPage
  to avoid stale closure on `values` — the existing `onInstrument` callback
  should be updated to functional form at the same time.

  **Files:** `frontend/src/ScoreCreatePage.tsx`, `frontend/src/ScoreEditPage.tsx`

  **Verify:** `cd frontend && pnpm exec tsc --noEmit` — zero errors. Confirm the build passes with `pnpm build`.

---

- [ ] 7. Create the implementation and validation artifacts.

  **What to do:**  
  Create two markdown files under `artifacts/06_implementation/`. If the
  directory does not exist, create it.

  **File A: `artifacts/06_implementation/US-028_METADATA_EXTRACTION_IMPLEMENTATION.md`**

  Content must include:
  - Story reference (US-028 / HU28), date, status (`READY_FOR_REVIEW` or
    `READY_WITH_REVIEW_GATES`).
  - Q-033 answer: `composer` has no form field in `ScoreCreatePage` or
    `ScoreEditPage`; it is extracted by Gemini and included in the summary
    string but not written to any form input.
  - Q-034 answer: `time_signature`, `clef`, and `tempo` have no form fields
    in either page; they are extracted by Gemini and appear in the summary
    string shown by `InstrumentRecognizer` but are not written to any form
    input. No new fields were added (Section 6 boundary of P06.X).
  - AC-105 confirmation: a single call to `call_gemini_vision` returns all
    six fields; `recognize_instrument_view` performs one Gemini call per upload.
  - Description of every file changed and what changed in it.
  - The `_NULL_METADATA` module-level constant and the `_clean()` helper
    rationale (why they exist).

  **File B: `artifacts/06_implementation/US-028_METADATA_EXTRACTION_VALIDATION.md`**

  Content must include:
  - AC-103 through AC-108 validation table: for each criterion, the test or
    manual check that confirms it.
  - Backend test commands and expected outcomes.
  - Frontend type-check command and expected outcome.
  - Instructions for a manual smoke test: upload a score image on
    `/scores/new`, verify the status message appears, verify title pre-fill
    works when the field is empty and does not overwrite when it is not.

  **Files:** `artifacts/06_implementation/US-028_METADATA_EXTRACTION_IMPLEMENTATION.md`,
  `artifacts/06_implementation/US-028_METADATA_EXTRACTION_VALIDATION.md`

  **Verify:** Both files exist and are readable. Run
  `python manage.py test scores --settings=notara_backend.settings` one final
  time and confirm all tests pass. Run `cd frontend && pnpm exec tsc --noEmit`
  and confirm zero errors.

---

## Dependency order

```
Item 1 (instrument_recognition.py — new return type)
  └── Item 2 (views.py — consume new return type)        [depends on 1]
       └── Item 3 (tests — updated assertions)            [depends on 1 and 2]

Item 4 (api.ts — ScoreMetadata interface)
  └── Item 5 (InstrumentRecognizer — onMetadataChange)   [depends on 4]
       └── Item 6 (ScoreCreatePage, ScoreEditPage)        [depends on 5]

Item 7 (artifacts)                                        [depends on 1–6 complete]
```

Items 1–3 (backend) and items 4–6 (frontend) are independent of each other
and can proceed in either order, but item 7 must come last.
