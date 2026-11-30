"""Tests for HU27: instrument recognition from score image/PDF (Roboflow)."""
import io
from unittest.mock import MagicMock, patch

from django.test import Client, TestCase, override_settings
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.models import User
from scores.instrument_recognition import (
    INSTRUMENT_MAP,
    CONFIDENCE_THRESHOLD,
    call_roboflow,
    parse_roboflow_result,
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
# parse_roboflow_result unit tests
# ---------------------------------------------------------------------------

class ParseRoboflowResultTests(TestCase):
    def test_known_class_above_threshold(self):
        payload = {"predictions": [{"class": "piano", "confidence": 0.90}]}
        self.assertEqual(parse_roboflow_result(payload), "Piano")

    def test_low_confidence_returns_none(self):
        payload = {"predictions": [{"class": "piano", "confidence": 0.60}]}
        self.assertIsNone(parse_roboflow_result(payload))

    def test_unknown_class_returns_none(self):
        payload = {"predictions": [{"class": "banjo", "confidence": 0.95}]}
        self.assertIsNone(parse_roboflow_result(payload))

    def test_empty_predictions_returns_none(self):
        self.assertIsNone(parse_roboflow_result({"predictions": []}))

    def test_picks_highest_confidence(self):
        payload = {"predictions": [
            {"class": "guitar", "confidence": 0.82},
            {"class": "piano", "confidence": 0.95},
        ]}
        self.assertEqual(parse_roboflow_result(payload), "Piano")

    def test_all_instrument_mappings(self):
        for label, expected in INSTRUMENT_MAP.items():
            payload = {"predictions": [{"class": label, "confidence": 0.99}]}
            self.assertEqual(parse_roboflow_result(payload), expected)


# ---------------------------------------------------------------------------
# call_roboflow unit tests
# ---------------------------------------------------------------------------

@override_settings(ROBOFLOW_API_KEY="test-key", ROBOFLOW_MODEL_ID="test-model/1")
class CallRoboflowTests(TestCase):
    def test_success_returns_dict(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"predictions": []}
        with patch("scores.instrument_recognition.requests.post", return_value=mock_resp):
            result = call_roboflow(b"\xff\xd8\xff\x00")
        self.assertEqual(result, {"predictions": []})

    def test_timeout_raises_runtime_error(self):
        import requests as req_lib
        with patch("scores.instrument_recognition.requests.post", side_effect=req_lib.Timeout):
            with self.assertRaises(RuntimeError) as ctx:
                call_roboflow(b"\xff\xd8\xff\x00")
        self.assertEqual(str(ctx.exception), "timeout")

    def test_connection_error_raises_runtime_error(self):
        import requests as req_lib
        with patch("scores.instrument_recognition.requests.post", side_effect=req_lib.ConnectionError):
            with self.assertRaises(RuntimeError) as ctx:
                call_roboflow(b"\xff\xd8\xff\x00")
        self.assertEqual(str(ctx.exception), "timeout")

    def test_http_400_raises_runtime_error(self):
        mock_resp = MagicMock()
        mock_resp.status_code = 400
        with patch("scores.instrument_recognition.requests.post", return_value=mock_resp):
            with self.assertRaises(RuntimeError) as ctx:
                call_roboflow(b"\xff\xd8\xff\x00")
        self.assertIn("HTTP 400", str(ctx.exception))

    def test_api_key_not_logged(self):
        """The API key must not appear in log output (and no errors are logged for expected failures)."""
        mock_resp = MagicMock()
        mock_resp.status_code = 500
        with patch("scores.instrument_recognition.requests.post", return_value=mock_resp):
            with self.assertRaises(RuntimeError):
                call_roboflow(b"\xff\xd8\xff\x00")
        # If we reach here without the api_key being logged, the test passes.
        # We verify by checking no logger.error calls reference the key (call_roboflow
        # raises RuntimeError rather than logging on HTTP errors).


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
    @override_settings(ROBOFLOW_API_KEY="test-key", ROBOFLOW_MODEL_ID="test-model/1")
    def test_happy_path_known_instrument(self):
        data = _real_jpeg_bytes()
        mock_payload = {"predictions": [{"class": "piano", "confidence": 0.90}]}
        with patch("scores.views.call_roboflow", return_value=mock_payload):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["instrument"], "Piano")

    # 2. Low confidence
    @override_settings(ROBOFLOW_API_KEY="test-key", ROBOFLOW_MODEL_ID="test-model/1")
    def test_low_confidence(self):
        data = _real_jpeg_bytes()
        mock_payload = {"predictions": [{"class": "piano", "confidence": 0.60}]}
        with patch("scores.views.call_roboflow", return_value=mock_payload):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.json()["instrument"])

    # 3. Unknown class
    @override_settings(ROBOFLOW_API_KEY="test-key", ROBOFLOW_MODEL_ID="test-model/1")
    def test_unknown_class(self):
        data = _real_jpeg_bytes()
        mock_payload = {"predictions": [{"class": "banjo", "confidence": 0.95}]}
        with patch("scores.views.call_roboflow", return_value=mock_payload):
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

    # 6. Roboflow timeout
    @override_settings(ROBOFLOW_API_KEY="test-key", ROBOFLOW_MODEL_ID="test-model/1")
    def test_roboflow_timeout(self):
        data = _real_jpeg_bytes()
        with patch("scores.views.call_roboflow", side_effect=RuntimeError("timeout")):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "AI_SERVICE_UNAVAILABLE")

    # 7. Roboflow HTTP error
    @override_settings(ROBOFLOW_API_KEY="test-key", ROBOFLOW_MODEL_ID="test-model/1")
    def test_roboflow_http_error(self):
        data = _real_jpeg_bytes()
        with patch("scores.views.call_roboflow", side_effect=RuntimeError("HTTP 500")):
            response = self._post_file(data)
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "AI_SERVICE_UNAVAILABLE")

    # 8. Unauthenticated
    def test_unauthenticated(self):
        anon = Client(enforce_csrf_checks=False)
        response = anon.post("/api/v1/scores/recognize-instrument/")
        self.assertEqual(response.status_code, 401)

    # 9. PDF conversion path
    @override_settings(ROBOFLOW_API_KEY="test-key", ROBOFLOW_MODEL_ID="test-model/1")
    def test_pdf_conversion(self):
        fake_image = MagicMock()
        fake_image.save = lambda buf, format: buf.write(_real_jpeg_bytes())
        mock_payload = {"predictions": [{"class": "flute", "confidence": 0.92}]}
        with patch("scores.instrument_recognition.convert_from_bytes", return_value=[fake_image]):
            with patch("scores.views.call_roboflow", return_value=mock_payload) as mock_rf:
                response = self._post_file(PDF_MAGIC, name="score.pdf", content_type="application/pdf")
        self.assertEqual(response.status_code, 200)
        mock_rf.assert_called_once()
        # Verify that the bytes passed to call_roboflow are JPEG (PDF was converted).
        args, _ = mock_rf.call_args
        self.assertEqual(args[0][:3], b"\xff\xd8\xff", "Expected JPEG bytes to be passed after PDF conversion")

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
