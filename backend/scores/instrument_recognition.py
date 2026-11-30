"""HU27 — Identify the instrument in a score image or PDF via Roboflow.

Supported input: JPEG, PNG, WEBP (image/*) and PDF (application/pdf).
For PDFs, only the first page is sent to the model.
Returns one of the six scoreName strings from the Notara catalogue:
    Piano, Guitarra, Violín, Flauta, Trompeta, Saxofón
or raises InstrumentRecognitionError when the model cannot be reached or the
confidence is below the threshold.
"""

import base64
import io
import logging
import os

import requests
from django.conf import settings

try:
    from pdf2image import convert_from_bytes
except ImportError:  # pragma: no cover — pdf2image may not be installed in slim envs
    convert_from_bytes = None  # type: ignore[assignment]

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Magic-byte detection
# ---------------------------------------------------------------------------

MAGIC_BYTES: dict[str, bytes] = {
    "jpeg": b"\xff\xd8\xff",
    "png": b"\x89PNG",
    "webp": b"RIFF",   # combined with bytes[8:12] == b"WEBP" check below
    "pdf": b"%PDF",
}


def _sniff_type(header: bytes) -> str | None:
    """Return file type name from first 12 bytes, or None if unsupported."""
    if header[:3] == MAGIC_BYTES["jpeg"]:
        return "jpeg"
    if header[:4] == MAGIC_BYTES["png"]:
        return "png"
    if header[:4] == MAGIC_BYTES["webp"] and header[8:12] == b"WEBP":
        return "webp"
    if header[:4] == MAGIC_BYTES["pdf"]:
        return "pdf"
    return None


# ---------------------------------------------------------------------------
# Instrument label → Notara scoreName mapping
# ---------------------------------------------------------------------------

INSTRUMENT_MAP: dict[str, str] = {
    # Piano
    "piano": "Piano",
    "keyboard": "Piano",
    "grand piano": "Piano",
    "upright piano": "Piano",
    # Guitarra
    "guitar": "Guitarra",
    "guitarra": "Guitarra",
    "acoustic guitar": "Guitarra",
    "electric guitar": "Guitarra",
    "classical guitar": "Guitarra",
    # Violín
    "violin": "Violín",
    "violín": "Violín",
    "fiddle": "Violín",
    "viola": "Violín",
    # Flauta
    "flute": "Flauta",
    "flauta": "Flauta",
    "transverse flute": "Flauta",
    # Trompeta
    "trumpet": "Trompeta",
    "trompeta": "Trompeta",
    "cornet": "Trompeta",
    "bugle": "Trompeta",
    # Saxofón
    "saxophone": "Saxofón",
    "saxofón": "Saxofón",
    "sax": "Saxofón",
    "alto sax": "Saxofón",
    "tenor sax": "Saxofón",
    "soprano sax": "Saxofón",
    "baritone sax": "Saxofón",
}

CONFIDENCE_THRESHOLD = 0.80


# ---------------------------------------------------------------------------
# Custom exception
# ---------------------------------------------------------------------------

class InstrumentRecognitionError(Exception):
    """Raised when recognition cannot produce a usable result."""

    def __init__(self, code: str, message: str, status: int = 503) -> None:
        super().__init__(message)
        self.code = code
        self.status = status


# ---------------------------------------------------------------------------
# File validation
# ---------------------------------------------------------------------------

def validate_file(file_obj) -> tuple[bytes, str]:
    """Validate and read an uploaded file.

    Returns (image_bytes, mime_type) where image_bytes is always JPEG data
    (PDF first pages are converted) or the raw image bytes for JPEG/PNG/WEBP.

    Raises:
        ValueError('INVALID_FILE_TYPE') if the magic bytes are not recognised.
        ValueError('FILE_TOO_LARGE') if the content exceeds 10 MB.
    """
    # Read 12 bytes to detect the file type (WEBP needs bytes 8-11).
    header = file_obj.read(12)
    file_obj.seek(0)

    file_type = _sniff_type(header)
    if file_type is None:
        raise ValueError("INVALID_FILE_TYPE")

    # Size check: read up to 10 MB + 1 byte to detect overflow without loading everything.
    max_bytes = 10 * 1024 * 1024
    data = file_obj.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("FILE_TOO_LARGE")

    # PDF → JPEG conversion.
    if file_type == "pdf":
        pages = convert_from_bytes(data, first_page=1, last_page=1, fmt="jpeg")
        buf = io.BytesIO()
        pages[0].save(buf, format="JPEG")
        image_bytes = buf.getvalue()
    else:
        image_bytes = data

    return image_bytes, "image/jpeg"


# ---------------------------------------------------------------------------
# Roboflow HTTP call
# ---------------------------------------------------------------------------

def call_roboflow(image_bytes: bytes) -> dict:
    """POST image bytes (base64) to Roboflow and return the JSON payload.

    Raises:
        RuntimeError('timeout') on network timeout or connection error.
        RuntimeError('HTTP <status>') when the API returns a non-2xx status.
    """
    api_key = settings.ROBOFLOW_API_KEY
    model_id = settings.ROBOFLOW_MODEL_ID

    b64_image = base64.b64encode(image_bytes).decode("ascii")

    url = f"https://detect.roboflow.com/{model_id}"
    try:
        timeout = getattr(settings, "ROBOFLOW_TIMEOUT_SECONDS", 10)
        response = requests.post(
            url,
            data=b64_image,
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": f"Bearer {api_key}",
            },
            timeout=timeout,
        )
    except requests.Timeout:
        raise RuntimeError("timeout")
    except requests.ConnectionError:
        raise RuntimeError("timeout")

    if response.status_code >= 400:
        raise RuntimeError(f"HTTP {response.status_code}")

    return response.json()


# ---------------------------------------------------------------------------
# Result parsing
# ---------------------------------------------------------------------------

def parse_roboflow_result(payload: dict) -> str | None:
    """Extract the best prediction from a Roboflow response dict.

    Returns the mapped Notara scoreName, or None when confidence is too low
    or the class is not in INSTRUMENT_MAP.
    """
    predictions = payload.get("predictions", [])
    if not predictions:
        return None

    best = max(predictions, key=lambda p: float(p.get("confidence", 0)))
    confidence = float(best.get("confidence", 0))
    if confidence < CONFIDENCE_THRESHOLD:
        return None

    label = str(best.get("class", "")).lower().strip()
    return INSTRUMENT_MAP.get(label)
