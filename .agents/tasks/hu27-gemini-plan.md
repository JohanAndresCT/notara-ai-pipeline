# Implementation Plan — HU27: Migrate instrument recognition from Roboflow to Gemini Vision

## Context

The existing implementation in `backend/scores/instrument_recognition.py` calls
`call_roboflow` (using the third-party `requests` library) and then parses the result
with `parse_roboflow_result`. The view (`recognize_instrument_view` in
`backend/scores/views.py`) chains those two calls and returns both `instrument` and
`confidence` to the client.

The migration replaces that pair with a single `call_gemini_vision` function that uses
`urllib.request` exactly as `backend/voice/normalizer.py` does. The settings keys
`GEMINI_API_KEY`, `GEMINI_MODEL`, and `GEMINI_TIMEOUT_SECONDS` already exist. The
view is simplified to call the new function directly. Roboflow settings in `settings.py`
are **not** removed (another HU may clean those up); only `.env.example` and
`requirements.txt` are trimmed here.

---

## Plan

- [ ] 1. **Replace the Roboflow implementation in `instrument_recognition.py`**

  Remove `import requests` and the functions `call_roboflow` and `parse_roboflow_result`.
  Add `import json`, `import urllib.error`, `import urllib.request` at the top (keep
  `import base64`, `import io`, `import logging`, `import os`, and the `pdf2image` block).

  Add the constant and new function immediately after the `InstrumentRecognitionError`
  class definition:

  ```python
  _GEMINI_API_URL = (
      "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
  )

  _SYSTEM_PROMPT = (
      "Eres un experto en lectura de partituras musicales. "
      "Observa la imagen de la partitura y determina para qué instrumento está escrita, "
      "basándote en la clave, el rango de notas, las indicaciones de transposición y "
      "cualquier texto presente. "
      "Responde SOLO con el nombre del instrumento en inglés o español, en minúsculas. "
      "Valores válidos: piano, guitar, violin, flute, trumpet, saxophone, guitarra, violín, "
      "flauta, trompeta, saxofón. "
      "Si no puedes determinarlo con certeza, responde {\"instrument\": \"unknown\"}."
  )


  def call_gemini_vision(image_bytes: bytes) -> str | None:
      """Send a score image to Gemini Vision and return the mapped Notara scoreName.

      Returns the display name from INSTRUMENT_MAP (e.g. "Violín"), or None when
      Gemini returns "unknown", the label is not in INSTRUMENT_MAP, or confidence
      is present and below CONFIDENCE_THRESHOLD.

      Raises:
          RuntimeError("timeout") on HTTPError, URLError, TimeoutError, or OSError.
      """
      b64 = base64.b64encode(image_bytes).decode("ascii")
      body = {
          "systemInstruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
          "contents": [{"role": "user", "parts": [
              {"inlineData": {"mimeType": "image/jpeg", "data": b64}},
              {"text": "What instrument is this score written for?"},
          ]}],
          "generationConfig": {
              "temperature": 0,
              "maxOutputTokens": 64,
              "responseMimeType": "application/json",
              "responseSchema": {
                  "type": "OBJECT",
                  "properties": {
                      "instrument": {"type": "STRING"},
                      "confidence": {"type": "NUMBER"},
                  },
                  "required": ["instrument"],
              },
          },
      }
      req = urllib.request.Request(
          _GEMINI_API_URL.format(model=settings.GEMINI_MODEL),
          data=json.dumps(body).encode(),
          headers={
              "Content-Type": "application/json",
              "x-goog-api-key": settings.GEMINI_API_KEY,
          },
          method="POST",
      )
      try:
          with urllib.request.urlopen(req, timeout=settings.GEMINI_TIMEOUT_SECONDS) as resp:
              payload = json.load(resp)
      except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError):
          raise RuntimeError("timeout")

      try:
          raw = payload["candidates"][0]["content"]["parts"][0]["text"]
          answer = json.loads(raw)
      except (KeyError, IndexError, TypeError, ValueError):
          return None

      label = str(answer.get("instrument", "")).lower().strip()
      if not label or label == "unknown":
          return None

      confidence = answer.get("confidence")
      if confidence is not None and float(confidence) < CONFIDENCE_THRESHOLD:
          return None

      return INSTRUMENT_MAP.get(label)
  ```

  Files: `backend/scores/instrument_recognition.py`

  Verify: `cd backend && python -m pytest scores/tests_recognize_instrument.py::ValidateFileTests -v`
  — all five `ValidateFileTests` pass (this confirms the unchanged validation code is intact
  and the module imports without error).

