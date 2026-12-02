"""HU27 — Identify the instrument in a score image or PDF via Gemini Vision.

Supported input: JPEG, PNG, WEBP (image/*) and PDF (application/pdf).
For PDFs, only the first page is sent to the model.
Returns one of the six scoreName strings from the Notara catalogue:
    Piano, Guitarra, Violín, Flauta, Trompeta, Saxofón
or raises InstrumentRecognitionError when the model cannot be reached or the
confidence is below the threshold.
"""

import base64
import io
import json
import logging
import os
import urllib.error
import urllib.request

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
        poppler_path = getattr(settings, "POPPLER_PATH", None) or os.getenv("POPPLER_PATH") or None
        kwargs = {"first_page": 1, "last_page": 1, "fmt": "jpeg"}
        if poppler_path:
            kwargs["poppler_path"] = poppler_path
        pages = convert_from_bytes(data, **kwargs)
        buf = io.BytesIO()
        pages[0].save(buf, format="JPEG")
        image_bytes = buf.getvalue()
    else:
        image_bytes = data

    return image_bytes, "image/jpeg"


# ---------------------------------------------------------------------------
# Gemini Vision HTTP call
# ---------------------------------------------------------------------------

_GEMINI_API_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)

_SYSTEM_PROMPT = (
    "Eres un experto en lectura de partituras musicales. "
    "Analiza la imagen de la partitura y extrae la siguiente información:\n"
    "- instrument: el instrumento para el que está escrita (en inglés o español, "
    "minúsculas). Valores: piano, guitar, violin, flute, trumpet, saxophone, "
    "guitarra, violín, flauta, trompeta, saxofón. Si no puedes determinarlo, "
    "responde null.\n"
    "- title: el título de la obra si aparece en la partitura. Si no aparece, null.\n"
    "- composer: el nombre del compositor si aparece. Si no aparece, null.\n"
    "- time_signature: el compás en formato 'numerador/denominador' (ej. '4/4', "
    "'3/4', '6/8'). Si no puedes leerlo, null.\n"
    "- clef: la clave en español (ej. 'Sol', 'Fa', 'Do'). Si no puedes leerla, null.\n"
    "- tempo: la indicación de tempo tal como aparece (ej. 'Allegro', '♩=120', "
    "'Andante'). Si no aparece, null.\n"
    "Responde SOLO con el JSON pedido. Para cualquier campo no determinable "
    "con certeza, usa null."
)


_NULL_METADATA: dict = {
    "instrument": None, "title": None, "composer": None,
    "time_signature": None, "clef": None, "tempo": None,
}


def call_gemini_vision(image_bytes: bytes) -> dict:
    """Send a score image to Gemini Vision and return a metadata dict.

    Returns a dict with keys: instrument, title, composer, time_signature,
    clef, tempo (all str | None).
    - instrument is mapped through INSTRUMENT_MAP (e.g. "violin" → "Violín"),
      or None when unknown/unmapped/low-confidence.
    - Other fields are returned as-is (stripped) if non-empty; otherwise None.

    Raises:
        RuntimeError("timeout") on HTTPError, URLError, TimeoutError, or OSError.
    """
    b64 = base64.b64encode(image_bytes).decode("ascii")
    body = {
        "systemInstruction": {"parts": [{"text": _SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [
            {"inlineData": {"mimeType": "image/jpeg", "data": b64}},
            {"text": "What instrument is this score written for?"},
        ]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 1024,
            "responseMimeType": "application/json",
            # Gemini 3.x rejects thinkingBudget=0 (HTTP 400); use the minimal level.
            "thinkingConfig": {"thinkingLevel": "minimal"},
            "responseSchema": {
                "type": "OBJECT",
                "properties": {
                    "instrument":     {"type": "STRING"},
                    "title":          {"type": "STRING"},
                    "composer":       {"type": "STRING"},
                    "time_signature": {"type": "STRING"},
                    "clef":           {"type": "STRING"},
                    "tempo":          {"type": "STRING"},
                },
                "required": ["instrument"],
            },
        },
    }
    req = urllib.request.Request(
        _GEMINI_API_URL.format(model=settings.GEMINI_MODEL),
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": settings.GEMINI_API_KEY,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=settings.GEMINI_TIMEOUT_SECONDS) as resp:
            payload = json.load(resp)
    except urllib.error.HTTPError as exc:
        body_text = exc.read().decode("utf-8", errors="replace")
        logger.error("Gemini HTTP %s: %s", exc.code, body_text)
        raise RuntimeError("timeout")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        logger.error("Gemini connection error: %s", exc)
        raise RuntimeError("timeout")

    try:
        raw = payload["candidates"][0]["content"]["parts"][0]["text"]
        answer = json.loads(raw)
    except (KeyError, IndexError, TypeError, ValueError):
        logger.error("Gemini unexpected response: %s", payload)
        return _NULL_METADATA

    logger.info("Gemini answer: %s", answer)
    label = str(answer.get("instrument") or "").lower().strip()
    mapped_instrument: str | None = None
    if label and label != "null" and label != "unknown":
        confidence = answer.get("confidence")
        if confidence is None or float(confidence) >= CONFIDENCE_THRESHOLD:
            mapped_instrument = INSTRUMENT_MAP.get(label)

    def _clean(val: object) -> str | None:
        if val is None or str(val).strip().lower() in ("null", "none", ""):
            return None
        return str(val).strip()

    return {
        "instrument":     mapped_instrument,
        "title":          _clean(answer.get("title")),
        "composer":       _clean(answer.get("composer")),
        "time_signature": _clean(answer.get("time_signature")),
        "clef":           _clean(answer.get("clef")),
        "tempo":          _clean(answer.get("tempo")),
    }
