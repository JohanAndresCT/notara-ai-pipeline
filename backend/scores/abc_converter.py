import json

from . import abc_builder
from .abc_errors import UnsupportedScoreDetections


def _decode_payload(payload: object) -> dict:
    if isinstance(payload, str):
        try:
            payload = json.loads(payload)
        except json.JSONDecodeError as exc:
            raise UnsupportedScoreDetections("invalid JSON detections") from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("predictions"), list):
        raise UnsupportedScoreDetections("predictions array missing")
    return payload


def validate_prediction_payload(payload: object) -> dict[str, object]:
    decoded = _decode_payload(payload)
    summary = abc_builder.validate_predictions(decoded["predictions"])
    duration_classes = {}
    for prediction in decoded["predictions"]:
        class_name = str(prediction.get("class") or prediction.get("label") or "").strip()
        if "note" in class_name.lower() or "rest" in class_name.lower():
            duration_classes[class_name] = duration_classes.get(class_name, 0) + 1
    return {
        **summary,
        "duration_classes": dict(sorted(duration_classes.items())),
    }


def convert_detections(payload: object, image_bytes: bytes) -> tuple[str, list[str]]:
    decoded = _decode_payload(payload)
    try:
        return abc_builder.build_abc(image_bytes, decoded["predictions"])
    except UnsupportedScoreDetections:
        raise
    except ValueError as exc:
        raise UnsupportedScoreDetections(str(exc)) from exc


def detections_to_abc(payload: object, image_bytes: bytes) -> str:
    abc, _ = convert_detections(payload, image_bytes)
    return abc