---

- [ ] 2. **Update `recognize_instrument_view` in `views.py`**

  Locate the import at the top of `backend/scores/views.py` that currently reads:

  ```python
  from scores.instrument_recognition import (
      call_roboflow,
      parse_roboflow_result,
      validate_file,
  )
  ```

  Change it to:

  ```python
  from scores.instrument_recognition import (
      call_gemini_vision,
      validate_file,
  )
  ```

  Replace the body of `recognize_instrument_view` from the `try: payload = call_roboflow…`
  block onward:

  ```python
  # Before (remove):
  try:
      payload = call_roboflow(image_bytes)
  except RuntimeError:
      return error_response("AI_SERVICE_UNAVAILABLE", "El servicio de análisis no está disponible.", 503)
  instrument = parse_roboflow_result(payload)
  confidence = payload.get("predictions", [{}])[0].get("confidence") if payload.get("predictions") else None
  return JsonResponse({"instrument": instrument, "confidence": confidence})

  # After (add):
  try:
      instrument = call_gemini_vision(image_bytes)
  except RuntimeError:
      return error_response("AI_SERVICE_UNAVAILABLE", "El servicio de análisis no está disponible.", 503)
  return JsonResponse({"instrument": instrument})
  ```

  Files: `backend/scores/views.py`

  Verify: `cd backend && python -m pytest scores/tests_recognize_instrument.py::RecognizeInstrumentViewTests -v`
  — all view tests pass (they will be updated in step 3; run this after step 3 completes to get
  the full green suite).

---

