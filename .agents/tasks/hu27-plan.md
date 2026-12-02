# Implementation Plan — HU27: Instrument recognition from score image or PDF

Each item leaves the codebase in a buildable state. Items 1–6 are backend; items 7–8 are frontend. Run all tests from `backend/` with `python manage.py test scores --settings=notara_backend.settings` and `DJANGO_DB_ENGINE=sqlite`.

---

- [ ] 1. Add `requests` and `pdf2image` to backend dependencies.

  `requests` is the HTTP library used to call the Roboflow API (the same pattern used by the existing `urllib.request` calls in `voice/normalizer.py`; `requests` is simpler for multipart POST). `pdf2image` converts a PDF's first page to a PIL Image before sending it to Roboflow.

  File: `backend/requirements.txt`

  Append these two lines after the existing entries:
  ```
  requests==2.32.3
  pdf2image==1.17.0
  ```

  Verify: `pip install -r backend/requirements.txt` completes without errors; `python -c "import requests, pdf2image"` exits cleanly.

---

- [ ] 2. Add `ROBOFLOW_API_KEY` and `ROBOFLOW_MODEL_ID` to the env example and to Django settings.

  The env example documents every credential required to run the project. Django settings reads both values from the environment with safe defaults so the backend starts even when Roboflow is not configured (the view returns a `503` in that case, same pattern as the STT adapter).

  File: `.env.example`

  Append at the end (after the last TUTOR block):
  ```
  # HU27: Instrument recognition from score image/PDF (Roboflow).
  # Create a free workspace at https://roboflow.com, train or import a model,
  # then copy the API key and model ID (workspace/project/version, e.g. "myws/instruments/1").
  ROBOFLOW_API_KEY=
  ROBOFLOW_MODEL_ID=
  ROBOFLOW_TIMEOUT_SECONDS=15
  ```

  File: `backend/notara_backend/settings.py`

  Append at the end of the file (after the `REST_FRAMEWORK` block):
  ```python
  # HU27: Roboflow instrument recognition.
  ROBOFLOW_API_KEY = os.getenv("ROBOFLOW_API_KEY", "").strip()
  ROBOFLOW_MODEL_ID = os.getenv("ROBOFLOW_MODEL_ID", "").strip()
  ROBOFLOW_TIMEOUT_SECONDS = int(os.getenv("ROBOFLOW_TIMEOUT_SECONDS", "15"))
  ```

  Verify: `python manage.py check --settings=notara_backend.settings` with `DJANGO_DB_ENGINE=sqlite` passes with no errors.

---

