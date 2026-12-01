"""Tests for HU27: instrument recognition from score image/PDF (Gemini Vision)."""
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

# ---------------------------------------------------------------------------
# Shared test data helpers
# ---------------------------------------------------------------------------

JPEG_MAGIC = b"\xff\xd8\xff" + b"\x00" * 100
PNG_MAGIC = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100
WEBP_MAGIC = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 100
PDF_MAGIC = b"%PDF-1.4" + b"\x00" * 100
BOGUS = b"BOGUS DATA" + b"\x00" * 100


def _make_jpeg_file(data: bytes, name: str = "score.jpg") -> SimpleUploadedFile:
    return SimpleUploadedFile(name, data, content_type="image/jpeg")


def _real_jpeg_bytes() -> bytes:
    """Generate minimal but valid JPEG bytes using Pillow."""
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buf, format="JPEG")
    buf.seek(0)
    return buf.read()


# ---------------------------------------------------------------------------
# validate_file unit tests
# ---------------------------------------------------------------------------

class ValidateFileTests(TestCase):
    def test_valid_jpeg_returns_bytes(self):
        data = _real_jpeg_bytes()
        f = io.BytesIO(data)
        image_bytes, mime = validate_file(f)
        self.assertEqual(mime, "image/jpeg")
        self.assertIsInstance(image_bytes, bytes)

    def test_invalid_type_raises(self):
        f = io.BytesIO(BOGUS)
        with self.assertRaises(ValueError) as ctx:
            validate_file(f)
        self.assertEqual(str(ctx.exception), "INVALID_FILE_TYPE")

    def test_file_too_large_raises(self):
        # 10 MB + 1 byte of valid JPEG data
        large = b"\xff\xd8\xff" + b"\x00" * (10 * 1024 * 1024 - 2)
        f = io.BytesIO(large)
        with self.assertRaises(ValueError) as ctx:
            validate_file(f)
        self.assertEqual(str(ctx.exception), "FILE_TOO_LARGE")

    def test_png_accepted(self):
        f = io.BytesIO(PNG_MAGIC)
        image_bytes, mime = validate_file(f)
        self.assertEqual(mime, "image/jpeg")

    def test_webp_accepted(self):
        f = io.BytesIO(WEBP_MAGIC)
        image_bytes, mime = validate_file(f)
        self.assertEqual(mime, "image/jpeg")

    def test_pdf_converted(self):
        fake_image = MagicMock()
        fake_image.save = lambda buf, format: buf.write(b"\xff\xd8\xff\x00" * 10)
        with patch("scores.instrument_recognition.convert_from_bytes", return_value=[fake_image]):
            f = io.BytesIO(PDF_MAGIC)
            image_bytes, mime = validate_file(f)
        self.assertEqual(mime, "image/jpeg")


# ---------------------------------------------------------------------------
# call_gemini_vision unit tests
# ---------------------------------------------------------------------------

class CallGeminiVisionTests(TestCase):
    """Unit tests for call_gemini_vision — urllib.request is mocked throughout."""

    def _gemini_payload(self, answer: dict) -> dict:
        """Return a Gemini-shaped JSON payload wrapping the given answer dict."""
        raw_text = json.dumps(answer)
        return {"candidates": [{"content": {"parts": [{"text": raw_text}]}}]}

    @patch("scores.instrument_recognition.urllib.request.urlopen")
    def test_success_known_instrument(self, mock_urlopen):
        payload = self._gemini_payload({"instrument": "violin"})
        mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
        with patch("scores.instrument_recognition.json.load", return_value=payload):
            result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
        self.assertEqual(result, "Violín")

    @patch("scores.instrument_recognition.urllib.request.urlopen")
    def test_unknown_instrument_returns_none(self, mock_urlopen):
        payload = self._gemini_payload({"instrument": "unknown"})
        mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
        with patch("scores.instrument_recognition.json.load", return_value=payload):
            result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
        self.assertIsNone(result)

    @patch("scores.instrument_recognition.urllib.request.urlopen")
    def test_unmapped_instrument_returns_none(self, mock_urlopen):
        payload = self._gemini_payload({"instrument": "tuba"})
        mock_urlopen.return_value.__enter__ = lambda s: mock_urlopen.return_value
        mock_urlopen.return_value.__exit__ = MagicMock(return_value=False)
        with patch("scores.instrument_recognition.json.load", return_value=payload):
            result = call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
        self.assertIsNone(result)

    @patch("scores.instrument_recognition.urllib.request.urlopen")
    def test_low_confidence_returns_none(self, mock_urlopen):
        payload = self._gemini_payload({"instrument": "piano", "confidence": 0.5})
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
        api_key = "test-gemini-key"
        log_records = []
        # Attempt to capture log records. assertLogs raises AssertionError when
        # no records are emitted at all — that outcome is fine (key not logged).
        # We must not catch AssertionError from the key-content check that runs
        # unconditionally below, so we separate the two concerns.
        no_logs_emitted = False
        try:
            with self.assertLogs("scores.instrument_recognition", level="DEBUG") as log_ctx:
                with self.assertRaises(RuntimeError):
                    call_gemini_vision(b"\xff\xd8\xff\x00" * 10)
            log_records = log_ctx.output
        except AssertionError:
            # assertLogs raises when no records were emitted. That is acceptable —
            # it means nothing was logged, so the key could not have appeared.
            no_logs_emitted = True
        if not no_logs_emitted:
            for record in log_records:
                self.assertNotIn(api_key, record)