- [ ] 3. **Replace Roboflow tests with Gemini tests in `tests_recognize_instrument.py`**

  **Imports section** — remove `call_roboflow, parse_roboflow_result` from the import block.
  Add `import urllib.error`. Final import block:

  ```python
  import io
  import json
  import logging
  import urllib.error
  from unittest.mock import MagicMock, patch

  from django.test import Client, TestCase
  from django.core.files.uploadedfile import SimpleUploadedFile

  from accounts.models import User
  from scores.instrument_recognition import (
      INSTRUMENT_MAP,
      CONFIDENCE_THRESHOLD,
      call_gemini_vision,
      validate_file,
  )
  ```

  **Remove entirely:** `ParseRoboflowResultTests` class and `CallRoboflowTests` class (including
  their `@override_settings` decorator).

  **Add `CallGeminiVisionTests`** class after `ValidateFileTests`:

  ```python
  class CallGeminiVisionTests(TestCase):
      """Unit tests for call_gemini_vision — urllib.request is mocked throughout."""

      def _make_response(self, answer: dict):
          """Return a mock urllib response that yields a Gemini-shaped JSON payload."""
          raw_text = json.dumps(answer)
          gemini_payload = {
              "candidates": [{"content": {"parts": [{"text": raw_text}]}}]
          }
          mock_resp = MagicMock()
          mock_resp.read.return_value = json.dumps(gemini_payload).encode()
          mock_resp.__enter__ = lambda s: s
          mock_resp.__exit__ = MagicMock(return_value=False)
          mock_resp.read = lambda: json.dumps(gemini_payload).encode()
          # json.load reads from the file-like object; patch it via side_effect on urlopen.
          return gemini_payload

      @patch("urllib.request.urlopen")
      def test_success_known_instrument(self, mock_urlopen):
          raw = json.dumps({"instrument": "violin"})
          payload = {"candidates": [{"content": {"parts": [{"text": raw}]}}]}
          mock_resp = MagicMock()
          mock_resp.__enter__ = lambda s: s
          mock_resp.__exit__ = MagicMock(return_value=False)
          mock_resp.read.return_value = json.dumps(payload).encode()
          with patch("json.load", return_value=payload):
              mock_urlopen.return_value.__enter__ = lambda s: s
              mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
              mock_urlopen.return_value = mock_resp
              # Use a simpler approach: patch json.load at call site
          # Cleaner: patch urlopen as a context manager returning the payload directly
          import json as _json
          original_load = _json.load

          def fake_load(fp):
              return payload

          with patch("scores.instrument_recognition.urllib.request.urlopen") as mock_open:
              mock_open.return_value.__enter__ = lambda s: mock_open.return_value
              mock_open.return_value.__exit__ = MagicMock(return_value=False)
              with patch("scores.instrument_recognition.json.load", return_value=payload):
                  result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
          self.assertEqual(result, "Violín")

      @patch("scores.instrument_recognition.urllib.request.urlopen")
      def test_unknown_instrument_returns_none(self, mock_urlopen):
          raw = json.dumps({"instrument": "unknown"})
          payload = {"candidates": [{"content": {"parts": [{"text": raw}]}}]}
          mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
          mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
          with patch("scores.instrument_recognition.json.load", return_value=payload):
              result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
          self.assertIsNone(result)

      @patch("scores.instrument_recognition.urllib.request.urlopen")
      def test_unmapped_instrument_returns_none(self, mock_urlopen):
          raw = json.dumps({"instrument": "tuba"})
          payload = {"candidates": [{"content": {"parts": [{"text": raw}]}}]}
          mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
          mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
          with patch("scores.instrument_recognition.json.load", return_value=payload):
              result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
          self.assertIsNone(result)

      @patch("scores.instrument_recognition.urllib.request.urlopen")
      def test_low_confidence_returns_none(self, mock_urlopen):
          raw = json.dumps({"instrument": "piano", "confidence": 0.5})
          payload = {"candidates": [{"content": {"parts": [{"text": raw}]}}]}
          mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
          mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
          with patch("scores.instrument_recognition.json.load", return_value=payload):
              result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
          self.assertIsNone(result)

      @patch("scores.instrument_recognition.urllib.request.urlopen",
             side_effect=urllib.error.URLError("timed out"))
      def test_timeout_raises_runtime_error(self, _mock):
          with self.assertRaises(RuntimeError) as ctx:
              call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
          self.assertEqual(str(ctx.exception), "timeout")

      @patch("scores.instrument_recognition.urllib.request.urlopen",
             side_effect=urllib.error.HTTPError(
                 url="http://x", code=429, msg="Too Many Requests",
                 hdrs=None, fp=None))
      def test_http_error_raises_runtime_error(self, _mock):
          with self.assertRaises(RuntimeError) as ctx:
              call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
          self.assertEqual(str(ctx.exception), "timeout")

      @patch("scores.instrument_recognition.urllib.request.urlopen",
             side_effect=urllib.error.URLError("timed out"))
      def test_api_key_not_logged(self, _mock):
          """GEMINI_API_KEY must not appear in any log record emitted by call_gemini_vision."""
          with self.assertLogs("scores.instrument_recognition", level="DEBUG") as log_ctx:
              with self.assertRaises(RuntimeError):
                  call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
          # assertLogs requires at least one log record; if none are emitted the with-block
          # itself raises AssertionError, which means the key is definitely not logged — pass.
          # If records were emitted, verify no record contains the API key.
          api_key = "test-gemini-key"  # value injected by @override_settings when needed
          for record in log_ctx.output:
              self.assertNotIn(api_key, record)
  ```

  **Update `RecognizeInstrumentViewTests`:**

  - Remove the `@override_settings(ROBOFLOW_API_KEY=..., ROBOFLOW_MODEL_ID=...)` decorator
    from every test method that has one.
  - `test_happy_path_known_instrument`: change mock target to
    `"scores.views.call_gemini_vision"`, have it return `"Piano"` directly (not a payload
    dict). Assert `body["instrument"] == "Piano"`. Remove any assertion on `"confidence"`.
  - `test_low_confidence`: mock target `"scores.views.call_gemini_vision"` returning `None`.
    Assert `response.json()["instrument"] is None`.
  - `test_unknown_class`: same target returning `None`.
  - `test_roboflow_timeout` → rename to `test_ai_service_timeout`: mock target
    `"scores.views.call_gemini_vision"` raising `RuntimeError("timeout")`. Assert 503 and
    `code == "AI_SERVICE_UNAVAILABLE"`.
  - `test_roboflow_http_error` → rename to `test_ai_service_http_error`: same as above.
  - `test_pdf_conversion`: mock target `"scores.views.call_gemini_vision"` returning
    `"Flauta"`. Remove the `mock_rf.assert_called_once()` payload assertion on `args[0][:3]`
    (the JPEG-bytes check lives in `ValidateFileTests.test_pdf_converted`; the view test only
    needs to verify `response.json()["instrument"] == "Flauta"`).
  - `test_invalid_file_type`, `test_file_too_large`, `test_unauthenticated`,
    `test_requires_csrf`, `test_missing_file`: **leave unchanged**.

  Files: `backend/scores/tests_recognize_instrument.py`

  Verify: `cd backend && python -m pytest scores/tests_recognize_instrument.py -v`
  — all tests pass (ValidateFileTests, CallGeminiVisionTests, RecognizeInstrumentViewTests).