- [ ] 3. Create `backend/scores/instrument_recognition.py` — Roboflow call, file validation, PDF conversion, and instrument mapping.

  This module mirrors the structure of `voice/normalizer.py`: one class with one public method, one `Error` subclass, reads credentials from `django.conf.settings`, uses a 15-second timeout, and never raises anything other than `InstrumentRecognitionError` to the caller. It is the only place that knows about the Roboflow API shape.

  File: `backend/scores/instrument_recognition.py` (new)

  ```python
  """HU27 — Identify the instrument in a score image or PDF via Roboflow (DEC-XXX).

  Supported input: JPEG, PNG, GIF, WEBP (image/*) and PDF (application/pdf).
  For PDFs, only the first page is sent to the model.
  Returns one of the six scoreName strings from INSTRUMENTS catalogue:
      Piano, Guitarra, Violín, Flauta, Trompeta, Saxofón
  or raises InstrumentRecognitionError when the model cannot be reached or the
  confidence is below the threshold.
  """

  import io
  import logging

  import requests
  from django.conf import settings
  from PIL import Image

  logger = logging.getLogger(__name__)

  # Magic bytes for allowed image formats.
  _MAGIC: list[tuple[bytes, str]] = [
      (b"\xff\xd8\xff", "image/jpeg"),
      (b"\x89PNG\r\n\x1a\n", "image/png"),
      (b"GIF87a", "image/gif"),
      (b"GIF89a", "image/gif"),
      (b"RIFF", "image/webp"),   # checked together with bytes[8:12] == b"WEBP" below
      (b"%PDF", "application/pdf"),
  ]

  # Maps Roboflow class label (lowercase) → scoreName stored in Score.instrument.
  # Extend this dict when the model's class names are known; add aliases freely.
  LABEL_TO_SCORE_NAME: dict[str, str] = {
      "piano": "Piano",
      "guitar": "Guitarra",
      "guitarra": "Guitarra",
      "violin": "Violín",
      "violín": "Violín",
      "flute": "Flauta",
      "flauta": "Flauta",
      "trumpet": "Trompeta",
      "trompeta": "Trompeta",
      "saxophone": "Saxofón",
      "saxofón": "Saxofón",
      "sax": "Saxofón",
  }

  CONFIDENCE_THRESHOLD = 0.40  # predictions below this are treated as "not found"

  ROBOFLOW_INFER_URL = (
      "https://detect.roboflow.com/{model_id}"
      "?api_key={api_key}&confidence={conf}&overlap=30"
  )


  class InstrumentRecognitionError(Exception):
      """Raised when recognition cannot produce a usable result."""
      def __init__(self, code: str, message: str, status: int = 503) -> None:
          super().__init__(message)
          self.code = code
          self.status = status


  def _sniff_mime(header: bytes) -> str | None:
      """Return the MIME type from the first 12 bytes, or None if unsupported."""
      for magic, mime in _MAGIC:
          if header.startswith(magic):
              if mime == "image/webp" and header[8:12] != b"WEBP":
                  continue
              return mime
      return None


  def _pdf_to_jpeg_bytes(raw: bytes) -> bytes:
      """Convert the first page of a PDF to JPEG bytes using pdf2image."""
      try:
          from pdf2image import convert_from_bytes  # lazy import; pdf2image is optional
          pages = convert_from_bytes(raw, first_page=1, last_page=1, dpi=150, fmt="jpeg")
      except Exception as exc:
          raise InstrumentRecognitionError(
              "PDF_CONVERSION_FAILED",
              "No se pudo convertir el PDF a imagen.",
              422,
          ) from exc
      if not pages:
          raise InstrumentRecognitionError(
              "PDF_EMPTY",
              "El PDF no contiene páginas.",
              422,
          )
      buf = io.BytesIO()
      pages[0].save(buf, format="JPEG", quality=85)
      return buf.getvalue()


  def _resize_if_needed(jpeg_bytes: bytes, max_side: int = 1024) -> bytes:
      """Cap the longest side to max_side px to keep inference fast."""
      img = Image.open(io.BytesIO(jpeg_bytes))
      if max(img.width, img.height) <= max_side:
          return jpeg_bytes
      img.thumbnail((max_side, max_side), Image.LANCZOS)
      buf = io.BytesIO()
      img.save(buf, format="JPEG", quality=85)
      return buf.getvalue()


  def recognize_instrument(file_bytes: bytes, filename: str = "score") -> str:
      """Return the matching scoreName string, or raise InstrumentRecognitionError.

      Args:
          file_bytes: Raw bytes of the uploaded file (image or PDF).
          filename:   Original filename; used only for the multipart field name.

      Returns:
          One of: "Piano", "Guitarra", "Violín", "Flauta", "Trompeta", "Saxofón".
      """
      if not settings.ROBOFLOW_API_KEY or not settings.ROBOFLOW_MODEL_ID:
          raise InstrumentRecognitionError(
              "RECOGNITION_UNAVAILABLE",
              "El reconocimiento de instrumentos no está disponible.",
              503,
          )

      if len(file_bytes) > 10 * 1024 * 1024:
          raise InstrumentRecognitionError(
              "FILE_TOO_LARGE",
              "El archivo no puede superar los 10 MB.",
              413,
          )

      header = file_bytes[:12]
      mime = _sniff_mime(header)
      if mime is None:
          raise InstrumentRecognitionError(
              "UNSUPPORTED_FILE_TYPE",
              "Solo se admiten imágenes (JPEG, PNG, GIF, WEBP) y PDF.",
              415,
          )

      # Normalise to JPEG bytes for Roboflow.
      if mime == "application/pdf":
          jpeg_bytes = _pdf_to_jpeg_bytes(file_bytes)
      else:
          jpeg_bytes = _resize_if_needed(file_bytes)

      url = ROBOFLOW_INFER_URL.format(
          model_id=settings.ROBOFLOW_MODEL_ID,
          api_key=settings.ROBOFLOW_API_KEY,
          conf=int(CONFIDENCE_THRESHOLD * 100),
      )
      try:
          response = requests.post(
              url,
              files={"file": (f"{filename}.jpg", jpeg_bytes, "image/jpeg")},
              timeout=settings.ROBOFLOW_TIMEOUT_SECONDS,
          )
      except requests.exceptions.Timeout:
          raise InstrumentRecognitionError(
              "RECOGNITION_TIMEOUT",
              "El servicio de reconocimiento tardó demasiado. Inténtalo de nuevo.",
              503,
          )
      except requests.exceptions.RequestException as exc:
          logger.error("roboflow_request_failed reason=%s", type(exc).__name__)
          raise InstrumentRecognitionError(
              "RECOGNITION_UNAVAILABLE",
              "El servicio de reconocimiento no está disponible.",
              503,
          ) from exc

      if response.status_code != 200:
          logger.error("roboflow_http_error status=%d", response.status_code)
          raise InstrumentRecognitionError(
              "RECOGNITION_UNAVAILABLE",
              "El servicio de reconocimiento no está disponible.",
              503,
          )

      try:
          payload = response.json()
          predictions = payload.get("predictions", [])
      except (ValueError, AttributeError) as exc:
          raise InstrumentRecognitionError(
              "RECOGNITION_UNAVAILABLE",
              "Respuesta inesperada del servicio de reconocimiento.",
              503,
          ) from exc

      # Pick the prediction with the highest confidence above the threshold.
      best = None
      for pred in predictions:
          conf = float(pred.get("confidence", 0))
          if conf >= CONFIDENCE_THRESHOLD:
              if best is None or conf > float(best.get("confidence", 0)):
                  best = pred

      if best is None:
          raise InstrumentRecognitionError(
              "INSTRUMENT_NOT_FOUND",
              "No se pudo identificar el instrumento en la partitura.",
              422,
          )

      label = str(best.get("class", "")).lower().strip()
      score_name = LABEL_TO_SCORE_NAME.get(label)
      if score_name is None:
          logger.warning("roboflow_unknown_label label=%s", label)
          raise InstrumentRecognitionError(
              "INSTRUMENT_NOT_FOUND",
              "No se pudo identificar el instrumento en la partitura.",
              422,
          )

      logger.info("roboflow_recognized label=%s score_name=%s conf=%.2f", label, score_name, float(best["confidence"]))
      return score_name
  ```

  Verify: `python -c "from scores.instrument_recognition import recognize_instrument, InstrumentRecognitionError"` with `DJANGO_DB_ENGINE=sqlite` exits cleanly.

