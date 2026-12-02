"""HU30 — OMR symbol detection pipeline using Roboflow hosted inference.

The assembled ABC is intentionally simple and monophonic: one staff, one
voice, pitches estimated from the y-position of each notehead. Chords,
multiple staves, ties, and articulations are not represented. This
limitation is accepted for the MVP (documented in the spec).

Never log the Roboflow API key.
"""

import base64
import json
import logging
import threading
import urllib.error
import urllib.request

import cv2
import numpy as np
from django.conf import settings

from .preprocessing import preprocess_score_image

logger = logging.getLogger(__name__)

LOW_CONF_THRESHOLD = 0.60
# Vertical tolerance (px) for attaching a barline to a staff system.
SYSTEM_BARLINE_MARGIN = 60

# ---------------------------------------------------------------------------
# Class mappings for model: music-score-detail/8 (s-workspace-epp7e)
# Classes: Bass-clef, Bemol, Diez, Eighth-dot, Eighth-note, Eighth-rest,
#          Full-note, Full-rest, Half-dot, Half-note, Half-rest, Natural,
#          Quarter-dot, Quarter-note, Quarter-rest, Sixteenth-dot,
#          Sixteenth-note, Treble-clef, bar-line (inferred)
# ---------------------------------------------------------------------------

DURATION_MAP = {
    "Quarter-note":   "",
    "Quarter-dot":    "3/2",
    "Half-note":      "2",
    "Half-dot":       "3",
    "Full-note":      "4",
    "Eighth-note":    "/2",
    "Eighth-dot":     "3/4",
    "Sixteenth-note": "/4",
    "Sixteenth-dot":  "3/8",
    "Quarter-rest":   "z",
    "Half-rest":      "z2",
    "Full-rest":      "z4",
    "Eighth-rest":    "z/2",
}

TIME_SIG_MAP: dict[str, str] = {}  # model does not detect time signatures

BARLINE_CLASSES = {"bar-line", "Bar-line", "barline", "Barline"}

NOTE_CLASSES = {
    "Quarter-note", "Quarter-dot", "Half-note", "Half-dot",
    "Full-note", "Eighth-note", "Eighth-dot",
    "Sixteenth-note", "Sixteenth-dot",
}

SKIP_CLASSES = {
    "Treble-clef", "Bass-clef", "Bemol", "Diez", "Natural",
}

# Pitch map: staff line/space index → ABC note name (treble clef, C4 = index 0)
PITCH_MAP = {
    0: "C", 1: "D", 2: "E", 3: "F", 4: "G", 5: "A", 6: "B",
    7: "c", 8: "d", 9: "e", 10: "f", 11: "g", 12: "a", 13: "b",
}


def _get_failed_regions(
    measures: list[list],
    failed_indices: list[int],
    image_width: int,
    image_height: int,
) -> list[dict]:
    """Pixel bounding boxes for failed measures, in Roboflow image coordinates."""
    regions = []
    for idx in failed_indices:
        if idx < 1 or idx > len(measures):
            continue
        measure = measures[idx - 1]
        if not measure:
            continue
        xs_min = min(p["x"] - p.get("width", 0) / 2 for p in measure)
        xs_max = max(p["x"] + p.get("width", 0) / 2 for p in measure)
        ys_min = min(p["y"] - p.get("height", 0) / 2 for p in measure)
        ys_max = max(p["y"] + p.get("height", 0) / 2 for p in measure)
        x = max(0, xs_min - 10)
        y = max(0, ys_min - 10)
        x2 = xs_max + 10
        y2 = ys_max + 10
        if image_width > 0:
            x2 = min(image_width, x2)
        if image_height > 0:
            y2 = min(image_height, y2)
        regions.append({
            "measure": idx,
            "x": int(x),
            "y": int(y),
            "width": int(x2 - x),
            "height": int(y2 - y),
            "confidence": _measure_confidence(measure),
        })
    return regions


