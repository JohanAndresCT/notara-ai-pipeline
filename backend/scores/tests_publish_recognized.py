"""US-025 / HU25: publish a recognized score through the normal publication flow.

Recognition is mocked (no Roboflow call); publication uses the real US-004 endpoint.
"""
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings

from .image_recognition import ScoreImageRecognitionResult
from .models import Score
from .tests_image_recognition import image_upload

RECOGNIZE_URL = "/api/v1/scores/recognize-image/"
SCORES_URL = "/api/v1/scores/"
RECOGNIZED_ABC = "X:1\nT:Partitura reconocida\nM:4/4\nL:1/16\nK:C\nC4 C4 G4 G4 | A4 A4 G8 |]"
RESULT = ScoreImageRecognitionResult(
    abc=RECOGNIZED_ABC,
    request_id="0123456789ab",
    model_output={"request_id": "0123456789ab", "model_responses": {}},
)


@override_settings(ROBOFLOW_DEBUG_JSON_DIR="")
class PublishRecognizedScoreTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            email="publish-omr@example.com", name="Publisher", password="correct-horse"
        )
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.csrf = self.client.get("/api/v1/csrf/").json()["csrfToken"]

    def recognize(self):
        with patch("scores.views.recognize_score_image", return_value=RESULT):
            response = self.client.post(
                RECOGNIZE_URL, data={"image": image_upload()}, HTTP_X_CSRFTOKEN=self.csrf
            )
        self.assertEqual(response.status_code, 200)
        return response.json()["abc"]

    def publish(self, **overrides):
        payload = {
            "title": "Estrellita",
            "instrument": "Piano",
            "description": "Reconocida desde una foto y corregida.",
            "format": Score.Format.ABC,
            "content": self.recognize(),
            **overrides,
        }
        return self.client.post(
            SCORES_URL, data=payload, content_type="application/json", HTTP_X_CSRFTOKEN=self.csrf
        )

    def test_corrected_draft_publishes_as_ordinary_score(self):
        # AC-131: one ordinary score through the existing endpoint, owned by the user.
        edited = self.recognize().replace("T:Partitura reconocida", "T:Estrellita")
        response = self.publish(content=edited)

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(Score.objects.count(), 1)
        score = Score.objects.get()
        self.assertEqual(score.owner, self.user)
        self.assertEqual(score.content, edited)
        self.assertEqual(score.score_format, Score.Format.ABC)

    def test_publication_attaches_no_recognition_data(self):
        # AC-132: no image, model output or request id leaks into the public score.
        response = self.publish()
        self.assertEqual(response.status_code, 201, response.content)
        body = response.content.decode()
        for leaked in ("model_output", "request_id", "0123456789ab", "model_responses"):
            self.assertNotIn(leaked, body)

    def test_existing_validation_still_applies(self):
        # BR-036: missing metadata or invalid ABC is rejected and nothing is published.
        self.assertEqual(self.publish(title="").status_code, 400)
        self.assertEqual(self.publish(content="no es ABC").status_code, 400)
        self.assertEqual(Score.objects.count(), 0)

    def test_recognition_alone_never_publishes(self):
        # BR-037: recognition returns a draft only.
        self.recognize()
        self.assertEqual(Score.objects.count(), 0)
