import io
import json
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import cv2
import numpy as np
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from PIL import Image, ImageDraw

from .abc_converter import (
    UnsupportedScoreDetections,
    detections_to_abc,
    validate_prediction_payload,
)
from .abc_reader import read_abc
from .image_recognition import (
    ScoreImageRecognitionResult,
    ScoreImageUnrecognized,
    _call_roboflow_models,
    _merge_model_predictions,
    _validate_image,
    recognize_score_image,
)

ABC_SCORE = "X:1\nT:Escala\nM:4/4\nL:1/4\nK:C\nC D E F |"
RECOGNIZE_URL = "/api/v1/scores/recognize-image/"
REPORT_URL = "/api/v1/scores/recognition-reports/"
REQUEST_ID = "0123456789ab"
MODEL_OUTPUT = {
    "request_id": REQUEST_ID,
    "model_ids": {
        "notes": "sheet-music-player/13",
        "staves": "sheet-music-9gkme/3",
    },
    "model_responses": {
        "notes": {"predictions": [{"class": "quarter note"}]},
        "staves": {"predictions": [{"class": "staff"}]},
    },
    "combined_predictions": {"image_size": {"width": 20, "height": 20}, "predictions": []},
    "converter_preflight": {"status": "passed"},
}
RECOGNITION_RESULT = ScoreImageRecognitionResult(
    abc=ABC_SCORE,
    request_id=REQUEST_ID,
    model_output=MODEL_OUTPUT,
)


def image_upload(name="score.png", image_format="PNG"):
    image_buffer = io.BytesIO()
    Image.new("RGB", (20, 20), "white").save(image_buffer, format=image_format)
    return SimpleUploadedFile(name, image_buffer.getvalue(), content_type="image/png")


def synthetic_staff_image(note_positions=((100, 72), (150, 64))):
    image = Image.new("RGB", (400, 120), "white")
    draw = ImageDraw.Draw(image)
    for y in (40, 48, 56, 64, 72):
        draw.line((10, y, 390, y), fill="black", width=1)
    for x, y in note_positions:
        draw.ellipse((x - 6, y - 4, x + 6, y + 4), fill="black")
        draw.line((x + 4, y - 4, x + 4, 36), fill="black", width=1)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def synthetic_recognition_image(note_count=2):
    image = np.full((300, 1250), 255, dtype=np.uint8)
    for y in (100, 120, 140, 160, 180):
        cv2.line(image, (20, y), (1230, y), 0, 2)

    notes = [
        (100, 180, False, False),
        (370, 170, True, False),
        (1150, 160, False, True),
        (460, 180, False, False),
        (530, 160, False, False),
    ][:note_count]
    for x, y, flagged, dotted in notes:
        cv2.ellipse(image, (x, y), (11, 8), -20, 0, 360, 0, -1)
        cv2.line(image, (x + 10, y), (x + 10, 100), 0, 2)
        if flagged:
            cv2.polylines(
                image,
                [np.array([[x + 10, 100], [x + 18, 112], [x + 23, 128]])],
                False,
                0,
                5,
            )
        if dotted:
            cv2.circle(image, (x + 25, y - 10), 3, 0, -1)
    success, encoded = cv2.imencode(".png", image)
    if not success:
        raise AssertionError("Could not encode synthetic score image.")
    return encoded.tobytes()


def synthetic_two_staff_image():
    image = np.full((300, 400), 255, dtype=np.uint8)
    for y in (20, 40, 60, 80, 100, 180, 200, 220, 240, 260):
        cv2.line(image, (10, y), (390, y), 0, 2)
    for y in (100, 260):
        cv2.ellipse(image, (100, y), (11, 8), -20, 0, 360, 0, -1)
        cv2.line(image, (110, y), (110, y - 70), 0, 2)
    success, encoded = cv2.imencode(".png", image)
    if not success:
        raise AssertionError("Could not encode synthetic score image.")
    return encoded.tobytes()


def synthetic_note_prediction(class_name, box):
    x_min, y_min, x_max, y_max = box
    return prediction(
        class_name,
        (x_min + x_max) / 2,
        (y_min + y_max) / 2,
        x_min,
        y_min,
        x_max,
        y_max,
    )


def prediction(class_name, x_center, y_center, x_min, y_min, x_max, y_max):
    return {
        "class": class_name,
        "confidence": 0.9,
        "x_center": x_center,
        "y_center": y_center,
        "x_min": x_min,
        "y_min": y_min,
        "x_max": x_max,
        "y_max": y_max,
    }