def run_omr(image_bytes: bytes) -> dict:
    """Run the full OMR pipeline. Returns {abc, failed_measures, confidence_map, failed_regions}."""
    processed = preprocess_score_image(image_bytes)
    result_tuple = _call_roboflow(processed)
    if result_tuple is None:
        raise RuntimeError("roboflow_unavailable")
    detections, img_w, img_h = result_tuple

    measures = _group_into_measures(detections)
    failed_measures = _find_failed_measures(measures)
    abc = _assemble_abc(measures, detections)
    failed_regions = _get_failed_regions(measures, failed_measures, img_w, img_h)

    # Fire-and-forget Active Learning upload for failed measure crops
    if failed_measures:
        threading.Thread(
            target=_upload_failed_crops,
            args=(processed, measures, failed_measures),
            daemon=True,
        ).start()

    return {
        "abc": abc,
        "failed_measures": failed_measures,
        "confidence_map": {
            i: _measure_confidence(m) for i, m in enumerate(measures, 1)
        },
        "failed_regions": failed_regions,
    }


def _call_roboflow(image_bytes: bytes) -> tuple[list, int, int] | None:
    """POST image to Roboflow hosted inference (direct model endpoint)."""
    if not settings.ROBOFLOW_API_KEY or not settings.ROBOFLOW_MODEL_ID:
        logger.error("Roboflow OMR: missing ROBOFLOW_API_KEY or ROBOFLOW_MODEL_ID")
        return None

    b64 = base64.b64encode(image_bytes).decode("ascii")
    url = f"https://serverless.roboflow.com/{settings.ROBOFLOW_MODEL_ID}"

    req = urllib.request.Request(
        url,
        data=b64.encode(),
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Authorization": f"Bearer {settings.ROBOFLOW_API_KEY}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            req, timeout=settings.ROBOFLOW_TIMEOUT_SECONDS
        ) as resp:
            payload = json.load(resp)
        predictions = payload.get("predictions", [])
        img_meta = payload.get("image", {})
        image_width = img_meta.get("width", 0)
        image_height = img_meta.get("height", 0)
        logger.debug("Roboflow predictions: %d, classes: %s", len(predictions), [p.get("class") for p in predictions[:5]])
        return predictions, image_width, image_height
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        logger.error("Roboflow OMR error: %s — %s", exc, body_text)
        return None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.error("Roboflow OMR error: %s", exc)
        return None


def _group_into_measures(predictions: list) -> list[list]:
    """Group predictions into measures.

    Strategy:
    1. Cluster symbols into staff systems by their Y coordinate, so barlines
       of one staff never split the symbols of another.
    2. Within each system, split at the barlines that belong to it (one
       barline is enough to separate two measures).
    3. A system without barlines is split into equal-width columns as a
       proxy for measures.
    """
    if not predictions:
        return [[]]

    barlines = [p for p in predictions if p.get("class") in BARLINE_CLASSES]
    non_barline = [p for p in predictions if p.get("class") not in BARLINE_CLASSES]
    if not non_barline:
        return [[]]

    # Sort by Y and cluster into systems (gap > 40px between consecutive Y centers)
    sorted_by_y = sorted(non_barline, key=lambda p: p["y"])
    systems: list[list] = []
    current_system: list = [sorted_by_y[0]]
    for p in sorted_by_y[1:]:
        if p["y"] - current_system[-1]["y"] > 40:
            systems.append(current_system)
            current_system = [p]
        else:
            current_system.append(p)
    systems.append(current_system)

    measures = []
    for system in systems:
        if not system:
            continue
        ys = [p["y"] for p in system]
        y_lo = min(ys) - SYSTEM_BARLINE_MARGIN
        y_hi = max(ys) + SYSTEM_BARLINE_MARGIN
        system_bars = sorted(b["x"] for b in barlines if y_lo <= b["y"] <= y_hi)
        if system_bars:
            bounds = [float("-inf")] + system_bars + [float("inf")]
            for left, right in zip(bounds, bounds[1:]):
                measure = [p for p in system if left <= p["x"] < right]
                if measure:
                    measures.append(sorted(measure, key=lambda p: p["x"]))
            continue
        # No barline for this system: split into equal columns (approximate measures)
        xs = [p["x"] for p in system]
        x_min, x_max = min(xs), max(xs)
        span = x_max - x_min
        if span < 10:
            measures.append(sorted(system, key=lambda p: p["x"]))
            continue
        # Determine number of columns: 1 column per ~200px span, min 1 max 8
        n_cols = max(1, min(8, int(span / 200)))
        col_width = span / n_cols
        columns: list[list] = [[] for _ in range(n_cols)]
        for p in system:
            col_idx = min(n_cols - 1, int((p["x"] - x_min) / col_width))
            columns[col_idx].append(p)
        for col in columns:
            if col:
                measures.append(sorted(col, key=lambda p: p["x"]))

    return measures or [[]]


