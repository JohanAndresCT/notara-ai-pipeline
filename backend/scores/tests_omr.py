"""Tests for HU30: Roboflow OMR pipeline and /api/v1/scores/omr/ endpoint."""
import io
from unittest.mock import MagicMock, patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings

from accounts.models import User
from scores.omr import _upload_failed_crops, run_omr


def _real_jpeg_bytes() -> bytes:
    """Generate minimal but valid JPEG bytes using Pillow."""
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (60, 60), color=(255, 255, 255)).save(buf, format="JPEG")
    buf.seek(0)
    return buf.read()


def _note(cls: str, x: float, confidence: float, y: float = 20.0) -> dict:
    return {
        "class": cls, "x": x, "y": y, "width": 10, "height": 10,
        "confidence": confidence,
    }


def _detections(conf2: float = 0.9) -> list:
    """Two measures of noteheads split by a barline at x=250."""
    return [
        _note("Quarter-note", 100, 0.9),
        _note("Quarter-note", 200, 0.9),
        {"class": "bar-line", "x": 250, "y": 30, "width": 5, "height": 60, "confidence": 1.0},
        _note("Quarter-note", 300, conf2),
        _note("Quarter-note", 400, 0.9),
    ]


# ---------------------------------------------------------------------------
# run_omr unit tests
# ---------------------------------------------------------------------------

class RunOmrTests(TestCase):
    @patch("scores.omr._call_roboflow")
    def test_run_omr_happy_path(self, mock_roboflow):
        mock_roboflow.return_value = (_detections(conf2=0.9), 800, 600)
        result = run_omr(_real_jpeg_bytes())
        self.assertIsNotNone(result["abc"])
        self.assertTrue(result["abc"].startswith("X:1"))
        self.assertIn(" | ", result["abc"])
        self.assertEqual(result["failed_measures"], [])
        self.assertTrue(all(c >= 0.6 for c in result["confidence_map"].values()))
        self.assertIn("failed_regions", result)

    @patch("scores.omr.threading.Thread")
    @patch("scores.omr._call_roboflow")
    def test_run_omr_failed_measures(self, mock_roboflow, mock_thread):
        mock_roboflow.return_value = (_detections(conf2=0.4), 800, 600)
        mock_thread.return_value = MagicMock()
        result = run_omr(_real_jpeg_bytes())
        self.assertEqual(result["failed_measures"], [2])
        self.assertLess(result["confidence_map"][2], 0.6)
        self.assertIn("failed_regions", result)
        self.assertEqual(len(result["failed_regions"]), 1)
        self.assertEqual(result["failed_regions"][0]["measure"], 2)
        # The Active Learning upload thread was started (fire-and-forget).
        mock_thread.assert_called_once()
        mock_thread.return_value.start.assert_called_once()

    def test_group_into_measures_per_staff_system(self):
        # Two staves with their barline at different x: a barline must only
        # split the symbols of its own staff, and one barline is enough.
        from scores.omr import _group_into_measures
        bar = lambda x, y: {"class": "bar-line", "x": x, "y": y, "width": 5, "height": 60, "confidence": 1.0}
        preds = [
            _note("Quarter-note", 100, 0.9, y=20), _note("Quarter-note", 200, 0.9, y=20), bar(250, 30),
            _note("Quarter-note", 300, 0.9, y=20),
            _note("Quarter-note", 100, 0.9, y=220), bar(150, 230), _note("Quarter-note", 200, 0.9, y=220),
            _note("Quarter-note", 300, 0.9, y=220),
        ]
        measures = _group_into_measures(preds)
        self.assertEqual([[p["x"] for p in m] for m in measures], [[100, 200], [300], [100], [200, 300]])

    def test_group_into_measures_without_barlines_falls_back_to_columns(self):
        from scores.omr import _group_into_measures
        preds = [_note("Quarter-note", x, 0.9) for x in (0, 250, 450, 600)]
        # span 600 px -> 3 columns of 200 px: [0], [250], [450, 600]
        self.assertEqual([[p["x"] for p in m] for m in _group_into_measures(preds)], [[0], [250], [450, 600]])

    @patch("scores.omr._call_roboflow", return_value=None)
    def test_run_omr_roboflow_unavailable(self, _mock):
        with self.assertRaises(RuntimeError) as ctx:
            run_omr(_real_jpeg_bytes())
        self.assertEqual(str(ctx.exception), "roboflow_unavailable")


# ---------------------------------------------------------------------------
# View integration tests
# ---------------------------------------------------------------------------

class OmrViewTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.user = User.objects.create_user(
            email="hu30@example.com", name="HU30 User", password="pass1234"
        )
        self.client.force_login(self.user)
        self.csrf_token = self.client.get("/api/v1/csrf/").json()["csrfToken"]

    def _post_file(self, data: bytes, name: str = "score.jpg", content_type: str = "image/jpeg"):
        f = SimpleUploadedFile(name, data, content_type=content_type)
        return self.client.post(
            "/api/v1/scores/omr/",
            data={"file": f},
            HTTP_X_CSRFTOKEN=self.csrf_token,
        )

    def test_omr_view_happy_path(self):
        fake_result = {
            "abc": "X:1\nT:Transcribed Score\nM:4/4\nL:1/4\nK:C\nc c | c c |",
            "failed_measures": [],
            "confidence_map": {1: 0.9, 2: 0.9},
            "failed_regions": [],
        }
        with patch("scores.views.run_omr", return_value=fake_result):
            response = self._post_file(_real_jpeg_bytes())
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn("abc", body)
        self.assertIn("failed_measures", body)
        self.assertIn("confidence_map", body)
        self.assertIn("failed_regions", body)
        self.assertTrue(body["abc"].startswith("X:1"))
        self.assertEqual(body["failed_measures"], [])

    def test_omr_view_unauthenticated(self):
        anon = Client(enforce_csrf_checks=False)
        response = anon.post("/api/v1/scores/omr/")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "AUTHENTICATION_REQUIRED")

    def test_omr_view_invalid_file(self):
        response = self._post_file(b"BOGUS DATA" + b"\x00" * 20)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "INVALID_FILE_TYPE")

    def test_omr_view_service_unavailable(self):
        with patch("scores.views.run_omr", side_effect=RuntimeError("roboflow_unavailable")):
            response = self._post_file(_real_jpeg_bytes())
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "OMR_SERVICE_UNAVAILABLE")

    def test_omr_view_requires_csrf(self):
        f = SimpleUploadedFile("score.jpg", _real_jpeg_bytes(), content_type="image/jpeg")
        response = self.client.post("/api/v1/scores/omr/", data={"file": f})
        self.assertEqual(response.status_code, 403)


# ---------------------------------------------------------------------------
# Active Learning upload
# ---------------------------------------------------------------------------

class ActiveLearningUploadTests(TestCase):
    @override_settings(ROBOFLOW_ACTIVE_LEARNING_URL="https://example.com/upload")
    @patch("scores.omr.urllib.request.urlopen", side_effect=OSError("connection refused"))
    def test_active_learning_upload_fire_and_forget(self, _mock):
        """A failing upload must be logged, never raised (AC-117)."""
        measures = [[
            {"class": "quarter_note", "x": 30, "y": 20, "width": 10, "height": 10, "confidence": 0.4},
        ]]
        with self.assertLogs("scores.omr", level="WARNING"):
            _upload_failed_crops(_real_jpeg_bytes(), measures, [1])
