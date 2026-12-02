# Implementation Plan — HU31: Canvas overlay for low-confidence OMR regions

## Context from codebase exploration

**`backend/scores/omr.py`**
- `_call_roboflow` returns `list | None` (predictions list). The Roboflow payload already contains
  `payload['image']` with `width` and `height`, but those fields are discarded today.
- `run_omr` returns `{ abc, failed_measures, confidence_map }` — no `failed_regions` key yet.
- `_upload_failed_crops` already computes bounding boxes using `xs/xe/ys/ye` min/max over predictions
  in a measure, clamped with `max(0, int(...))` / `min(img.shape[N], int(...))`. Use the same pattern
  for `_get_failed_regions`, but clamp against `image_width/image_height` from Roboflow instead of
  the OpenCV array dimensions.

**`backend/scores/tests_omr.py`**
- `RunOmrTests.test_run_omr_happy_path` and `test_run_omr_failed_measures` mock `_call_roboflow`
  and assert on the returned dict keys **by name**. After this change `_call_roboflow` will return a
  tuple, so both tests must be updated to match the new return type.
- `OmrViewTests.test_omr_view_happy_path` patches `run_omr` with a hard-coded dict that lacks
  `failed_regions`. That test must add `"failed_regions": []` to the fake result, and the assertion
  must check that `"failed_regions"` is present in the response body.
- `ActiveLearningUploadTests` does not touch `_call_roboflow` or `run_omr` — no changes needed.

**`backend/scores/views.py`**
- `omr_view` builds `JsonResponse({ abc, failed_measures, confidence_map })`. Need to add
  `"failed_regions": result["failed_regions"]`.

**`frontend/src/lib/api.ts`**
- `OmrResult` interface does not yet include `failed_regions`.
- `scanScore` fallback does not yet include `failed_regions`.

**`frontend/src/ScoreScanner.tsx`**
- Imports `useRef`, `useState`, `ChangeEvent` — needs `useEffect` added.
- No image state, no canvas refs, no `FailedRegion` handling.
- The feedback `<p>` is the last element in the returned JSX — the canvas section goes after it.

---

## Risks and edge cases

| Risk | Mitigation |
|---|---|
| `_call_roboflow` return type change breaks two existing tests that mock it | Tests are updated in item 1 to unpack `(detections, _, _)` from the mock return value |
| Roboflow returns `image.width = 0` or `image.height = 0` | The bounding box formulas guard with `if image_width > 0` / `if image_height > 0` before clamping, so boxes are still computed (just not clamped to image edges) |
| A failed measure index out of range | `measures[idx-1]` is guarded with `0 < idx <= len(measures)` check (same guard as `_upload_failed_crops`) |
| `useEffect` referencing stale `failedRegions` | `failedRegions` is included in the dependency array — effect re-runs on every new scan result |
| Image not yet loaded when `useEffect` fires | The effect attaches `onload` to `imgRef.current` AND calls `drawFailedRegions` immediately if `naturalWidth > 0` (image already decoded) |
| Object URL leak on repeated scans | Previous URL is revoked at the top of `handleChange` before creating the new one |
| `canvasRef.current` is null inside `onload` | The `useEffect` captures `canvasRef.current` before attaching `onload`; the render guard (`scannedImageUrl && failedRegions.length > 0`) keeps the canvas mounted |

---

## Implementation Plan

- [ ] 1. Update `_call_roboflow` and `run_omr` in `backend/scores/omr.py`; update the two affected
         test helpers in `backend/scores/tests_omr.py` to match.

  **`_call_roboflow`**: inside the `try` block, after `predictions = payload.get("predictions", [])`,
  extract image dimensions:
  ```python
  img_meta = payload.get("image", {})
  image_width = img_meta.get("width", 0)
  image_height = img_meta.get("height", 0)
  return predictions, image_width, image_height
  ```
  Change the return type annotation to `tuple[list, int, int] | None`. All existing early-return error
  paths already `return None` — keep them as-is.

  **`run_omr`**: change the assignment line and None check:
  ```python
  roboflow_result = _call_roboflow(processed)
  if roboflow_result is None:
      raise RuntimeError("roboflow_unavailable")
  detections, img_w, img_h = roboflow_result
  ```
  After `failed_measures = _find_failed_measures(measures)`, call the new helper:
  ```python
  failed_regions = _get_failed_regions(measures, failed_measures, img_w, img_h)
  ```
  Add `"failed_regions": failed_regions` to the returned dict.

  **Tests in `tests_omr.py`**: both `test_run_omr_happy_path` and `test_run_omr_failed_measures`
  set `mock_roboflow.return_value = _detections(...)`. Change those to:
  ```python
  mock_roboflow.return_value = (_detections(...), 800, 600)
  ```
  Also add `self.assertIn("failed_regions", result)` to `test_run_omr_happy_path`.
  In `test_omr_view_happy_path`, add `"failed_regions": []` to `fake_result` and add
  `self.assertIn("failed_regions", body)` to the assertions.

  Files: `backend/scores/omr.py`, `backend/scores/tests_omr.py`

  Verify: `python manage.py test scores.tests_omr` from `backend/` — all 7 existing tests pass.

