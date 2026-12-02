import json
import logging
import math
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from django.conf import settings
from inference_sdk import InferenceConfiguration, InferenceHTTPClient
from inference_sdk.http.errors import HTTPClientError, RetryError
from PIL import Image, UnidentifiedImageError
from requests.exceptions import RequestException

from .abc_converter import (
    UnsupportedScoreDetections,
    convert_detections,
    validate_prediction_payload,
)

logger = logging.getLogger(__name__)

SUPPORTED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
ROBOFLOW_API_URL = "https://serverless.roboflow.com"
MODEL_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]+/\d+$")
TIME_SIGNATURE_PATTERN = re.compile(r"^time-signature(?:-|$)")
SENSITIVE_DEBUG_KEY_PATTERN = re.compile(
    r"api[_-]?key|authorization|token|secret|password|credential",
    re.IGNORECASE,
)
OMIT_DEBUG_KEYS = {
    "annotated_image",
    "encoded_image",
    "image",
    "image_base64",
    "image_data",
    "input",
    "input_data",
    "input_image",
    "visualization",
}
MAX_DEBUG_JSON_BYTES = 5 * 1024 * 1024


class InvalidScoreImage(Exception):
    pass


class ScoreImageTooLarge(Exception):
    pass


class RoboflowUnavailable(Exception):
    pass


class ScoreImageUnrecognized(Exception):
    pass


@dataclass(frozen=True)
class ScoreImageRecognitionResult:
    abc: str
    request_id: str
    model_output: dict


def _validate_image(upload) -> bytes:
    if upload.size <= 0:
        raise InvalidScoreImage
    if upload.size > settings.SCORE_IMAGE_MAX_BYTES:
        raise ScoreImageTooLarge
    try:
        with Image.open(upload) as image:
            if image.format not in SUPPORTED_IMAGE_FORMATS:
                raise InvalidScoreImage
            width, height = image.size
            if width <= 0 or height <= 0 or width * height > settings.SCORE_IMAGE_MAX_PIXELS:
                raise InvalidScoreImage
            image.verify()
        upload.seek(0)
        contents = upload.read(settings.SCORE_IMAGE_MAX_BYTES + 1)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        raise InvalidScoreImage from None
    if len(contents) > settings.SCORE_IMAGE_MAX_BYTES:
        raise ScoreImageTooLarge
    return contents


def _response_predictions(response: object) -> list[dict]:
    if not isinstance(response, dict) or not isinstance(response.get("predictions"), list):
        raise ScoreImageUnrecognized("predictions array missing")

    normalized_predictions = []
    for prediction in response["predictions"]:
        if not isinstance(prediction, dict):
            raise ScoreImageUnrecognized("invalid prediction")

        class_name = prediction.get("class", prediction.get("class_name"))
        if not isinstance(class_name, str) or not class_name.strip():
            raise ScoreImageUnrecognized("prediction class missing")

        try:
            if all(key in prediction for key in ("x_min", "y_min", "x_max", "y_max")):
                x_min, y_min, x_max, y_max = (
                    float(prediction[key])
                    for key in ("x_min", "y_min", "x_max", "y_max")
                )
            elif all(key in prediction for key in ("x", "y", "width", "height")):
                center_x, center_y, width, height = (
                    float(prediction[key])
                    for key in ("x", "y", "width", "height")
                )
                x_min, x_max = center_x - width / 2, center_x + width / 2
                y_min, y_max = center_y - height / 2, center_y + height / 2
            elif all(key in prediction for key in ("x_center", "y_center", "width", "height")):
                center_x, center_y, width, height = (
                    float(prediction[key])
                    for key in ("x_center", "y_center", "width", "height")
                )
                x_min, x_max = center_x - width / 2, center_x + width / 2
                y_min, y_max = center_y - height / 2, center_y + height / 2
            else:
                raise ScoreImageUnrecognized("prediction bounding box missing")
        except (TypeError, ValueError):
            raise ScoreImageUnrecognized("prediction bounding box is not numeric") from None

        coordinates = (x_min, y_min, x_max, y_max)
        if (
            not all(math.isfinite(value) for value in coordinates)
            or x_max <= x_min
            or y_max <= y_min
        ):
            raise ScoreImageUnrecognized("prediction bounding box is invalid")

        normalized = {
            "class": class_name.strip(),
            "x_min": x_min,
            "y_min": y_min,
            "x_max": x_max,
            "y_max": y_max,
            "x_center": (x_min + x_max) / 2,
            "y_center": (y_min + y_max) / 2,
            "width": x_max - x_min,
            "height": y_max - y_min,
        }
        confidence = prediction.get("confidence")
        if confidence is not None:
            try:
                confidence = float(confidence)
            except (TypeError, ValueError):
                raise ScoreImageUnrecognized("prediction confidence is not numeric") from None
            if not math.isfinite(confidence):
                raise ScoreImageUnrecognized("prediction confidence is invalid")
            normalized["confidence"] = confidence
        normalized_predictions.append(normalized)
    return normalized_predictions