@override_settings(ROBOFLOW_DEBUG_JSON_DIR="")
class ScoreImageRecognitionTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(
            email="image-omr@example.com",
            name="OMR User",
            password="correct-horse",
        )
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.csrf = self.client.get("/api/v1/csrf/").json()["csrfToken"]

    def post_image(self, image=None):
        return self.client.post(
            RECOGNIZE_URL,
            data={"image": image or image_upload()},
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    @patch("scores.views.recognize_score_image")
    def test_requires_authentication_before_processing(self, recognize):
        anonymous = Client(enforce_csrf_checks=True)
        csrf = anonymous.get("/api/v1/csrf/").json()["csrfToken"]
        response = anonymous.post(
            RECOGNIZE_URL,
            data={"image": image_upload()},
            HTTP_X_CSRFTOKEN=csrf,
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["code"], "AUTHENTICATION_REQUIRED")
        recognize.assert_not_called()

    @patch("scores.views.recognize_score_image", return_value=RECOGNITION_RESULT)
    def test_returns_editable_abc_from_valid_image(self, recognize):
        response = self.post_image()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "abc": ABC_SCORE,
                "request_id": REQUEST_ID,
                "model_output": MODEL_OUTPUT,
            },
        )
        recognize.assert_called_once()

    @patch("scores.image_recognition.convert_detections", return_value=(ABC_SCORE, []))
    @patch("scores.image_recognition._call_roboflow_models_with_artifact")
    def test_recognition_result_keeps_sanitized_model_outputs(self, infer, convert):
        artifact = {
            **MODEL_OUTPUT,
            "model_responses": {
                **MODEL_OUTPUT["model_responses"],
                "notes": {
                    "predictions": [{"class": "quarter note"}],
                    "api_key": "must-not-reach-browser",
                },
            },
        }

        def inference_result(image_bytes, request_id):
            self.assertTrue(image_bytes)
            return (
                MODEL_OUTPUT["combined_predictions"],
                {**artifact, "request_id": request_id},
            )

        infer.side_effect = inference_result

        result = recognize_score_image(image_upload())

        self.assertEqual(result.abc, ABC_SCORE)
        self.assertEqual(result.model_output["request_id"], result.request_id)
        self.assertEqual(
            result.model_output["model_responses"]["notes"]["api_key"],
            "[redacted]",
        )
        convert.assert_called_once()

    def post_report(self, image=None, include_image=True, **overrides):
        data = {
            "model_output": json.dumps(MODEL_OUTPUT),
            "request_id": REQUEST_ID,
            "recognized_abc": ABC_SCORE,
            "corrected_content": ABC_SCORE.replace("C D", "C E"),
            "corrected_format": "ABC",
            "comment": "El segundo tono se reconoció mal.",
        }
        if include_image:
            data["image"] = image or image_upload()
        data.update(overrides)
        return self.client.post(
            REPORT_URL,
            data=data,
            HTTP_X_CSRFTOKEN=self.csrf,
        )

    def test_saves_opt_in_report_package_without_calling_model(self):
        private_model_output = {
            **MODEL_OUTPUT,
            "model_responses": {
                **MODEL_OUTPUT["model_responses"],
                "notes": {
                    "predictions": [{"class": "quarter note"}],
                    "api_key": "must-not-be-saved",
                },
            },
        }
        with TemporaryDirectory() as report_dir:
            with override_settings(SCORE_RECOGNITION_REPORTS_DIR=report_dir):
                with patch("scores.image_recognition.InferenceHTTPClient") as inference_client:
                    response = self.post_report(model_output=json.dumps(private_model_output))

                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.json()["status"], "pending_manual_review")
                inference_client.assert_not_called()
                report_path = Path(report_dir) / response.json()["report_id"]
                report = json.loads((report_path / "report.json").read_text(encoding="utf-8"))
                model_output = json.loads(
                    (report_path / "model_output.json").read_text(encoding="utf-8")
                )
                self.assertEqual(
                    (report_path / "score-image.png").read_bytes(),
                    image_upload().read(),
                )

        self.assertEqual(report["schema"], "notara.score-recognition-report")
        self.assertEqual(report["schema_version"], "1.0")
        self.assertEqual(report["recognized_abc"], ABC_SCORE)
        self.assertEqual(report["corrected_score"]["format"], "ABC")
        self.assertEqual(
            report["corrected_score"]["content"],
            ABC_SCORE.replace("C D", "C E"),
        )
        self.assertEqual(report["user_comment"], "El segundo tono se reconoció mal.")
        self.assertEqual(report["review_status"], "pending_manual_review")
        self.assertFalse(report["training_eligible"])
        self.assertEqual(model_output["request_id"], REQUEST_ID)
        self.assertEqual(
            model_output["model_responses"]["notes"]["api_key"],
            "[redacted]",
        )

    def test_report_requires_authentication_and_csrf(self):
        data = {
            "image": image_upload(),
            "model_output": json.dumps(MODEL_OUTPUT),
            "request_id": REQUEST_ID,
            "recognized_abc": ABC_SCORE,
            "corrected_content": ABC_SCORE,
            "corrected_format": "ABC",
            "comment": "",
        }
        anonymous = Client(enforce_csrf_checks=True)
        csrf = anonymous.get("/api/v1/csrf/").json()["csrfToken"]

        with TemporaryDirectory() as report_dir:
            with override_settings(SCORE_RECOGNITION_REPORTS_DIR=report_dir):
                unauthenticated = anonymous.post(
                    REPORT_URL,
                    data=data,
                    HTTP_X_CSRFTOKEN=csrf,
                )
                missing_csrf = Client(enforce_csrf_checks=True)
                missing_csrf.force_login(self.user)
                csrf_failure = missing_csrf.post(REPORT_URL, data=data)

            self.assertEqual(unauthenticated.status_code, 401)
            self.assertEqual(unauthenticated.json()["code"], "AUTHENTICATION_REQUIRED")
            self.assertEqual(csrf_failure.status_code, 403)
            self.assertEqual(list(Path(report_dir).glob("*/report.json")), [])

    def test_rejects_mismatched_or_invalid_model_output_without_saving_report(self):
        with TemporaryDirectory() as report_dir:
            with override_settings(SCORE_RECOGNITION_REPORTS_DIR=report_dir):
                response = self.post_report(model_output="[]")

            self.assertEqual(response.status_code, 400)
            self.assertEqual(
                list(Path(report_dir).glob("*/report.json")),
                [],
            )

    def test_rejects_oversized_report_fields_without_saving_report(self):
        oversized_model_output = json.dumps(MODEL_OUTPUT) + (" " * (2 * 1024 * 1024))
        invalid_fields = {
            "model_output": oversized_model_output,
            "request_id": "fedcba987654",
            "recognized_abc": "x" * 1001,
            "corrected_content": "x" * 1001,
            "comment": "x" * 1001,
        }
        with TemporaryDirectory() as report_dir:
            with override_settings(SCORE_RECOGNITION_REPORTS_DIR=report_dir):
                for field, value in invalid_fields.items():
                    with self.subTest(field=field):
                        response = self.post_report(**{field: value})
                        self.assertEqual(response.status_code, 400)
                        self.assertEqual(
                            list(Path(report_dir).glob("*/report.json")),
                            [],
                        )

    def test_rejects_report_without_image(self):
        with TemporaryDirectory() as report_dir:
            with override_settings(SCORE_RECOGNITION_REPORTS_DIR=report_dir):
                response = self.post_report(include_image=False)

            self.assertEqual(response.status_code, 400)

    @patch("scores.image_recognition._call_roboflow_models")
    def test_rejects_non_image_upload_before_recognition(self, infer):
        response = self.post_image(
            SimpleUploadedFile("not-an-image.png", b"not an image", content_type="image/png")
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["code"], "SCORE_IMAGE_INVALID")
        infer.assert_not_called()

    @override_settings(SCORE_IMAGE_MAX_BYTES=10)
    @patch("scores.image_recognition._call_roboflow_models")
    def test_rejects_oversized_image_before_recognition(self, infer):
        response = self.post_image()

        self.assertEqual(response.status_code, 413)
        self.assertEqual(response.json()["code"], "SCORE_IMAGE_TOO_LARGE")
        infer.assert_not_called()

    @patch(
        "scores.views.recognize_score_image",
        return_value=ScoreImageRecognitionResult(
            abc="not ABC",
            request_id=REQUEST_ID,
            model_output=MODEL_OUTPUT,
        ),
    )
    def test_rejects_output_that_is_not_a_valid_abc_document(self, recognize):
        response = self.post_image()

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["code"], "IMAGE_NOT_RECOGNIZED")
        recognize.assert_called_once()

    @patch(
        "scores.views.recognize_score_image",
        return_value=ScoreImageRecognitionResult(
            abc=f"{ABC_SCORE}\n{'x' * 1000}",
            request_id=REQUEST_ID,
            model_output=MODEL_OUTPUT,
        ),
    )
    def test_rejects_recognition_output_over_editor_limit(self, recognize):
        response = self.post_image()

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["code"], "IMAGE_NOT_RECOGNIZED")
        recognize.assert_called_once()

    @override_settings(
        ROBOFLOW_API_KEY="",
        ROBOFLOW_NOTES_MODEL_ID="",
        ROBOFLOW_STAVES_MODEL_ID="",
    )
    @patch("scores.image_recognition.InferenceHTTPClient")
    def test_reports_unavailable_when_models_are_not_configured(self, inference_client):
        response = self.post_image()

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "IMAGE_RECOGNITION_UNAVAILABLE")
        inference_client.assert_not_called()

    @override_settings(
        ROBOFLOW_API_KEY="test-secret",
        ROBOFLOW_NOTES_MODEL_ID="sheet-music-player/13",
        ROBOFLOW_STAVES_MODEL_ID="sheet-music-9gkme/3",
    )
    @patch("scores.image_recognition.InferenceHTTPClient")
    def test_runs_both_models_on_the_same_image_using_header_auth(self, inference_client_class):
        inference_client = inference_client_class.return_value
        inference_client.infer.side_effect = [
            {"predictions": [{"class": "quarter note", "x": 10, "y": 10, "width": 4, "height": 4}]},
            {"predictions": [{"class": "staff", "x": 10, "y": 10, "width": 18, "height": 4}]},
        ]

        with self.assertLogs("scores.image_recognition", level="INFO") as captured_logs:
            result = _call_roboflow_models(_validate_image(image_upload()))

        inference_client_class.assert_called_once_with(
            api_url="https://serverless.roboflow.com",
            api_key="test-secret",
        )
        configuration = inference_client.configure.call_args.args[0]
        self.assertEqual(configuration.api_key_transport, "header")
        self.assertEqual(inference_client.infer.call_count, 2)
        first_call, second_call = inference_client.infer.call_args_list
        self.assertEqual(first_call.kwargs["model_id"], "sheet-music-player/13")
        self.assertEqual(second_call.kwargs["model_id"], "sheet-music-9gkme/3")
        self.assertIs(first_call.args[0], second_call.args[0])
        self.assertEqual(result["image_size"], {"width": 20, "height": 20})
        self.assertEqual(
            [prediction["class"] for prediction in result["predictions"]],
            ["quarter note", "staff"],
        )
        self.assertIn("roboflow_model_response_received", "\n".join(captured_logs.output))
        self.assertIn("roboflow_converter_preflight_passed", "\n".join(captured_logs.output))

    @override_settings(
        ROBOFLOW_API_KEY="test-secret",
        ROBOFLOW_NOTES_MODEL_ID="sheet-music-player/13",
        ROBOFLOW_STAVES_MODEL_ID="sheet-music-9gkme/3",
    )
    @patch("scores.image_recognition.InferenceHTTPClient")
    def test_saves_model_and_combined_json_before_converter(self, inference_client_class):
        inference_client = inference_client_class.return_value
        inference_client.infer.side_effect = [
            {
                "predictions": [
                    {"class": "quarter note", "x": 10, "y": 10, "width": 4, "height": 4}
                ],
                "api_key": "do-not-save-this",
            },
            {"predictions": [{"class": "staff", "x": 10, "y": 10, "width": 18, "height": 4}]},
        ]

        with TemporaryDirectory() as debug_dir:
            with override_settings(ROBOFLOW_DEBUG_JSON_DIR=debug_dir):
                result = _call_roboflow_models(_validate_image(image_upload()))

            artifact_paths = list(Path(debug_dir).glob("roboflow-*.json"))
            self.assertEqual(len(artifact_paths), 1)
            artifact_text = artifact_paths[0].read_text(encoding="utf-8")
            artifact = json.loads(artifact_text)

        self.assertNotIn("do-not-save-this", artifact_text)
        self.assertEqual(artifact["model_responses"]["notes"]["api_key"], "[redacted]")
        self.assertEqual(artifact["converter_preflight"]["status"], "passed")
        self.assertEqual(
            artifact["combined_predictions"]["predictions"],
            result["predictions"],
        )

    @override_settings(
        ROBOFLOW_API_KEY="test-secret",
        ROBOFLOW_NOTES_MODEL_ID="sheet-music-player/13",
        ROBOFLOW_STAVES_MODEL_ID="sheet-music-9gkme/3",
    )
    @patch("scores.image_recognition.InferenceHTTPClient")
    def test_saves_preflight_rejection_reason_for_inspection(self, inference_client_class):
        inference_client = inference_client_class.return_value
        inference_client.infer.side_effect = [
            {"predictions": [{"class": "noteheadBlack", "x": 10, "y": 10, "width": 4, "height": 4}]},
            {"predictions": [{"class": "staff", "x": 10, "y": 10, "width": 18, "height": 4}]},
        ]

        with TemporaryDirectory() as debug_dir:
            with override_settings(ROBOFLOW_DEBUG_JSON_DIR=debug_dir):
                with self.assertRaises(ScoreImageUnrecognized):
                    _call_roboflow_models(_validate_image(image_upload()))

            artifact_paths = list(Path(debug_dir).glob("roboflow-*.json"))
            self.assertEqual(len(artifact_paths), 1)
            artifact = json.loads(artifact_paths[0].read_text(encoding="utf-8"))

        self.assertEqual(artifact["converter_preflight"]["status"], "rejected")
        self.assertEqual(
            artifact["converter_preflight"]["reason"],
            "unsupported note duration",
        )

    def test_merges_and_normalizes_predictions_and_filters_time_signatures(self):
        merged = _merge_model_predictions(
            {
                "predictions": [
                    {"class": "quarter note", "x": 50, "y": 60, "width": 12, "height": 8}
                ]
            },
            {
                "predictions": [
                    {"class": "staff", "x": 200, "y": 50, "width": 200, "height": 40},
                    {
                        "class": "time-signature-4/4",
                        "x": 130,
                        "y": 50,
                        "width": 10,
                        "height": 20,
                    },
                    {
                        "class": "time-signature-3/4",
                        "x": 131,
                        "y": 50,
                        "width": 10,
                        "height": 20,
                    },
                ]
            },
            (400, 120),
        )

        self.assertEqual(
            [prediction["class"] for prediction in merged["predictions"]],
            ["quarter note", "staff", "time-signature-4/4"],
        )
        note = merged["predictions"][0]
        self.assertEqual((note["x_min"], note["x_max"]), (44, 56))
        self.assertEqual((note["x_center"], note["y_center"]), (50, 60))

    def test_rejects_time_signatures_when_no_staff_detection_is_available(self):
        with self.assertRaises(ScoreImageUnrecognized):
            _merge_model_predictions(
                {"predictions": []},
                {
                    "predictions": [
                        {
                            "class": "time-signature-4/4",
                            "x": 20,
                            "y": 10,
                            "width": 8,
                            "height": 12,
                        }
                    ]
                },
                (100, 40),
            )

    def test_converter_preflight_rejects_note_classes_without_duration(self):
        with self.assertRaisesRegex(UnsupportedScoreDetections, "unsupported note duration"):
            validate_prediction_payload(
                {"predictions": [{"class": "noteheadBlack"}]}
            )

    def test_converter_preflight_accepts_image_duration_note_classes(self):
        result = validate_prediction_payload(
            {
                "predictions": [
                    {
                        "class": "music-note",
                        "x": 100,
                        "y": 147.5,
                        "width": 25,
                        "height": 85,
                    }
                ]
            }
        )

        self.assertEqual(result["duration_inferred_from_image_count"], 1)
        self.assertEqual(result["note_count"], 1)

    def test_converts_note_detections_using_staff_position_and_duration_class(self):
        payload = {
            "image_size": {"width": 1250, "height": 300},
            "predictions": [
                synthetic_note_prediction("quarter note - in line", (88, 105, 113, 190)),
                synthetic_note_prediction("eighth note - in line", (358, 95, 398, 180)),
            ],
        }

        abc = detections_to_abc(payload, synthetic_recognition_image())

        self.assertEqual(
            abc,
            "X:1\nT:Partitura reconocida\nM:4/4\nL:1/16\nK:C\nE4 F2 |]",
        )
        reading = read_abc(abc)
        self.assertEqual([event.midi for event in reading.notes], [64, 65])
        self.assertEqual(
            [event.duration for event in reading.notes],
            [Fraction(1), Fraction(1, 2)],
        )

    def test_infers_music_note_duration_from_image(self):
        payload = {
            "predictions": [
                synthetic_note_prediction("music-note", (88, 105, 113, 190)),
                synthetic_note_prediction("music-note", (358, 95, 398, 180)),
                synthetic_note_prediction("music-note", (1138, 85, 1163, 170)),
            ],
        }

        abc = detections_to_abc(payload, synthetic_recognition_image(note_count=3))
        reading = read_abc(abc)

        self.assertEqual(
            abc,
            "X:1\nT:Partitura reconocida\nM:4/4\nL:1/16\nK:C\nE4 F2 G6 |]",
        )
        self.assertEqual([event.midi for event in reading.notes], [64, 65, 67])
        self.assertEqual(
            [event.duration for event in reading.notes],
            [Fraction(1), Fraction(1, 2), Fraction(3, 2)],
        )

    def test_builds_each_staff_measure_independently(self):
        payload = {
            "predictions": [
                synthetic_note_prediction("music-note", (88, 25, 113, 110)),
                synthetic_note_prediction("music-note", (88, 185, 113, 270)),
            ],
        }

        abc = detections_to_abc(payload, synthetic_two_staff_image())

        self.assertEqual(
            abc,
            "X:1\nT:Partitura reconocida\nM:4/4\nL:1/16\nK:C\nE4\nE4 |]",
        )

    def test_rejects_when_too_few_note_detections_can_be_analyzed(self):
        predictions = [
            synthetic_note_prediction("music-note", (88, 105, 113, 190)),
            synthetic_note_prediction("music-note", (358, 95, 398, 180)),
        ]
        predictions.extend(
            synthetic_note_prediction("music-note", (700, 220, 725, 280))
            for _ in range(8)
        )

        with self.assertRaisesRegex(
            UnsupportedScoreDetections,
            "Could analyze only 2 of 10 note detections",
        ):
            detections_to_abc(
                {"predictions": predictions},
                synthetic_recognition_image(),
            )

    @override_settings(
        ROBOFLOW_API_KEY="test-secret",
        ROBOFLOW_NOTES_MODEL_ID="sheet-music-player/13",
        ROBOFLOW_STAVES_MODEL_ID="sheet-music-9gkme/3",
    )
    @patch("scores.image_recognition.InferenceHTTPClient")
    def test_api_merges_both_models_and_returns_converted_abc(self, inference_client_class):
        inference_client = inference_client_class.return_value
        inference_client.infer.side_effect = [
            {
                "predictions": [
                    {
                        "class": "music-note",
                        "x": 100.5,
                        "y": 147.5,
                        "width": 25,
                        "height": 85,
                    },
                    {
                        "class": "music-note",
                        "x": 378,
                        "y": 137.5,
                        "width": 40,
                        "height": 85,
                    },
                ]
            },
            {
                "predictions": [
                    {"class": "stave-line", "x": 625, "y": 140, "width": 1210, "height": 80}
                ]
            },
        ]
        image = SimpleUploadedFile(
            "staff.png",
            synthetic_recognition_image(),
            content_type="image/png",
        )

        response = self.post_image(image)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["abc"],
            "X:1\nT:Partitura reconocida\nM:4/4\nL:1/16\nK:C\nE4 F2 |]",
        )
        self.assertEqual(inference_client.infer.call_count, 2)

    def test_rejects_detection_json_without_five_line_staff(self):
        payload = {"predictions": [prediction("quarter note", 10, 10, 5, 5, 15, 15)]}

        with self.assertRaises(UnsupportedScoreDetections):
            detections_to_abc(payload, image_upload().read())

    def test_rejects_model_output_that_omits_visible_noteheads(self):
        payload = {
            "image_size": {"width": 1250, "height": 300},
            "predictions": [
                synthetic_note_prediction("quarter note", (88, 105, 113, 190)),
                synthetic_note_prediction("quarter note", (358, 95, 398, 180)),
            ],
        }

        with self.assertRaisesRegex(UnsupportedScoreDetections, "omit too many noteheads"):
            detections_to_abc(payload, synthetic_recognition_image(note_count=5))

