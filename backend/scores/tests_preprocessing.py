"""Tests for HU29: score image pre-processing pipeline (AC-109..AC-113)."""
import numpy as np
import cv2

from django.test import TestCase

from scores.preprocessing import _normalize_rect_angle, preprocess_score_image

JPEG_MAGIC = b"\xff\xd8\xff"


def _encode(img) -> bytes:
    ok, buf = cv2.imencode(".png", img)
    assert ok
    return buf.tobytes()


def _decode(data: bytes) -> np.ndarray:
    arr = np.frombuffer(data, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    assert img is not None
    return img


def _make_noisy_colour(size: int = 100) -> np.ndarray:
    """Coloured score-like image: white background, dark symbols, colour noise."""
    rng = np.random.default_rng(42)
    img = np.full((size, size, 3), 255, dtype=np.uint8)
    # draw some dark "symbol" blobs
    for (cx, cy, r) in [(15, 15, 4), (40, 30, 5), (70, 60, 4), (85, 20, 5),
                        (25, 75, 4), (60, 85, 3)]:
        cv2.circle(img, (cx, cy), r, (30, 40, 60), -1)
    # add mild colour noise so the input is genuinely multi-tone colour
    noise = rng.integers(-25, 26, size=(size, size, 3)).astype(np.int16)
    img = np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return img


def _make_staff_image(w: int = 300, h: int = 200) -> np.ndarray:
    """White background with black horizontal staff lines."""
    img = np.full((h, w), 255, dtype=np.uint8)
    for y in range(40, 160, 12):
        img[y:y + 2, :] = 0
    return img


def _rotate(img: np.ndarray, angle: float) -> np.ndarray:
    h, w = img.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
    return cv2.warpAffine(img, M, (w, h),
                          flags=cv2.INTER_CUBIC,
                          borderMode=cv2.BORDER_REPLICATE)


def _dominant_line_angle(img: np.ndarray) -> float:
    """Estimate dominant line angle (degrees from horizontal) via minAreaRect."""
    if img.ndim == 3:
        img = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    _, thresh = cv2.threshold(img, 0, 255,
                              cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    coords = np.column_stack(np.where(thresh > 0))
    if len(coords) < 10:
        return 0.0
    return _normalize_rect_angle(cv2.minAreaRect(coords)[-1])


class PreprocessScoreImageTests(TestCase):
    def test_grayscale_binarization(self):
        # AC-109: colour input -> binarized (mostly 2-tone) output.
        # JPEG q95 re-encoding introduces minor compression artefacts, so we
        # accept the output if >= 95 % of pixels are either very dark or very
        # light (< 64 or > 192) after the pipeline.
        data = preprocess_score_image(_encode(_make_noisy_colour()))
        single = cv2.imdecode(np.frombuffer(data, dtype=np.uint8),
                              cv2.IMREAD_GRAYSCALE)
        self.assertIsNotNone(single)
        # Verify it's a single-channel image (shape has 2 dims)
        self.assertEqual(len(single.shape), 2)
        total = single.size
        near_black = int(np.sum(single < 64))
        near_white = int(np.sum(single > 192))
        ratio = (near_black + near_white) / total
        self.assertGreaterEqual(ratio, 0.95,
                                f"expected >=95% near-binary pixels, got {ratio:.2%}")

    def test_deskew_small_angle(self):
        # AC-110: 10° skew -> output upright (< 2°)
        rotated = _rotate(_make_staff_image(), 10.0)
        data = preprocess_score_image(_encode(rotated))
        img = _decode(data)
        angle = _dominant_line_angle(img)
        self.assertLess(abs(angle), 2.0,
                        f"expected < 2° residual, got {angle}")

    def test_deskew_small_negative_angle(self):
        # AC-110: -10° skew -> output upright (< 2°). OpenCV >= 4.5 reports this
        # tilt as ~80°, which used to be mistaken for an extreme angle.
        rotated = _rotate(_make_staff_image(), -10.0)
        data = preprocess_score_image(_encode(rotated))
        angle = _dominant_line_angle(_decode(data))
        self.assertLess(abs(angle), 2.0,
                        f"expected < 2° residual, got {angle}")

    def test_normalize_rect_angle_both_conventions(self):
        self.assertAlmostEqual(_normalize_rect_angle(80.0), -10.0)
        self.assertAlmostEqual(_normalize_rect_angle(10.0), 10.0)
        self.assertAlmostEqual(_normalize_rect_angle(-80.0), 10.0)
        self.assertAlmostEqual(_normalize_rect_angle(-10.0), -10.0)

    def test_deskew_large_angle_skipped(self):
        # AC-110: 20° skew exceeds the ±15° limit; no correction attempted,
        # pipeline still completes and returns valid JPEG.
        rotated = _rotate(_make_staff_image(), 20.0)
        data = preprocess_score_image(_encode(rotated))
        self.assertTrue(data.startswith(JPEG_MAGIC))
        self.assertIsNotNone(cv2.imdecode(
            np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR))

    def test_denoising_preserves_lines(self):
        # AC-111: speckle noise removed, thin staff lines stay dark
        img = _make_staff_image()
        rng = np.random.default_rng(7)
        noise = np.zeros_like(img)
        speckles = rng.random(img.shape) < 0.02
        noise[speckles] = 255  # dark speckles on white (binary-inv sense)
        noisy = cv2.subtract(img, noise)
        data = preprocess_score_image(_encode(noisy))
        out = cv2.cvtColor(_decode(data), cv2.COLOR_BGR2GRAY)
        # sample a line row: original lines were at y = 40
        self.assertLess(int(out[40, 150]), 128,
                        "staff line pixel should remain dark")

    def test_output_is_jpeg(self):
        # AC-112: any decodable input -> JPEG bytes
        data = preprocess_score_image(_encode(_make_staff_image()))
        self.assertTrue(data.startswith(JPEG_MAGIC))
        self.assertIsNotNone(cv2.imdecode(
            np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR))
        # PNG also accepted
        png = cv2.imencode(".png", _make_staff_image())[1].tobytes()
        data2 = preprocess_score_image(png)
        self.assertTrue(data2.startswith(JPEG_MAGIC))

    def test_corrupt_input_returns_original(self):
        # AC-113: garbage bytes -> identical bytes returned
        garbage = b"not an image"
        data = preprocess_score_image(garbage)
        self.assertEqual(data, garbage)