def _is_staff_prediction(prediction: dict) -> bool:
    label = prediction["class"].lower().replace("_", "-").replace(" ", "-")
    return "staff" in label or "stave" in label


def _is_time_signature_prediction(prediction: dict) -> bool:
    label = prediction["class"].strip().lower().replace("_", "-").replace(" ", "-")
    return TIME_SIGNATURE_PATTERN.match(label) is not None


def _time_signature_is_in_staff_margin(prediction: dict, staff_predictions: list[dict]) -> bool:
    if not staff_predictions:
        raise ScoreImageUnrecognized("time signature has no staff detection")

    center_x = prediction["x_center"]
    center_y = prediction["y_center"]

    def staff_distance(staff: dict) -> tuple[float, float]:
        if center_y < staff["y_min"]:
            vertical_gap = staff["y_min"] - center_y
        elif center_y > staff["y_max"]:
            vertical_gap = center_y - staff["y_max"]
        else:
            vertical_gap = 0.0
        staff_center_y = (staff["y_min"] + staff["y_max"]) / 2
        return vertical_gap, abs(center_y - staff_center_y)

    staff = min(staff_predictions, key=staff_distance)
    staff_width = staff["x_max"] - staff["x_min"]
    horizontal_position = (center_x - staff["x_min"]) / staff_width
    return 0 <= horizontal_position <= 0.15


