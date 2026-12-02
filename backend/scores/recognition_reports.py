import hashlib
import json
import logging
import os
import re
import shutil
import uuid
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from django.conf import settings
from PIL import Image

from .image_recognition import (
    InvalidScoreImage,
    _sanitize_debug_value,
    _validate_image,
)

logger = logging.getLogger(__name__)

REPORT_SCHEMA_VERSION = "1.0"
MAX_MODEL_OUTPUT_BYTES = 2 * 1024 * 1024
MAX_REPORT_TEXT_CHARS = 1000
REQUEST_ID_PATTERN = re.compile(r"^[0-9a-f]{12}$")
IMAGE_SUFFIXES = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
IMAGE_MIME_TYPES = {
    "JPEG": "image/jpeg",
    "PNG": "image/png",
    "WEBP": "image/webp",
}


class InvalidRecognitionReport(Exception):
    pass


class RecognitionReportStorageError(Exception):
    pass


def save_recognition_report(
    *,
    image_upload,
    model_output_json: str,
    request_id: str,
    recognized_abc: str,
    corrected_content: str,
    corrected_format: str,
    comment: str,
) -> str:
    if not isinstance(model_output_json, str):
        raise InvalidRecognitionReport("Model output must be JSON.")
    try:
        model_output_bytes = model_output_json.encode("utf-8")
    except UnicodeEncodeError:
        raise InvalidRecognitionReport("Model output must be valid UTF-8 JSON.") from None
    if len(model_output_bytes) > MAX_MODEL_OUTPUT_BYTES:
        raise InvalidRecognitionReport("Model output exceeds the 2 MiB limit.")
    try:
        model_output = json.loads(model_output_json)
    except (json.JSONDecodeError, UnicodeDecodeError, RecursionError):
        raise InvalidRecognitionReport("Model output must be valid JSON.") from None
    if not isinstance(model_output, dict):
        raise InvalidRecognitionReport("Model output must be a JSON object.")
    if (
        not isinstance(request_id, str)
        or not REQUEST_ID_PATTERN.fullmatch(request_id)
        or model_output.get("request_id") != request_id
        or not isinstance(model_output.get("model_ids"), dict)
        or not isinstance(model_output.get("model_responses"), dict)
        or not isinstance(model_output.get("combined_predictions"), dict)
        or not isinstance(model_output.get("converter_preflight"), dict)
    ):
        raise InvalidRecognitionReport("Model output is missing valid recognition data.")
    if (
        not isinstance(recognized_abc, str)
        or not recognized_abc.strip()
        or len(recognized_abc) > MAX_REPORT_TEXT_CHARS
    ):
        raise InvalidRecognitionReport("Recognized ABC must contain at most 1,000 characters.")
    if not isinstance(corrected_content, str) or len(corrected_content) > MAX_REPORT_TEXT_CHARS:
        raise InvalidRecognitionReport("Corrected score content must contain at most 1,000 characters.")
    if not isinstance(corrected_format, str) or corrected_format not in {"ABC", "TEXT"}:
        raise InvalidRecognitionReport("Corrected score format must be ABC or TEXT.")
    if not isinstance(comment, str) or len(comment) > MAX_REPORT_TEXT_CHARS:
        raise InvalidRecognitionReport("The report comment must contain at most 1,000 characters.")

    image_bytes = _validate_image(image_upload)
    with Image.open(BytesIO(image_bytes)) as image:
        image_format = image.format
    if image_format not in IMAGE_SUFFIXES:
        raise InvalidScoreImage

    try:
        sanitized_output = _sanitize_debug_value(model_output)
    except RecursionError:
        raise InvalidRecognitionReport("Model output is too deeply nested.") from None
    if not isinstance(sanitized_output, dict):
        raise InvalidRecognitionReport("Model output could not be sanitized.")

    report_id = uuid.uuid4().hex
    reports_root = Path(settings.SCORE_RECOGNITION_REPORTS_DIR)
    staging_dir = reports_root / f".tmp-{report_id}"
    report_dir = reports_root / report_id
    image_filename = f"score-image{IMAGE_SUFFIXES[image_format]}"
    report = {
        "schema": "notara.score-recognition-report",
        "schema_version": REPORT_SCHEMA_VERSION,
        "report_id": report_id,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
        "inference_request_id": request_id,
        "image": {
            "file": image_filename,
            "mime_type": IMAGE_MIME_TYPES[image_format],
            "sha256": hashlib.sha256(image_bytes).hexdigest(),
        },
        "recognized_abc": recognized_abc,
        "corrected_score": {
            "format": corrected_format,
            "content": corrected_content,
        },
        "user_comment": comment.strip(),
        "review_status": "pending_manual_review",
        "training_eligible": False,
        "model_output_file": "model_output.json",
    }

    try:
        reports_root.mkdir(mode=0o700, parents=True, exist_ok=True)
        staging_dir.mkdir(mode=0o700)
        (staging_dir / image_filename).write_bytes(image_bytes)
        (staging_dir / "model_output.json").write_text(
            json.dumps(
                sanitized_output,
                ensure_ascii=False,
                indent=2,
                allow_nan=False,
            ),
            encoding="utf-8",
        )
        (staging_dir / "report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        os.replace(staging_dir, report_dir)
    except (OSError, UnicodeEncodeError) as exc:
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        logger.error(
            "score_recognition_report_save_failed report_id=%s error_type=%s",
            report_id,
            type(exc).__name__,
        )
        raise RecognitionReportStorageError from None

    logger.info(
        "score_recognition_report_saved report_id=%s request_id=%s",
        report_id,
        request_id,
    )
    return report_id
