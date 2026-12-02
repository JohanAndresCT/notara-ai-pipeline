import math
import re
from fractions import Fraction

from . import note_analysis
from .abc_errors import UnsupportedScoreDetections

NOTE_CLASSES = {"music-note"}
MIN_CONFIDENCE = 0.3
_TIME_SIGNATURE = re.compile(r"time-signature-(\d+)[-/](\d+)$")


def _class_name(prediction: dict) -> str:
    return str(prediction.get("class") or prediction.get("label") or "").strip().lower()


def _duration_from_class(class_name: str) -> Fraction | None:
    if "thirty second" in class_name or "32nd" in class_name:
        duration = Fraction(1, 2)
    elif "sixteenth" in class_name or "16th" in class_name:
        duration = Fraction(1)
    elif "eighth" in class_name or "8th" in class_name:
        duration = Fraction(2)
    elif "quarter" in class_name or "crotchet" in class_name or "4th" in class_name:
        duration = Fraction(4)
    elif "half" in class_name or "minim" in class_name or "2nd" in class_name:
        duration = Fraction(8)
    elif "whole" in class_name or "semibreve" in class_name or "1st" in class_name:
        duration = Fraction(16)
    else:
        return None
    return duration * Fraction(3, 2) if "dotted" in class_name or "dot" in class_name else duration


def _center(prediction: dict, axis: str) -> float:
    center_key = f"{axis}_center"
    if center_key in prediction:
        return float(prediction[center_key])
    if axis in prediction:
        return float(prediction[axis])
    minimum, maximum = f"{axis}_min", f"{axis}_max"
    if minimum in prediction and maximum in prediction:
        return (float(prediction[minimum]) + float(prediction[maximum])) / 2
    raise UnsupportedScoreDetections(f"Detection is missing its {axis} coordinate.")


def _box(prediction: dict) -> tuple[float, float, float, float]:
    center_x = _center(prediction, "x")
    center_y = _center(prediction, "y")
    width = prediction.get("width")
    height = prediction.get("height")
    if width is None and "x_min" in prediction and "x_max" in prediction:
        width = float(prediction["x_max"]) - float(prediction["x_min"])
    if height is None and "y_min" in prediction and "y_max" in prediction:
        height = float(prediction["y_max"]) - float(prediction["y_min"])
    width = float(width or 0)
    height = float(height or 0)
    if width <= 0 or height <= 0:
        raise UnsupportedScoreDetections("A note detection has an invalid bounding box.")
    return (
        center_x - width / 2,
        center_y - height / 2,
        center_x + width / 2,
        center_y + height / 2,
    )


def _is_note_class(class_name: str) -> bool:
    return class_name in NOTE_CLASSES or (
        "note" in class_name and _duration_from_class(class_name) is not None
    )


def _rest_duration(class_name: str) -> Fraction | None:
    if class_name.startswith("rest-"):
        try:
            denominator = int(class_name.rsplit("-", 1)[1])
        except ValueError:
            return _duration_from_class(class_name)
        return Fraction(16, denominator) if denominator > 0 else None
    if "rest" in class_name:
        return _duration_from_class(class_name)
    return None


def validate_predictions(predictions: list[dict]) -> dict:
    if not isinstance(predictions, list):
        raise UnsupportedScoreDetections("Predictions must be a list.")

    image_duration_count = explicit_duration_count = rest_count = 0
    for prediction in predictions:
        if not isinstance(prediction, dict):
            raise UnsupportedScoreDetections("A prediction is not a JSON object.")
        try:
            confidence = float(prediction.get("confidence", 1))
        except (TypeError, ValueError) as exc:
            raise UnsupportedScoreDetections(
                "Prediction confidence is not numeric."
            ) from exc
        if not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise UnsupportedScoreDetections(
                "Prediction confidence is outside the 0-1 range."
            )
        if confidence < MIN_CONFIDENCE:
            continue
        class_name = _class_name(prediction)
        if class_name in NOTE_CLASSES:
            _box(prediction)
            image_duration_count += 1
        elif _is_note_class(class_name):
            _box(prediction)
            explicit_duration_count += 1
        elif "rest" in class_name:
            if _rest_duration(class_name) is None:
                raise UnsupportedScoreDetections(f"Unsupported rest class: {class_name}")
            _box(prediction)
            rest_count += 1
        elif "note" in class_name:
            raise UnsupportedScoreDetections("unsupported note duration")

    if not image_duration_count + explicit_duration_count + rest_count:
        raise UnsupportedScoreDetections("No supported note or rest detections were found.")

    return {
        "note_count": image_duration_count + explicit_duration_count,
        "rest_count": rest_count,
        "duration_inferred_from_image_count": image_duration_count,
        "explicit_duration_count": explicit_duration_count,
    }


def _meter(predictions: list[dict]) -> str:
    for prediction in predictions:
        match = _TIME_SIGNATURE.search(_class_name(prediction))
        if match:
            numerator, denominator = map(int, match.groups())
            if numerator > 0 and denominator > 0:
                return f"{numerator}/{denominator}"
    return "4/4"


def _duration_text(duration: Fraction) -> str:
    return note_analysis.abc_length(float(duration))