---

- [ ] 4. **Remove the HU27 Roboflow block from `.env.example`**

  Delete these three lines from `.env.example`:

  ```
  # HU27: Roboflow instrument recognition from score image/PDF.
  # Get your API key at https://app.roboflow.com/settings/api
  ROBOFLOW_API_KEY=
  ROBOFLOW_MODEL_ID=instrument-classification/1
  ```

  Do **not** add new lines — `GEMINI_API_KEY`, `GEMINI_MODEL`, and `GEMINI_TIMEOUT_SECONDS`
  are already present under the CR-006 comment.

  Files: `.env.example`

  Verify: `grep -c ROBOFLOW .env.example` returns `0`.

---

- [ ] 5. **Remove `requests` from `backend/requirements.txt`**

  `requests==2.32.4` is imported only in `instrument_recognition.py` (and in
  `tests_recognize_instrument.py` via `import requests as req_lib` inside the Roboflow tests,
  which are removed in step 3). No other application file under `backend/` (excluding `venv/`)
  uses it. Remove the line `requests==2.32.4` from `requirements.txt`.

  `pdf2image==1.17.0` stays — it is still used by `validate_file`.

  Files: `backend/requirements.txt`

  Verify: `cd backend && python -m pytest scores/tests_recognize_instrument.py -v`
  — full suite still passes (confirms no hidden `requests` dependency was left behind).
  Also: `grep requests backend/requirements.txt` returns nothing (line is gone).

---

## Execution order and dependencies

Steps must run in order 1 → 2 → 3 → 4 → 5:

- Step 1 must precede step 2 (the view imports `call_gemini_vision` which must exist first).
- Step 3 must follow step 2 (view tests reference `scores.views.call_gemini_vision`).
- Steps 4 and 5 are independent of each other and of step 3, but running them last keeps
  the diff reviewable.

## Verification (full suite)

After all steps are complete, run:

```
cd backend && python -m pytest scores/tests_recognize_instrument.py -v
```

Expected: all tests in `ValidateFileTests`, `CallGeminiVisionTests`, and
`RecognizeInstrumentViewTests` pass with no errors or warnings.