def _measure_confidence(measure: list) -> float:
    if not measure:
        return 1.0
    return min(p.get("confidence", 1.0) for p in measure)


def _find_failed_measures(measures: list[list]) -> list[int]:
    """1-based indices of non-empty measures whose min confidence < 0.60."""
    return [
        i + 1 for i, m in enumerate(measures)
        if m and _measure_confidence(m) < LOW_CONF_THRESHOLD
    ]


def _assemble_abc(measures: list[list], all_predictions: list) -> str | None:
    """Assemble simple monophonic ABC notation from detected symbols."""
    # Detect time signature from dedicated classes
    meter = "4/4"
    for p in all_predictions:
        mapped = TIME_SIG_MAP.get(p.get("class", ""))
        if mapped:
            meter = mapped
            break

    lines = [
        "X:1",
        "T:Transcribed Score",
        f"M:{meter}",
        "L:1/4",
        "K:C",
    ]
    notes_per_measure = []
    for measure in measures:
        notes = []
        for p in measure:
            cls = p.get("class", "")
            if cls in SKIP_CLASSES:
                continue
            duration = DURATION_MAP.get(cls)
            if duration is None:
                continue
            if cls.endswith("_rest"):
                notes.append(duration)
            else:
                pitch = _estimate_pitch(p)
                notes.append(f"{pitch}{duration}")
        notes_per_measure.append(" ".join(notes) if notes else "z")

    if not any(n != "z" for n in notes_per_measure):
        return None

    lines.append(" | ".join(notes_per_measure) + " |")
    return "\n".join(lines)


def _estimate_pitch(prediction: dict) -> str:
    """Estimate ABC pitch from the y-position relative to the staff."""
    y = prediction.get("y", 0)
    height = prediction.get("height", 10)
    staff_height = height * 8  # rough estimate
    line_spacing = staff_height / 8
    index = int(y / max(line_spacing, 1)) % len(PITCH_MAP)
    return PITCH_MAP.get(index, "C")


def _upload_failed_crops(
    image_bytes: bytes,
    measures: list[list],
    failed_indices: list[int],
) -> None:
    """Upload crops of failed measures to Roboflow Active Learning.

    Fire-and-forget: never raises; every failure is logged at warning level.
    Skipped silently when ROBOFLOW_ACTIVE_LEARNING_URL is empty.
    """
    url = getattr(settings, "ROBOFLOW_ACTIVE_LEARNING_URL", "")
    if not url:
        return
    try:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return
        for idx in failed_indices:
            measure = measures[idx - 1] if 0 < idx <= len(measures) else []
            if not measure:
                continue
            xs = [p["x"] - p.get("width", 0) / 2 for p in measure]
            xe = [p["x"] + p.get("width", 0) / 2 for p in measure]
            ys = [p["y"] - p.get("height", 0) / 2 for p in measure]
            ye = [p["y"] + p.get("height", 0) / 2 for p in measure]
            x1, x2 = max(0, int(min(xs))), min(img.shape[1], int(max(xe)))
            y1, y2 = max(0, int(min(ys))), min(img.shape[0], int(max(ye)))
            crop = img[y1:y2, x1:x2]
            if crop.size == 0:
                continue
            ok, buf = cv2.imencode(".jpg", crop)
            if not ok:
                continue
            b64 = base64.b64encode(buf.tobytes()).decode("ascii")
            req = urllib.request.Request(
                url,
                data=b64.encode(),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                method="POST",
            )
            urllib.request.urlopen(req, timeout=10)
            logger.info("Active Learning: uploaded crop for measure %d", idx)
    except Exception as exc:
        logger.warning("Active Learning upload failed: %s", exc)