def _staff_for_y(page: dict, y: float) -> int:
    return page["staves"].index(note_analysis.nearest_staff(page, y))


def _staff_line(
    events: list[dict],
    meter: str,
    clef: str,
    key_signature: str,
    warnings: list[str],
    staff_number: int,
) -> str:
    numerator, denominator = map(int, meter.split("/"))
    measure_length = Fraction(numerator * 16, denominator)
    if measure_length <= 0:
        raise UnsupportedScoreDetections(f"Unsupported time signature: {meter}")

    output = []
    position = Fraction(0)
    measure_number = 1
    for event in sorted(events, key=lambda item: item["x"]):
        duration = event["duration"]
        if position and position + duration > measure_length:
            warnings.append(
                f"Staff {staff_number + 1}, measure {measure_number} is incomplete."
            )
            output.append("|")
            position = Fraction(0)
            measure_number += 1

        if event["rest"]:
            token = "z"
        else:
            token = note_analysis.head_to_abc_pitch(
                event["page"],
                event["head_y"],
                clef,
            )
        output.append(token + _duration_text(duration))
        position += duration

        if position >= measure_length:
            if position > measure_length:
                warnings.append(
                    f"Staff {staff_number + 1}, measure {measure_number} exceeds its time signature."
                )
            output.append("|")
            position = Fraction(0)
            measure_number += 1

    if position:
        warnings.append(
            f"Staff {staff_number + 1}, measure {measure_number} is incomplete."
        )
    line = " ".join(output)
    if clef == "bass":
        line = f"[K:{key_signature} clef=bass] {line}"
    return line


def build_abc(
    image: str | bytes | bytearray,
    predictions: list[dict],
    title: str = "Partitura reconocida",
    key_signature: str = "C",
) -> tuple[str, list[str]]:
    preflight = validate_predictions(predictions)
    predictions = [
        prediction
        for prediction in predictions
        if float(prediction.get("confidence", 1)) >= MIN_CONFIDENCE
    ]
    page = note_analysis.prepare_page(image)
    if not page["staves"]:
        raise UnsupportedScoreDetections("No staff lines were found in the score image.")

    meter = _meter(predictions)
    staff_events: list[list[dict]] = [[] for _ in page["staves"]]
    clefs = ["treble"] * len(page["staves"])
    warnings = []
    skipped_notes = 0

    for prediction in predictions:
        class_name = _class_name(prediction)
        if not class_name.startswith("clef-"):
            continue
        if "bass" in class_name:
            clef = "bass"
        elif "treble" in class_name:
            clef = "treble"
        else:
            raise UnsupportedScoreDetections(f"Unsupported clef: {class_name}")
        staff_guess = _staff_for_y(page, _center(prediction, "y"))
        clefs[staff_guess] = clef

    for prediction in predictions:
        class_name = _class_name(prediction)
        if class_name.startswith("clef-"):
            continue
        if class_name.startswith("time-signature-"):
            continue
        rest_duration = _rest_duration(class_name)
        if rest_duration is not None:
            staff_guess = _staff_for_y(page, _center(prediction, "y"))
            staff_events[staff_guess].append(
                {
                    "x": _center(prediction, "x"),
                    "duration": rest_duration,
                    "rest": True,
                }
            )
            continue
        if not _is_note_class(class_name):
            continue

        box = _box(prediction)
        analysis = note_analysis.analyze_note(page, box)
        if analysis is None:
            skipped_notes += 1
            continue

        explicit_duration = _duration_from_class(class_name)
        duration = (
            explicit_duration
            if explicit_duration is not None
            else Fraction(str(analysis["duration"]))
        )
        staff_index = _staff_for_y(page, analysis["head_y"])
        staff_events[staff_index].append(
            {
                "x": analysis["head_x"],
                "head_y": analysis["head_y"],
                "duration": duration,
                "rest": False,
                "page": page,
            }
        )

    if skipped_notes:
        warnings.append(f"Could not analyze {skipped_notes} note detection(s).")
    analyzed_notes = sum(
        1 for events in staff_events for event in events if not event["rest"]
    )
    expected_notes = int(preflight["note_count"])
    if expected_notes and analyzed_notes < expected_notes * 0.7:
        raise UnsupportedScoreDetections(
            f"Could analyze only {analyzed_notes} of {expected_notes} note detections."
        )
    if not any(staff_events):
        raise UnsupportedScoreDetections(
            "The image was accepted, but no noteheads could be analyzed."
        )
    image_noteheads = note_analysis.count_noteheads(page)
    if image_noteheads >= 4 and analyzed_notes < image_noteheads * 0.7:
        raise UnsupportedScoreDetections("model detections omit too many noteheads")

    lines = [
        _staff_line(events, meter, clefs[index], key_signature, warnings, index)
        for index, events in enumerate(staff_events)
        if events
    ]
    body = "\n".join(lines).rstrip(" |") + " |]"
    abc = (
        "X:1\n"
        f"T:{title}\n"
        f"M:{meter}\n"
        "L:1/16\n"
        f"K:{key_signature}\n"
        f"{body}"
    )
    return abc, warnings