---

- [ ] 2. Add `_get_failed_regions` to `backend/scores/omr.py`.

  Place this function immediately before `run_omr` (between `_find_failed_measures` and `run_omr`):
  ```python
  def _get_failed_regions(
      measures: list[list],
      failed_indices: list[int],
      image_width: int,
      image_height: int,
  ) -> list[dict]:
      """Pixel bounding boxes for failed measures, in Roboflow image coordinates."""
      regions = []
      for idx in failed_indices:
          if not (0 < idx <= len(measures)):
              continue
          measure = measures[idx - 1]
          if not measure:
              continue
          xs = [p["x"] - p.get("width", 0) / 2 for p in measure]
          xe = [p["x"] + p.get("width", 0) / 2 for p in measure]
          ys = [p["y"] - p.get("height", 0) / 2 for p in measure]
          ye = [p["y"] + p.get("height", 0) / 2 for p in measure]
          x = max(0, min(xs) - 10)
          y = max(0, min(ys) - 10)
          x2 = (min(image_width, max(xe) + 10) if image_width > 0 else max(xe) + 10)
          y2 = (min(image_height, max(ye) + 10) if image_height > 0 else max(ye) + 10)
          regions.append({
              "measure": idx,
              "x": int(x),
              "y": int(y),
              "width": int(x2 - x),
              "height": int(y2 - y),
              "confidence": _measure_confidence(measure),
          })
      return regions
  ```

  Files: `backend/scores/omr.py`

  Verify: `python manage.py test scores.tests_omr` — all tests still pass (the new function is called
  by `run_omr` which is already tested in item 1).

---

- [ ] 3. Update `omr_view` in `backend/scores/views.py`.

  In the final `JsonResponse` of `omr_view`, add the `failed_regions` key:
  ```python
  return JsonResponse({
      "abc": result["abc"],
      "failed_measures": result["failed_measures"],
      "confidence_map": result["confidence_map"],
      "failed_regions": result["failed_regions"],
  })
  ```

  Files: `backend/scores/views.py`

  Verify: `python manage.py test scores` — all scores tests pass, including `test_omr_view_happy_path`
  which was updated in item 1 to assert `"failed_regions"` is in the response.

---

- [ ] 4. Update `frontend/src/lib/api.ts` — add `FailedRegion` interface and update `OmrResult`.

  Before the `OmrResult` interface declaration, add:
  ```typescript
  export interface FailedRegion {
    measure: number;
    x: number;
    y: number;
    width: number;
    height: number;
    confidence: number;
  }
  ```

  Add to `OmrResult`:
  ```typescript
  failed_regions: FailedRegion[];
  ```

  In the `scanScore` return statement (the payload mapping object), add:
  ```typescript
  failed_regions: Array.isArray(payload.failed_regions) ? payload.failed_regions : [],
  ```

  Files: `frontend/src/lib/api.ts`

  Verify: `npx tsc --noEmit` from `frontend/` — 0 TypeScript errors.

---