def _sanitize_debug_value(value: object, key: str = "") -> object:
    if SENSITIVE_DEBUG_KEY_PATTERN.search(key):
        return "[redacted]"
    if key.lower() in OMIT_DEBUG_KEYS:
        return "[omitted]"
    if isinstance(value, dict):
        return {
            str(child_key): _sanitize_debug_value(child_value, str(child_key))
            for child_key, child_value in value.items()
        }
    if isinstance(value, list):
        return [_sanitize_debug_value(item, key) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        if isinstance(value, str) and len(value) > 2_048:
            return "[omitted long value]"
        return value
    return f"[unsupported value: {type(value).__name__}]"


def _write_debug_artifact(request_id: str, payload: dict) -> str | None:
    debug_dir = settings.ROBOFLOW_DEBUG_JSON_DIR
    if not debug_dir:
        return None

    directory = Path(debug_dir)
    artifact_path = directory / f"roboflow-{request_id}.json"
    temporary_path = artifact_path.with_suffix(".json.tmp")
    try:
        directory.mkdir(parents=True, exist_ok=True)
        serialized = json.dumps(
            _sanitize_debug_value(payload),
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        )
        if len(serialized.encode("utf-8")) > MAX_DEBUG_JSON_BYTES:
            raise ValueError("debug JSON exceeds the 5 MiB limit")
        with temporary_path.open("x", encoding="utf-8") as artifact_file:
            artifact_file.write(serialized)
        os.replace(temporary_path, artifact_path)
    except (OSError, TypeError, ValueError) as exc:
        try:
            temporary_path.unlink()
        except FileNotFoundError:
            pass
        logger.error(
            "roboflow_debug_artifact_failed request_id=%s error_type=%s",
            request_id,
            type(exc).__name__,
        )
        return None

    logger.info(
        "roboflow_debug_artifact_saved request_id=%s path=%s",
        request_id,
        artifact_path,
    )
    return str(artifact_path)


def _log_model_response(request_id: str, role: str, model_id: str, response: object) -> None:
    prediction_count = None
    class_counts = {}
    if isinstance(response, dict) and isinstance(response.get("predictions"), list):
        predictions = response["predictions"]
        prediction_count = len(predictions)
        for prediction in predictions:
            if not isinstance(prediction, dict):
                continue
            class_name = prediction.get("class", prediction.get("class_name"))
            if isinstance(class_name, str):
                class_counts[class_name] = class_counts.get(class_name, 0) + 1

    logger.info(
        "roboflow_model_response_received request_id=%s role=%s model_id=%s "
        "prediction_count=%s class_counts=%s",
        request_id,
        role,
        model_id,
        prediction_count if prediction_count is not None else "invalid",
        json.dumps(class_counts, ensure_ascii=False, sort_keys=True),
    )


def _infer_model(client, image: Image.Image, model_id: str, role: str, request_id: str) -> object:
    logger.info(
        "roboflow_model_request_started request_id=%s role=%s model_id=%s",
        request_id,
        role,
        model_id,
    )
    try:
        response = client.infer(image, model_id=model_id)
    except (HTTPClientError, RetryError, RequestException) as exc:
        status_code = getattr(exc, "status_code", None)
        logger.error(
            "roboflow_model_request_failed request_id=%s role=%s model_id=%s "
            "error_type=%s status_code=%s",
            request_id,
            role,
            model_id,
            type(exc).__name__,
            status_code if status_code is not None else "unavailable",
        )
        raise RoboflowUnavailable from None

    _log_model_response(request_id, role, model_id, response)
    return response


def _merge_model_predictions(
    notes_response: object,
    staves_response: object,
    image_size: tuple[int, int],
) -> dict:
    note_predictions = _response_predictions(notes_response)
    staff_predictions = _response_predictions(staves_response)
    staff_detections = [
        prediction for prediction in staff_predictions if _is_staff_prediction(prediction)
    ]
    merged_predictions = note_predictions + staff_predictions

    filtered_predictions = []
    for prediction in merged_predictions:
        if (
            _is_time_signature_prediction(prediction)
            and not _time_signature_is_in_staff_margin(prediction, staff_detections)
        ):
            continue
        filtered_predictions.append(prediction)

    return {
        "image_size": {"width": image_size[0], "height": image_size[1]},
        "predictions": filtered_predictions,
    }


def _call_roboflow_models_with_artifact(
    image_bytes: bytes,
    request_id: str | None = None,
) -> tuple[dict, dict]:
    request_id = request_id or uuid.uuid4().hex[:12]
    notes_model_id = settings.ROBOFLOW_NOTES_MODEL_ID
    staves_model_id = settings.ROBOFLOW_STAVES_MODEL_ID
    if (
        not settings.ROBOFLOW_API_KEY
        or not MODEL_ID_PATTERN.fullmatch(notes_model_id)
        or not MODEL_ID_PATTERN.fullmatch(staves_model_id)
    ):
        logger.error(
            "roboflow_configuration_invalid request_id=%s api_key_configured=%s "
            "notes_model_valid=%s staves_model_valid=%s",
            request_id,
            bool(settings.ROBOFLOW_API_KEY),
            bool(MODEL_ID_PATTERN.fullmatch(notes_model_id)),
            bool(MODEL_ID_PATTERN.fullmatch(staves_model_id)),
        )
        raise RoboflowUnavailable

    client = InferenceHTTPClient(
        api_url=ROBOFLOW_API_URL,
        api_key=settings.ROBOFLOW_API_KEY,
    )
    client.configure(InferenceConfiguration(api_key_transport="header"))
    logger.info(
        "roboflow_client_configured request_id=%s api_url=%s",
        request_id,
        ROBOFLOW_API_URL,
    )

    with Image.open(BytesIO(image_bytes)) as source_image:
        image = source_image.convert("RGB")
        image_size = image.size
        notes_response = _infer_model(client, image, notes_model_id, "notes", request_id)
        staves_response = _infer_model(client, image, staves_model_id, "staves", request_id)

    artifact = {
        "request_id": request_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "image_size": {"width": image_size[0], "height": image_size[1]},
        "model_ids": {"notes": notes_model_id, "staves": staves_model_id},
        "model_responses": {
            "notes": notes_response,
            "staves": staves_response,
        },
    }
    try:
        merged = _merge_model_predictions(notes_response, staves_response, image_size)
    except ScoreImageUnrecognized as exc:
        artifact["merge"] = {"status": "rejected", "reason": str(exc)}
        artifact_path = _write_debug_artifact(request_id, artifact)
        logger.error(
            "roboflow_merge_rejected request_id=%s reason=%s debug_json=%s",
            request_id,
            exc,
            artifact_path or "not_saved",
        )
        raise

    artifact["merge"] = {
        "status": "succeeded",
        "prediction_count": len(merged["predictions"]),
    }
    artifact["combined_predictions"] = merged
    try:
        preflight = validate_prediction_payload(merged)
    except UnsupportedScoreDetections as exc:
        artifact["converter_preflight"] = {"status": "rejected", "reason": str(exc)}
        artifact_path = _write_debug_artifact(request_id, artifact)
        logger.error(
            "roboflow_converter_preflight_rejected request_id=%s reason=%s debug_json=%s",
            request_id,
            exc,
            artifact_path or "not_saved",
        )
        raise ScoreImageUnrecognized from None

    artifact["converter_preflight"] = {"status": "passed", **preflight}
    artifact_path = _write_debug_artifact(request_id, artifact)
    logger.info(
        "roboflow_converter_preflight_passed request_id=%s note_count=%s rest_count=%s "
        "image_duration_count=%s duration_classes=%s debug_json=%s",
        request_id,
        preflight["note_count"],
        preflight["rest_count"],
        preflight["duration_inferred_from_image_count"],
        json.dumps(preflight["duration_classes"], ensure_ascii=False, sort_keys=True),
        artifact_path or "not_saved",
    )
    return merged, artifact


def _call_roboflow_models(image_bytes: bytes, request_id: str | None = None) -> dict:
    merged, _ = _call_roboflow_models_with_artifact(image_bytes, request_id=request_id)
    return merged


def recognize_score_image(upload) -> ScoreImageRecognitionResult:
    image_bytes = _validate_image(upload)
    request_id = uuid.uuid4().hex[:12]
    logger.info("score_image_processing_started request_id=%s", request_id)
    output, artifact = _call_roboflow_models_with_artifact(
        image_bytes,
        request_id=request_id,
    )
    logger.info("abc_conversion_started request_id=%s", request_id)
    try:
        abc, warnings = convert_detections(output, image_bytes)
    except UnsupportedScoreDetections as exc:
        logger.error(
            "abc_conversion_rejected request_id=%s reason=%s",
            request_id,
            exc,
        )
        raise ScoreImageUnrecognized from None
    for warning in warnings:
        logger.warning(
            "abc_conversion_warning request_id=%s warning=%s",
            request_id,
            warning,
        )
    logger.info(
        "abc_conversion_succeeded request_id=%s abc_characters=%s",
        request_id,
        len(abc),
    )
    model_output = _sanitize_debug_value(artifact)
    if not isinstance(model_output, dict):
        raise ScoreImageUnrecognized("model output is invalid")
    return ScoreImageRecognitionResult(
        abc=abc,
        request_id=request_id,
        model_output=model_output,
    )