---

- [ ] 4. Add `recognize_instrument_view` to `backend/scores/views.py`.

  Add the import and the new view following the exact auth/CSRF/decorator pattern of the existing views. The view accepts `multipart/form-data` with a single field named `file`.

  File: `backend/scores/views.py`

  **Import addition** — add after the last existing import block (after `from .models import Comment, Like, Reaction, Score`):
  ```python
  from .instrument_recognition import InstrumentRecognitionError, recognize_instrument
  ```

  **New view** — add at the bottom of the file, after the `score_like_view` function:
  ```python
  @require_http_methods(["POST"])
  def recognize_instrument_view(request):
      """HU27: identify the instrument in a score image or PDF via Roboflow."""
      if not request.user.is_authenticated:
          return JsonResponse({"message": "Authentication is required."}, status=401)
      try:
          upload = request.FILES.get("file")
      except (RequestDataTooBig, MultiPartParserError):
          return error_response("FILE_TOO_LARGE", "El archivo no puede superar los 10 MB.", 413)
      if upload is None:
          return error_response("FILE_MISSING", "Envía un archivo de imagen o PDF.", 400)
      try:
          score_name = recognize_instrument(upload.read(), upload.name or "score")
      except InstrumentRecognitionError as exc:
          return error_response(exc.code, str(exc), exc.status)
      return JsonResponse({"instrument": score_name})
  ```

  Verify: `python manage.py check --settings=notara_backend.settings` passes (no import errors).

---

- [ ] 5. Register the new URL in `backend/notara_backend/urls.py`.

  The route `/api/v1/scores/recognize-instrument/` must appear **before** the `api/v1/scores/<int:score_id>/` route so Django does not try to match `recognize-instrument` as an integer score ID.

  File: `backend/notara_backend/urls.py`

  **Import change** — add `recognize_instrument_view` to the existing `scores.views` import block:
  ```python
  from scores.views import (
      comment_audio_view,
      comment_create_view,
      comment_delete_view,
      recognize_instrument_view,          # ← new
      score_comment_detail_view,
      score_comments_view,
      score_detail_view,
      score_like_view,
      score_reaction_view,
      scores_view,
  )
  ```

  **URL entry** — insert immediately before the `path("api/v1/scores/<int:score_id>/", ...)` line:
  ```python
  path(
      "api/v1/scores/recognize-instrument/",
      recognize_instrument_view,
      name="recognize-instrument",
  ),
  ```

  Verify: `python manage.py check --settings=notara_backend.settings` passes; `python manage.py show_urls 2>/dev/null | grep recognize` (or equivalent) lists the route.