- [ ] 5. Update `frontend/src/ScoreScanner.tsx` — add canvas overlay for low-confidence regions.

  **Imports**: add `useEffect` to the existing React import. Add `FailedRegion` to the import from
  `./lib/api`:
  ```typescript
  import { useRef, useState, useEffect, type ChangeEvent } from "react";
  import { scanScore, OmrServiceError, type OmrResult, type FailedRegion } from "./lib/api";
  ```

  **New state and refs** (add inside the component, after the existing `feedback` state):
  ```typescript
  const [scannedImageUrl, setScannedImageUrl] = useState<string | null>(null);
  const [scannedFile, setScannedFile] = useState<File | null>(null);
  const [failedRegions, setFailedRegions] = useState<FailedRegion[]>([]);
  const imgRef = useRef<HTMLImageElement>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  ```

  **`drawFailedRegions` helper** (define outside the component, before the export):
  ```typescript
  function drawFailedRegions(
    img: HTMLImageElement,
    canvas: HTMLCanvasElement,
    regions: FailedRegion[],
  ) {
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const scaleX = img.clientWidth / img.naturalWidth;
    const scaleY = img.clientHeight / img.naturalHeight;
    canvas.width = img.clientWidth;
    canvas.height = img.clientHeight;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    regions.forEach((r) => {
      const x = r.x * scaleX;
      const y = r.y * scaleY;
      const w = r.width * scaleX;
      const h = r.height * scaleY;
      ctx.fillStyle = "rgba(220, 38, 38, 0.25)";
      ctx.fillRect(x, y, w, h);
      ctx.strokeStyle = "rgb(220, 38, 38)";
      ctx.lineWidth = 2;
      ctx.strokeRect(x, y, w, h);
      ctx.fillStyle = "rgb(220, 38, 38)";
      ctx.fillRect(x, Math.max(0, y - 20), 70, 20);
      ctx.fillStyle = "white";
      ctx.font = "bold 12px sans-serif";
      ctx.fillText(`Compás ${r.measure}`, x + 4, Math.max(14, y - 5));
    });
  }
  ```

  **`handleChange` changes**:
  - At the top of the function (before the `if (!file) return` guard), add the cleanup block:
    ```typescript
    if (scannedImageUrl) URL.revokeObjectURL(scannedImageUrl);
    setScannedImageUrl(null);
    setScannedFile(null);
    setFailedRegions([]);
    ```
  - After the size/type validation passes (i.e., after the `MAX_BYTES` check and after the
    `hasContent` confirm dialog, but *before* `setLoadingState(true)`), create the object URL:
    ```typescript
    const imageUrl = URL.createObjectURL(file);
    setScannedImageUrl(imageUrl);
    setScannedFile(file);
    ```
  - After `onResult(result.abc)` and after the `setFeedback(...)` call, add:
    ```typescript
    setFailedRegions(result.failed_regions);
    ```

  **`useEffect`** (add after `handleChange`, before the return):
  ```typescript
  useEffect(() => {
    if (!scannedImageUrl || failedRegions.length === 0 || !imgRef.current || !canvasRef.current) {
      if (canvasRef.current) {
        const ctx = canvasRef.current.getContext("2d");
        ctx?.clearRect(0, 0, canvasRef.current.width, canvasRef.current.height);
      }
      return;
    }
    const img = imgRef.current;
    const canvas = canvasRef.current;
    const draw = () => drawFailedRegions(img, canvas, failedRegions);
    img.addEventListener("load", draw);
    if (img.naturalWidth > 0) draw();
    return () => img.removeEventListener("load", draw);
  }, [scannedImageUrl, failedRegions]);
  ```

  **JSX** (add after the existing `{feedback && !loading ? (...) : null}` block):
  ```tsx
  {scannedImageUrl && failedRegions.length > 0 && (
    <div className="mt-4">
      <p className="text-sm font-medium text-red-600 mb-2">Regiones con baja confianza:</p>
      <div className="relative inline-block w-full">
        <img
          ref={imgRef}
          src={scannedImageUrl}
          alt="Partitura escaneada"
          className="max-w-full h-auto block"
        />
        <canvas
          ref={canvasRef}
          className="absolute inset-0 pointer-events-none"
        />
      </div>
    </div>
  )}
  ```

  Note: `scannedFile` is set alongside `scannedImageUrl` for future use (e.g. re-submit the crop).
  It is not used in the render path today. TypeScript will warn about an unused variable — either
  remove it if no other HU reads it, or suppress with `void scannedFile` / prefix with `_`.
  Given the HU description does not require retake-from-crop functionality, omit `scannedFile` and
  its setter from this implementation to keep the diff minimal. Only keep `scannedImageUrl` for
  the object URL and clean-up.

  Files: `frontend/src/ScoreScanner.tsx`

  Verify: `npx tsc --noEmit` from `frontend/` — 0 TypeScript errors.

---

## Verification sequence (run in order)

1. `cd backend && python manage.py test scores` — all scores tests pass (backend).
2. `cd frontend && npx tsc --noEmit` — 0 TypeScript errors (frontend types).
3. Manual smoke check: upload a score image with the dev server running. When the backend returns
   `failed_regions` with at least one entry, the red bounding boxes and "Compás N" labels must
   appear overlaid on the image below the feedback message.