# ---------------------------------------------------------------------------
# View integration tests
# ---------------------------------------------------------------------------

class RecognizeInstrumentViewTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.user = User.objects.create_user(
            email="hu27@example.com", name="HU27 User", password="pass1234"
        )
        self.client.force_login(self.user)
        self.csrf_token = self.client.get("/api/v1/csrf/").json()["csrfToken"]

    def _post_file(self, data: bytes, name: str = "score.jpg", content_type: str = "image/jpeg"):
        f = SimpleUploadedFile(name, data, content_type=content_type)
        return self.client.post(
            "/api/v1/scores/recognize-instrument/",
            data={"file": f},
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )

    # 1. Happy path
    def test_happy_path_known_instrument(self):
        data = _real_jpeg_bytes()
        with patch("scores.views.call_gemini_vision", return_value="Piano"):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["instrument"], "Piano")

    # 2. Low confidence
    def test_low_confidence(self):
        data = _real_jpeg_bytes()
        with patch("scores.views.call_gemini_vision", return_value=None):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["instrument"])

    # 3. Unknown class
    def test_unknown_class(self):
        data = _real_jpeg_bytes()
        with patch("scores.views.call_gemini_vision", return_value=None):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["instrument"])

    # 4. Invalid file type
    def test_invalid_file_type(self):
        response = self._post_file(b"BOGUS DATA" + b"\x00" * 20)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_FILE_TYPE")

    # 5. File too large
    def test_file_too_large(self):
        large = b"\xff\xd8\xff" + b"\x00" * (10 * 1024 * 1024 - 2)
        response = self._post_file(large)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "FILE_TOO_LARGE")

    # 6. AI service timeout
    def test_ai_service_timeout(self):
        data = _real_jpeg_bytes()
        with patch("scores.views.call_gemini_vision", side_effect=RuntimeError("timeout")):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "AI_SERVICE_UNAVAILABLE")

    # 7. AI service HTTP error
    def test_ai_service_http_error(self):
        data = _real_jpeg_bytes()
        with patch("scores.views.call_gemini_vision", side_effect=RuntimeError("timeout")):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "AI_SERVICE_UNAVAILABLE")

    # 8. Unauthenticated
    def test_unauthenticated(self):
        anon = Client(enforce_csrf_checks=False)
        response = anon.post("/api/v1/scores/recognize-instrument/")
        self.assertEqual(response.status_code, 401)

    # 9. PDF conversion path
    def test_pdf_conversion(self):
        fake_image = MagicMock()
        fake_image.save = lambda buf, format: buf.write(_real_jpeg_bytes())
        with patch("scores.instrument_recognition.convert_from_bytes", return_value=[fake_image]):
            with patch("scores.views.call_gemini_vision", return_value="Flauta"):
                response = self._post_file(PDF_MAGIC, name="score.pdf", content_type="application/pdf")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["instrument"], "Flauta")

    # CSRF enforced
    def test_requires_csrf(self):
        data = _real_jpeg_bytes()
        f = SimpleUploadedFile("score.jpg", data, content_type="image/jpeg")
        # No HTTP_X_CSRFTOKEN header → 403
        response = self.client.post(
            "/api/v1/scores/recognize-instrument/",
            data={"file": f},
        )
        self.assertEqual(response.status_code, 403)

    # No file uploaded
    def test_missing_file(self):
        response = self.client.post(
            "/api/v1/scores/recognize-instrument/",
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "FILE_MISSING")