---

- [ ] 6. Create `backend/scores/tests_recognize_instrument.py` — unit tests for the new view and the recognition module.

  Tests use `unittest.mock.patch` to avoid hitting the real Roboflow API, following the pattern used throughout `backend/scores/tests.py`. All tests use SQLite (`DJANGO_DB_ENGINE=sqlite`).

  File: `backend/scores/tests_recognize_instrument.py` (new)

  ```python
  """Tests for HU27: instrument recognition from score image/PDF."""
  import io
  import json
  from unittest.mock import MagicMock, patch

  from django.test import Client, TestCase, override_settings

  from accounts.models import User
  from scores.instrument_recognition import (
      LABEL_TO_SCORE_NAME,
      InstrumentRecognitionError,
      _sniff_mime,
      recognize_instrument,
  )

  # Minimal valid JPEG magic bytes (not a real image but enough for magic-byte detection).
  JPEG_MAGIC = b"\xff\xd8\xff" + b"\x00" * 100
  PNG_MAGIC = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
  PDF_MAGIC = b"%PDF-1.4" + b"\x00" * 100


  class SniffMimeTests(TestCase):
      def test_jpeg_magic(self):
          self.assertEqual(_sniff_mime(JPEG_MAGIC[:12]), "image/jpeg")

      def test_png_magic(self):
          self.assertEqual(_sniff_mime(PNG_MAGIC[:12]), "image/png")

      def test_pdf_magic(self):
          self.assertEqual(_sniff_mime(PDF_MAGIC[:12]), "application/pdf")

      def test_unknown_returns_none(self):
          self.assertIsNone(_sniff_mime(b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b"))


  @override_settings(
      ROBOFLOW_API_KEY="test-key",
      ROBOFLOW_MODEL_ID="test-workspace/instruments/1",
      ROBOFLOW_TIMEOUT_SECONDS=5,
  )
  class RecognizeInstrumentUnitTests(TestCase):
      def _mock_response(self, predictions: list[dict]):
          mock_resp = MagicMock()
          mock_resp.status_code = 200
          mock_resp.json.return_value = {"predictions": predictions}
          return mock_resp

      def test_returns_score_name_for_known_label(self):
          with patch("scores.instrument_recognition.requests.post") as mock_post:
              mock_post.return_value = self._mock_response(
                  [{"class": "piano", "confidence": 0.92}]
              )
              result = recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(result, "Piano")

      def test_guitar_maps_to_guitarra(self):
          with patch("scores.instrument_recognition.requests.post") as mock_post:
              mock_post.return_value = self._mock_response(
                  [{"class": "guitar", "confidence": 0.85}]
              )
              result = recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(result, "Guitarra")

      def test_violin_maps_correctly(self):
          with patch("scores.instrument_recognition.requests.post") as mock_post:
              mock_post.return_value = self._mock_response(
                  [{"class": "violin", "confidence": 0.75}]
              )
              result = recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(result, "Violín")

      def test_low_confidence_raises_not_found(self):
          with patch("scores.instrument_recognition.requests.post") as mock_post:
              mock_post.return_value = self._mock_response(
                  [{"class": "piano", "confidence": 0.10}]
              )
              with self.assertRaises(InstrumentRecognitionError) as ctx:
                  recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(ctx.exception.code, "INSTRUMENT_NOT_FOUND")

      def test_empty_predictions_raises_not_found(self):
          with patch("scores.instrument_recognition.requests.post") as mock_post:
              mock_post.return_value = self._mock_response([])
              with self.assertRaises(InstrumentRecognitionError) as ctx:
                  recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(ctx.exception.code, "INSTRUMENT_NOT_FOUND")

      def test_unknown_class_label_raises_not_found(self):
          with patch("scores.instrument_recognition.requests.post") as mock_post:
              mock_post.return_value = self._mock_response(
                  [{"class": "bagpipe", "confidence": 0.95}]
              )
              with self.assertRaises(InstrumentRecognitionError) as ctx:
                  recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(ctx.exception.code, "INSTRUMENT_NOT_FOUND")

      def test_unsupported_file_type_raises_error(self):
          with self.assertRaises(InstrumentRecognitionError) as ctx:
              recognize_instrument(b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b", "file.xyz")
          self.assertEqual(ctx.exception.code, "UNSUPPORTED_FILE_TYPE")
          self.assertEqual(ctx.exception.status, 415)

      def test_file_too_large_raises_error(self):
          with self.assertRaises(InstrumentRecognitionError) as ctx:
              recognize_instrument(b"\xff\xd8\xff" + b"\x00" * (10 * 1024 * 1024 + 1), "big.jpg")
          self.assertEqual(ctx.exception.code, "FILE_TOO_LARGE")

      def test_timeout_raises_unavailable(self):
          import requests as req_lib
          with patch("scores.instrument_recognition.requests.post", side_effect=req_lib.exceptions.Timeout):
              with self.assertRaises(InstrumentRecognitionError) as ctx:
                  recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(ctx.exception.code, "RECOGNITION_TIMEOUT")
          self.assertEqual(ctx.exception.status, 503)

      def test_http_error_raises_unavailable(self):
          mock_resp = MagicMock()
          mock_resp.status_code = 500
          with patch("scores.instrument_recognition.requests.post", return_value=mock_resp):
              with self.assertRaises(InstrumentRecognitionError) as ctx:
                  recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(ctx.exception.code, "RECOGNITION_UNAVAILABLE")

      def test_picks_highest_confidence_prediction(self):
          with patch("scores.instrument_recognition.requests.post") as mock_post:
              mock_post.return_value = self._mock_response([
                  {"class": "guitar", "confidence": 0.60},
                  {"class": "piano", "confidence": 0.90},
              ])
              result = recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(result, "Piano")


  @override_settings(ROBOFLOW_API_KEY="", ROBOFLOW_MODEL_ID="")
  class RecognizeInstrumentNotConfiguredTests(TestCase):
      def test_raises_unavailable_when_not_configured(self):
          with self.assertRaises(InstrumentRecognitionError) as ctx:
              recognize_instrument(JPEG_MAGIC, "test.jpg")
          self.assertEqual(ctx.exception.code, "RECOGNITION_UNAVAILABLE")
          self.assertEqual(ctx.exception.status, 503)


  class RecognizeInstrumentViewTests(TestCase):
      def setUp(self):
          self.client = Client(enforce_csrf_checks=True)
          self.user = User.objects.create_user(
              email="hu27@example.com", name="HU27 User", password="pass1234"
          )
          self.client.force_login(self.user)
          self.csrf_token = self.client.get("/api/v1/csrf/").json()["csrfToken"]

      def _post_file(self, file_bytes: bytes, filename: str = "score.jpg"):
          return self.client.post(
              "/api/v1/scores/recognize-instrument/",
              data={"file": io.BytesIO(file_bytes)},
              format="multipart",
              HTTP_X_CSRFTOKEN=self.csrf_token,
              CONTENT_DISPOSITION=f'attachment; filename="{filename}"',
          )

      def test_anonymous_user_gets_401(self):
          anon = Client()
          response = anon.post("/api/v1/scores/recognize-instrument/")
          self.assertEqual(response.status_code, 401)

      def test_missing_file_returns_400(self):
          response = self.client.post(
              "/api/v1/scores/recognize-instrument/",
              content_type="multipart/form-data",
              HTTP_X_CSRFTOKEN=self.csrf_token,
          )
          self.assertEqual(response.status_code, 400)
          self.assertEqual(response.json()["code"], "FILE_MISSING")

      @override_settings(
          ROBOFLOW_API_KEY="test-key",
          ROBOFLOW_MODEL_ID="test-workspace/instruments/1",
          ROBOFLOW_TIMEOUT_SECONDS=5,
      )
      def test_valid_jpeg_returns_instrument_name(self):
          mock_resp = MagicMock()
          mock_resp.status_code = 200
          mock_resp.json.return_value = {"predictions": [{"class": "flute", "confidence": 0.88}]}
          with patch("scores.instrument_recognition.requests.post", return_value=mock_resp):
              file_obj = io.BytesIO(JPEG_MAGIC)
              file_obj.name = "score.jpg"
              response = self.client.post(
                  "/api/v1/scores/recognize-instrument/",
                  data={"file": file_obj},
                  HTTP_X_CSRFTOKEN=self.csrf_token,
              )
          self.assertEqual(response.status_code, 200)
          self.assertEqual(response.json()["instrument"], "Flauta")

      def test_requires_csrf(self):
          no_csrf_client = Client(enforce_csrf_checks=True)
          no_csrf_client.force_login(self.user)
          file_obj = io.BytesIO(JPEG_MAGIC)
          file_obj.name = "score.jpg"
          response = no_csrf_client.post(
              "/api/v1/scores/recognize-instrument/",
              data={"file": file_obj},
          )
          self.assertEqual(response.status_code, 403)

      @override_settings(ROBOFLOW_API_KEY="", ROBOFLOW_MODEL_ID="")
      def test_unconfigured_returns_503(self):
          file_obj = io.BytesIO(JPEG_MAGIC)
          file_obj.name = "score.jpg"
          response = self.client.post(
              "/api/v1/scores/recognize-instrument/",
              data={"file": file_obj},
              HTTP_X_CSRFTOKEN=self.csrf_token,
          )
          self.assertEqual(response.status_code, 503)

      @override_settings(
          ROBOFLOW_API_KEY="test-key",
          ROBOFLOW_MODEL_ID="test-workspace/instruments/1",
          ROBOFLOW_TIMEOUT_SECONDS=5,
      )
      def test_unsupported_file_type_returns_415(self):
          bad_bytes = b"\x00\x01\x02\x03\x04\x05\x06\x07\x08\x09\x0a\x0b" + b"\x00" * 100
          file_obj = io.BytesIO(bad_bytes)
          file_obj.name = "score.txt"
          response = self.client.post(
              "/api/v1/scores/recognize-instrument/",
              data={"file": file_obj},
              HTTP_X_CSRFTOKEN=self.csrf_token,
          )
          self.assertEqual(response.status_code, 415)
  ```

  Verify: `python manage.py test scores.tests_recognize_instrument --settings=notara_backend.settings` with `DJANGO_DB_ENGINE=sqlite` — all tests pass.

