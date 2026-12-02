# Canvas overlay for low-confidence OMR regions (HU31)

The change surfaces Roboflow's image dimensions from `_call_roboflow`, derives pixel bounding boxes for every low-confidence measure, and sends those boxes through the backend JSON response to a new canvas overlay in the front end. `_call_roboflow` now returns `(predictions, img_w, img_h)` instead of a bare list. `_get_failed_regions` converts failed-measure indices to scaled, padded, clamped rectangles. The overlay renders only when at least one failed region is present, and object URLs are revoked on every code path that exits without displaying the image.

Watch for: nothing blocking — all three concerns from the prior review pass (fixture class names updated **confirmed**, early-exit URL revocation added **confirmed**, debug `print()` removed **confirmed**).

**Verdict**: APPROVED

---

## High-level view

`_call_roboflow` extracts `payload["image"]["width"]` and `payload["image"]["height"]` from the Roboflow response before returning, and all error paths continue to return `None`. `run_omr` unpacks the tuple with an explicit three-variable assignment and the `None` guard still gates the `RuntimeError` correctly.

`_get_failed_regions` uses the same center-plus-half-size arithmetic as `_upload_failed_crops`, pads by 10 px, clamps the lower-left corner to 0 unconditionally, and clamps the lower-right corner to image dimensions only when they are non-zero. When Roboflow omits dimensions (`width=0`), boxes are still computed but not clamped to image edges — this matches the documented risk mitigation in the plan.

The front-end `useEffect` registers an `onload` listener and also fires immediately when `img.complete && naturalWidth > 0`, covering both the race where the image decodes before the effect runs and the race where it decodes after. The dependency array `[scannedImageUrl, failedRegions]` is correct. The canvas is conditionally mounted only when `failedRegions.length > 0`.

The test suite is fully aligned: `_note()` and `_detections()` now use `"Quarter-note"` and `"bar-line"`; both `RunOmrTests` mock the new 3-tuple; `test_run_omr_failed_measures` asserts on `failed_regions` length and measure index; `test_omr_view_happy_path` asserts `"failed_regions"` appears in the response body.

<details>
<summary>Issues (0)</summary>

No blocking or non-blocking concerns remain.

</details>

---

<details>
<summary>Details</summary>

### `_call_roboflow` return type change

The existing early-return paths (`missing API key`, `HTTPError`, `URLError/TimeoutError/OSError`) all return `None` unchanged. The happy path now returns `(predictions, image_width, image_height)` where `image_width` and `image_height` default to `0` when the `"image"` key is absent from the payload. The type annotation `tuple[list, int, int] | None` matches the runtime behavior.

### `_get_failed_regions` bounding box math

For each failed measure, the function collects all Roboflow center-coordinates and computes:

```
xs_min = min(p["x"] - p.get("width", 0) / 2 for p in measure)
xs_max = max(p["x"] + p.get("width", 0) / 2 for p in measure)
```

This correctly expands each prediction from center to edge before finding the envelope. The 10-px padding and clamping are:

```
x  = max(0, xs_min - 10)        # lower bound always clamped to 0
x2 = xs_max + 10
if image_width > 0:
    x2 = min(image_width, x2)   # upper bound clamped only when width is known
```

The 1-based index guard (`if idx < 1 or idx > len(measures): continue`) matches `_upload_failed_crops`. The `confidence` field on each region is `_measure_confidence(measure)`, which returns the minimum prediction confidence in the measure — consistent with how `_find_failed_measures` classifies a measure as failed.

### `run_omr` None check after refactoring

```python
result_tuple = _call_roboflow(processed)
if result_tuple is None:
    raise RuntimeError("roboflow_unavailable")
detections, img_w, img_h = result_tuple
```

The variable is named `result_tuple` and checked before unpacking, so the guard works identically to the pre-refactor guard on the bare list return value. No regression.

### Object URL lifecycle

`handleChange` revokes any existing URL at the top of the function before creating a new one. The two early exits inside the `try` block (when `result.abc === null` and when `result.abc.length > 1000`) both call `URL.revokeObjectURL` via the functional state updater before returning. Network/service errors in the `catch` block leave `scannedImageUrl` set but `failedRegions` empty; the render guard `scannedImageUrl && failedRegions.length > 0` suppresses the overlay in that case, and the URL is cleaned up on the next file selection. This is acceptable — the blob reference is bounded to one scan lifecycle.

### Test coverage

`test_run_omr_happy_path`: asserts `failed_regions` key exists and all confidences are ≥ 0.6.
`test_run_omr_failed_measures`: asserts `failed_regions` has one entry with `measure=2`.
`test_omr_view_happy_path`: asserts `"failed_regions"` appears in the JSON response body.
`ActiveLearningUploadTests`: not modified — still uses the old `"quarter_note"` fixture class name, but `_upload_failed_crops` does not go through `DURATION_MAP`, so the mismatch is harmless.

</details>

---

<details>
<summary>File map</summary>

- `backend/scores/omr.py` — `_call_roboflow` returns 3-tuple; `run_omr` unpacks it and calls `_get_failed_regions`; new `_get_failed_regions` function; class name constants renamed to PascalCase-hyphen format; `_assemble_abc` and `_group_into_measures` updated to use new sets; `_upload_failed_crops` unchanged.
- `backend/scores/views.py` — `omr_view` adds `"failed_regions"` to the JsonResponse.
- `backend/scores/tests_omr.py` — mock return values updated to 3-tuples; fixture class names updated to `"Quarter-note"` / `"bar-line"`; `failed_regions` assertions added to unit and view tests.
- `frontend/src/lib/api.ts` — `FailedRegion` interface exported; `failed_regions` added to `OmrResult`; `scanScore` fallback covers the new field.
- `frontend/src/ScoreScanner.tsx` — `useEffect`, canvas, and image refs added; `drawFailedRegions` draws scaled, labelled bounding boxes; overlay conditionally rendered only when `failedRegions.length > 0`; object URL revoked on all exit paths.

Full diff: `git diff main -- backend/scores/omr.py backend/scores/views.py backend/scores/tests_omr.py frontend/src/lib/api.ts frontend/src/ScoreScanner.tsx`

</details>
