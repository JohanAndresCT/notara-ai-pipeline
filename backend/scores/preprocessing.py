import io
import logging
import math
import numpy as np
import cv2

logger = logging.getLogger(__name__)


def preprocess_score_image(image_bytes: bytes) -> bytes:
    """Apply OMR pre-processing pipeline to a score image.

    Pipeline steps (in order):
      1. Grayscale
      2. Deskew (up to ±15°)
      3. Binarization (Otsu)
      4. Denoising (fastNlMeansDenoising h=10)
      5. Border crop (removes borders > 5 px)
      6. Re-encode as JPEG quality 95

    Returns JPEG bytes on success.  On any error, returns the original bytes
    unchanged and logs the exception (AC-113).
    """
    try:
        arr = np.frombuffer(image_bytes, dtype=np.uint8)
        img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if img is None:
            return image_bytes

        # 1. Grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # 2. Deskew
        gray = _deskew(gray)

        # 3. Binarization (Otsu)
        _, binary = cv2.threshold(gray, 0, 255,
                                  cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        # 4. Denoising
        denoised = cv2.fastNlMeansDenoising(binary, h=10)

        # 5. Border crop
        denoised = _crop_borders(denoised)

        # 6. Re-encode as JPEG
        _, buf = cv2.imencode(".jpg", denoised,
                              [cv2.IMWRITE_JPEG_QUALITY, 95])
        return buf.tobytes()
    except Exception as exc:
        logger.error("preprocess_score_image failed: %s", exc)
        return image_bytes


def _normalize_rect_angle(angle: float) -> float:
    """Map a cv2.minAreaRect angle to (-45, 45] degrees.

    OpenCV < 4.5 returns angles in [-90, 0); OpenCV >= 4.5 returns [0, 90).
    A near-horizontal staff can therefore come back as ~-90, ~0 or ~90 for the
    same tilt; folding both conventions into (-45, 45] keeps the sign usable.
    """
    if angle > 45:
        return angle - 90
    if angle <= -45:
        return angle + 90
    return angle


def _deskew(gray: np.ndarray) -> np.ndarray:
    """Correct rotation up to ±15° using minAreaRect on thresholded contours."""
    try:
        _, thresh = cv2.threshold(gray, 0, 255,
                                  cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
        coords = np.column_stack(np.where(thresh > 0))
        if len(coords) < 10:
            return gray
        angle = _normalize_rect_angle(cv2.minAreaRect(coords)[-1])
        if abs(angle) > 15:
            return gray  # skip extreme angles
        h, w = gray.shape
        # minAreaRect's angle sign is opposite to getRotationMatrix2D's
        # convention (verified empirically: a +10 deg tilt yields angle +10
        # and needs a -10 deg warp to be corrected), so rotate by -angle.
        M = cv2.getRotationMatrix2D((w / 2, h / 2), -angle, 1.0)
        return cv2.warpAffine(gray, M, (w, h),
                              flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)
    except Exception:
        return gray


def _crop_borders(img: np.ndarray, min_border: int = 5) -> np.ndarray:
    """Remove uniform white/black borders larger than min_border px."""
    try:
        _, thresh = cv2.threshold(img, 127, 255, cv2.THRESH_BINARY_INV)
        coords = cv2.findNonZero(thresh)
        if coords is None:
            return img
        x, y, w, h = cv2.boundingRect(coords)
        # Only crop if border is meaningful
        rows, cols = img.shape[:2]
        if x > min_border or y > min_border:
            return img[y:y + h, x:x + w]
        return img
    except Exception:
        return img