---

- [ ] 7. Add `recognizeInstrument` helper to `frontend/src/lib/api.ts`.

  Follows the same multipart `FormData` pattern as `transcribeDictation`. Returns the matched `scoreName` string, or throws with a Spanish user-visible message.

  File: `frontend/src/lib/api.ts`

  Append at the end of the file (after the `askTutor` function):
  ```typescript
  // HU27 — instrument recognition from score image or PDF.
  const recognitionMessages: Record<string, string> = {
    RECOGNITION_UNAVAILABLE: "El reconocimiento de instrumentos no está disponible. Selecciónalo manualmente.",
    RECOGNITION_TIMEOUT: "El servicio tardó demasiado. Inténtalo de nuevo.",
    INSTRUMENT_NOT_FOUND: "No se pudo identificar el instrumento. Selecciónalo manualmente.",
    UNSUPPORTED_FILE_TYPE: "Solo se admiten imágenes (JPEG, PNG, GIF, WEBP) y PDF.",
    FILE_TOO_LARGE: "El archivo no puede superar los 10 MB.",
    FILE_MISSING: "Selecciona un archivo.",
    AUTHENTICATION_REQUIRED: "Tu sesión expiró. Inicia sesión de nuevo.",
  };
  const recognitionFallback = "No se pudo reconocer el instrumento. Selecciónalo manualmente.";

  export async function recognizeInstrument(file: File): Promise<string> {
    const csrfToken = await getCsrfToken();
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
      throw new Error(recognitionMessages.RECOGNITION_UNAVAILABLE);
    }
    const payload = (await response.json().catch(() => ({}))) as { instrument?: string; code?: string };
    if (!response.ok) {
      const code = payload.code ?? "";
      throw new Error(recognitionMessages[code] ?? recognitionFallback);
    }
    if (!payload.instrument) throw new Error(recognitionFallback);
    return payload.instrument;
  }
  ```

  Verify: `cd frontend && pnpm build` (or `pnpm run build`) completes without TypeScript errors.

---

- [ ] 8. Add an `InstrumentRecognizer` control to `ScoreCreatePage.tsx` and `ScoreEditPage.tsx`.

  The control is an inline `<button type="button">` placed immediately after the instrument `<select>` (inside the same `field` div), labelled "Reconocer desde archivo". Clicking it opens a hidden `<input type="file">` that accepts `image/*,application/pdf`. On file selection it calls `recognizeInstrument`, shows a loading state on the button, and on success sets the instrument value. On error it shows a brief inline error message below the select that clears on the next attempt.

  The two pages differ in how they manage the instrument value:
  - **ScoreCreatePage**: the instrument `<select>` is uncontrolled (via FormData), so the helper must control it with a `useState` and a `value` prop.
  - **ScoreEditPage**: the instrument is already in `values.instrument` state; just call `setValues({ ...values, instrument: detected })`.

  ### ScoreCreatePage.tsx changes

  File: `frontend/src/ScoreCreatePage.tsx`

  1. **Import addition** — add `recognizeInstrument` to the existing `api.ts` import:
     ```tsx
     import { instrumentOptions, publishScore, recognizeInstrument, type DictationResult, type PublishedScore } from "./lib/api";
     ```

  2. **State addition** — add after the existing `useState` declarations (after the `const contentRef` line):
     ```tsx
     const [instrument, setInstrument] = useState("");
     const [recognizing, setRecognizing] = useState(false);
     const [recognizeError, setRecognizeError] = useState("");
     const fileInputRef = useRef<HTMLInputElement>(null);
     ```

  3. **Handler** — add before `handleSubmit`:
     ```tsx
     async function handleRecognize(event: React.ChangeEvent<HTMLInputElement>) {
       const file = event.target.files?.[0];
       if (!file) return;
       setRecognizing(true);
       setRecognizeError("");
       try {
         const detected = await recognizeInstrument(file);
         setInstrument(detected);
       } catch (err) {
         setRecognizeError((err as Error).message);
       } finally {
         setRecognizing(false);
         // Reset so the same file can be re-selected.
         if (fileInputRef.current) fileInputRef.current.value = "";
       }
     }
     ```

  4. **JSX change** — replace the existing instrument `<select>` block:
     ```tsx
     // Replace this:
     <div className={`field ${errors.instrument ? "has-error" : ""}`}>
       <label htmlFor="score-instrument">Instrumento <b>*</b></label>
       <div className="input-wrap">
         <select id="score-instrument" name="instrument" defaultValue="" required aria-invalid={Boolean(errors.instrument)}>
           <option value="" disabled>Selecciona un instrumento</option>
           {instrumentOptions.map((option) => <option key={option} value={option}>{option}</option>)}
         </select>
       </div>
       {errors.instrument?.length ? <FieldError text={errors.instrument[0]} /> : null}
     </div>

     // With this (adds controlled value + recognize button):
     <div className={`field ${errors.instrument ? "has-error" : ""}`}>
       <label htmlFor="score-instrument">Instrumento <b>*</b></label>
       <div className="input-wrap">
         <select id="score-instrument" name="instrument" value={instrument} onChange={(e) => setInstrument(e.target.value)} required aria-invalid={Boolean(errors.instrument)}>
           <option value="" disabled>Selecciona un instrumento</option>
           {instrumentOptions.map((option) => <option key={option} value={option}>{option}</option>)}
         </select>
       </div>
       <input ref={fileInputRef} type="file" accept="image/*,application/pdf" className="sr-only" aria-hidden="true" tabIndex={-1} onChange={handleRecognize} />
       <button type="button" className="button secondary small" disabled={recognizing} onClick={() => fileInputRef.current?.click()}>
         {recognizing ? "Reconociendo..." : "Reconocer desde archivo"}
       </button>
       {recognizeError ? <span className="field-error" role="alert">{recognizeError}</span> : null}
       {errors.instrument?.length ? <FieldError text={errors.instrument[0]} /> : null}
     </div>
     ```

  ### ScoreEditPage.tsx changes

  File: `frontend/src/ScoreEditPage.tsx`

  1. **Import addition** — add `recognizeInstrument` to the existing `api.ts` import and add `useRef`:
     ```tsx
     import { useEffect, useRef, useState, type FormEvent } from "react";
     import { getScore, instrumentOptions, updateScore, recognizeInstrument, type DictationResult, type PublishedScore } from "./lib/api";
     ```
     (Note: `useRef` is already imported — only `recognizeInstrument` needs adding to the api import.)

  2. **State addition** — add after the existing `useState` declarations (after `const contentRef = useRef<HTMLTextAreaElement>(null)`):
     ```tsx
     const [recognizing, setRecognizing] = useState(false);
     const [recognizeError, setRecognizeError] = useState("");
     const scoreFileInputRef = useRef<HTMLInputElement>(null);
     ```

  3. **Handler** — add before `handleSubmit`:
     ```tsx
     async function handleRecognize(event: React.ChangeEvent<HTMLInputElement>) {
       const file = event.target.files?.[0];
       if (!file) return;
       setRecognizing(true);
       setRecognizeError("");
       try {
         const detected = await recognizeInstrument(file);
         setValues((current) => ({ ...current, instrument: detected }));
       } catch (err) {
         setRecognizeError((err as Error).message);
       } finally {
         setRecognizing(false);
         if (scoreFileInputRef.current) scoreFileInputRef.current.value = "";
       }
     }
     ```

  4. **JSX change** — replace the instrument `<select>` block inside the edit form:
     ```tsx
     // Replace this:
     <div className={`field ${errors.instrument ? "has-error" : ""}`}>
       <label htmlFor="edit-instrument">Instrumento <b>*</b></label>
       <div className="input-wrap">
         <select id="edit-instrument" value={values.instrument} onChange={(event) => setValues({ ...values, instrument: event.target.value })} required>
           {(instrumentOptions as readonly string[]).includes(values.instrument) ? null : <option value={values.instrument}>{values.instrument}</option>}
           {instrumentOptions.map((option) => <option key={option} value={option}>{option}</option>)}
         </select>
       </div>
       {errors.instrument?.length ? <span className="field-error">{errors.instrument[0]}</span> : null}
     </div>

     // With this:
     <div className={`field ${errors.instrument ? "has-error" : ""}`}>
       <label htmlFor="edit-instrument">Instrumento <b>*</b></label>
       <div className="input-wrap">
         <select id="edit-instrument" value={values.instrument} onChange={(event) => setValues({ ...values, instrument: event.target.value })} required>
           {(instrumentOptions as readonly string[]).includes(values.instrument) ? null : <option value={values.instrument}>{values.instrument}</option>}
           {instrumentOptions.map((option) => <option key={option} value={option}>{option}</option>)}
         </select>
       </div>
       <input ref={scoreFileInputRef} type="file" accept="image/*,application/pdf" className="sr-only" aria-hidden="true" tabIndex={-1} onChange={handleRecognize} />
       <button type="button" className="button secondary small" disabled={recognizing} onClick={() => scoreFileInputRef.current?.click()}>
         {recognizing ? "Reconociendo..." : "Reconocer desde archivo"}
       </button>
       {recognizeError ? <span className="field-error" role="alert">{recognizeError}</span> : null}
       {errors.instrument?.length ? <span className="field-error">{errors.instrument[0]}</span> : null}
     </div>
     ```

  Verify: `cd frontend && pnpm build` completes without TypeScript or JSX errors. In the browser, navigate to `/scores/new`, click "Reconocer desde archivo", select a JPEG — the instrument dropdown updates with the detected value.

---

## Dependency order

Items 1 → 2 → 3 → 4 → 5 → 6 (backend, sequential; each depends on the previous).
Items 7 → 8 (frontend, sequential; item 8 imports `recognizeInstrument` from item 7).
Backend and frontend items are independent of each other and can be developed in parallel after item 3 is complete.

## Notes and assumptions

- **Roboflow model**: the plan maps common English and Spanish class label strings. If the actual deployed model uses different class names (e.g. `"Piano_score"` instead of `"piano"`), add entries to `LABEL_TO_SCORE_NAME` in `instrument_recognition.py`. No other code changes are needed.
- **pdf2image / poppler**: `pdf2image` calls the `poppler` system library. In CI and production containers, install poppler (`apt-get install poppler-utils` on Debian/Ubuntu). If poppler is unavailable, the PDF path raises a `502`-level `InstrumentRecognitionError` with code `PDF_CONVERSION_FAILED` and the image path continues to work normally.
- **`sr-only` CSS class**: this class must hide the file input visually while keeping it accessible. If the class is not already defined in `frontend/src/index.css`, add `.sr-only { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0,0,0,0); white-space: nowrap; border: 0; }`.
- **`button.secondary.small` style**: if a `small` modifier does not exist, the button renders using the existing `secondary` style. The implementer should add minimal padding/font-size overrides if the design requires a compact button.
- **`"Otro"` in `instrumentOptions`**: the `api.ts` list includes `"Otro"` as the seventh option. The recognition module never returns `"Otro"` (it only maps the six catalogue instruments). The dropdown still shows `"Otro"` for manual selection; it is unaffected by this HU.
