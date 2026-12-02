from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np

DURATION_NAMES = {16: "whole", 8: "half", 4: "quarter", 2: "eighth", 1: "sixteenth"}
LETTERS = "CDEFGAB"
CLEF_OFFSET = {"treble": 2, "bass": -10}


def load_binary(path_or_array: str | Path | bytes | bytearray | np.ndarray) -> np.ndarray:
    if isinstance(path_or_array, (bytes, bytearray)):
        image = cv2.imdecode(np.frombuffer(path_or_array, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    elif isinstance(path_or_array, (str, Path)):
        image = cv2.imread(str(path_or_array), cv2.IMREAD_GRAYSCALE)
    elif isinstance(path_or_array, np.ndarray):
        if path_or_array.ndim == 2:
            image = path_or_array
        elif path_or_array.ndim == 3 and path_or_array.shape[2] == 3:
            image = cv2.cvtColor(path_or_array, cv2.COLOR_BGR2GRAY)
        elif path_or_array.ndim == 3 and path_or_array.shape[2] == 4:
            image = cv2.cvtColor(path_or_array, cv2.COLOR_BGRA2GRAY)
        else:
            image = None
    else:
        image = None

    if image is None or image.size == 0:
        raise ValueError("Could not decode the score image.")
    return cv2.threshold(image, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]


def find_staves(binary_image: np.ndarray) -> tuple[list[list[float]], list[list[int]]]:
    width = binary_image.shape[1]
    kernel_width = max(15, int(width * 0.45))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_width, 1))
    horizontal_lines = cv2.morphologyEx(binary_image, cv2.MORPH_OPEN, kernel)
    projection = np.count_nonzero(horizontal_lines, axis=1)
    rows = np.flatnonzero(projection >= max(5, int(width * 0.45)))
    if not len(rows):
        return [], []

    groups = []
    for row in rows:
        if groups and row - groups[-1][-1] <= 2:
            groups[-1].append(int(row))
        else:
            groups.append([int(row)])

    centers = [float(np.mean(group)) for group in groups]
    gaps = np.diff(centers)
    if not len(gaps):
        return [], []
    median_gap = float(np.median(gaps))
    within_staff_gaps = [gap for gap in gaps if gap <= median_gap]
    if not within_staff_gaps:
        return [], []
    spacing = float(np.median(within_staff_gaps))

    clusters = []
    for center, group in zip(centers, groups):
        if clusters and center - clusters[-1]["centers"][-1] <= spacing * 1.8:
            clusters[-1]["centers"].append(center)
            clusters[-1]["rows"].append(group)
        else:
            clusters.append({"centers": [center], "rows": [group]})

    staves = []
    staff_rows = []
    for cluster in clusters:
        for start in range(0, len(cluster["centers"]) - 4, 5):
            staff = cluster["centers"][start : start + 5]
            line_gaps = np.diff(staff)
            if all(spacing * 0.6 <= gap <= spacing * 1.5 for gap in line_gaps):
                staves.append(staff)
                staff_rows.extend(cluster["rows"][start : start + 5])
    return staves, staff_rows


def remove_staff_lines(binary_image: np.ndarray, line_rows: list[list[int]]) -> np.ndarray:
    cleaned = binary_image.copy()
    height = binary_image.shape[0]
    for group in line_rows:
        top, bottom = group[0], group[-1]
        above = binary_image[max(top - 1, 0)] == 0
        below = binary_image[min(bottom + 1, height - 1)] == 0
        cleaned[top : bottom + 1, above & below] = 0
    return cleaned


def prepare_page(path_or_array: str | Path | bytes | bytearray | np.ndarray) -> dict:
    binary_image = load_binary(path_or_array)
    staves, line_rows = find_staves(binary_image)
    spacing = (
        float(np.median([(staff[4] - staff[0]) / 4 for staff in staves]))
        if staves
        else 20.0
    )
    return {
        "bw": binary_image,
        "clean": remove_staff_lines(binary_image, line_rows),
        "staves": staves,
        "spacing": spacing,
    }


def count_noteheads(page: dict) -> int:
    binary_image = page["bw"]
    staves = page["staves"]
    if not staves:
        return 0

    image_width = binary_image.shape[1]
    kernel_width = max(15, int(image_width * 0.5))
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_width, 1))
    horizontal_lines = cv2.morphologyEx(binary_image, cv2.MORPH_OPEN, kernel)
    cleaned = cv2.subtract(binary_image, horizontal_lines)
    _, _, components, _ = cv2.connectedComponentsWithStats(cleaned, 8)

    left_edges = []
    for staff in staves:
        rows = [int(round(line)) for line in staff]
        line_pixels = [
            np.flatnonzero(horizontal_lines[row])
            for row in rows
            if np.any(horizontal_lines[row])
        ]
        left_edges.append(
            min((int(pixels.min()) for pixels in line_pixels), default=0)
        )

    count = 0
    for x, y, width, height, area in components[1:]:
        center_y = y + height / 2
        staff_index = min(
            range(len(staves)),
            key=lambda index: abs(np.mean(staves[index]) - center_y),
        )
        staff = staves[staff_index]
        spacing = float(np.mean(np.diff(staff)))
        if center_y < staff[0] - spacing or center_y > staff[-1] + spacing:
            continue
        if x < left_edges[staff_index] + 3.5 * spacing:
            continue
        if not 0.7 * spacing <= width <= 2.5 * spacing:
            continue
        if not 0.45 * spacing <= height <= 1.8 * spacing:
            continue
        if area < 0.25 * spacing * spacing:
            continue
        if 0.6 <= width / height <= 2.5:
            count += 1
    return count


def _longest_run(mask: np.ndarray) -> int:
    best = current = 0
    for value in mask:
        current = current + 1 if value else 0
        best = max(best, current)
    return best


def _count_runs(mask: np.ndarray, minimum_length: int) -> int:
    runs = current = 0
    for value in list(mask) + [False]:
        if value:
            current += 1
        else:
            if current >= minimum_length:
                runs += 1
            current = 0
    return runs


def analyze_note(page: dict, box: tuple[float, float, float, float]) -> dict | None:
    cleaned, spacing = page["clean"], page["spacing"]
    height, width = cleaned.shape
    pad_x = pad_y = int(spacing * 0.6)
    x0 = max(int(box[0]) - pad_x, 0)
    y0 = max(int(box[1]) - pad_y, 0)
    x1 = min(int(box[2]) + pad_x, width)
    y1 = min(int(box[3]) + pad_y, height)
    crop = cleaned[y0:y1, x0:x1] > 0
    if crop.size == 0 or crop.sum() == 0:
        return None

    column_runs = np.array([_longest_run(crop[:, column]) for column in range(crop.shape[1])])
    stem_length = int(column_runs.max())
    has_stem = stem_length > 2.2 * spacing
    stem_column = int(column_runs.argmax()) if has_stem else None

    without_stem = crop.copy()
    if has_stem:
        stem_width = max(1, int(spacing * 0.15))
        without_stem[
            :,
            max(stem_column - stem_width, 0) : stem_column + stem_width + 1,
        ] = False
        stem_rows = np.flatnonzero(crop[:, stem_column])
        stem_ends = (int(stem_rows.min()), int(stem_rows.max()))

    component_count, _, stats, _ = cv2.connectedComponentsWithStats(
        without_stem.astype(np.uint8),
        8,
    )
    best_component = None
    largest_area = 0
    for component in range(1, component_count):
        x, y, component_width, component_height, area = stats[component]
        if x == 0 or x + component_width >= without_stem.shape[1]:
            continue
        if component_height > 1.5 * spacing or component_width > 2.2 * spacing:
            continue
        if component_height < 0.4 * spacing or area / float(component_width * component_height) < 0.3:
            continue
        if has_stem:
            center_y = y + component_height / 2
            if min(abs(center_y - stem_ends[0]), abs(center_y - stem_ends[1])) > spacing:
                continue
        if area > largest_area:
            best_component = component
            largest_area = area

    if best_component is None:
        return None

    head_x, head_y, head_width, head_height, _ = stats[best_component]
    head_row = int(head_y + head_height / 2)
    head_right = int(head_x + head_width - 1)

    margin = max(1, int(spacing * 0.15)) + 1
    x_left = max(head_x - margin, 0)
    x_right = min(head_x + head_width + margin, crop.shape[1])
    y_top = max(head_y - 1, 0)
    y_bottom = min(head_y + head_height + 1, crop.shape[0])
    head_mask = crop[y_top:y_bottom, x_left:x_right].astype(np.uint8)
    contours, _ = cv2.findContours(head_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    solid_head = np.zeros_like(head_mask)
    cv2.drawContours(solid_head, contours, -1, 1, -1)
    fill_ratio = head_mask.sum() / max(1, solid_head.sum())
    filled = fill_ratio > 0.8

    flags = 0
    stem_up = None
    if has_stem:
        stem_rows = np.flatnonzero(crop[:, stem_column])
        top, bottom = int(stem_rows.min()), int(stem_rows.max())
        stem_up = abs(head_row - bottom) < abs(head_row - top)
        tip = top if stem_up else bottom
        span = int(spacing * 2.4)
        if stem_up:
            region_top = tip - int(spacing * 0.3)
            region_bottom = tip + span
        else:
            region_top = tip - span
            region_bottom = tip + int(spacing * 0.3)
        region_top = max(region_top, 0)
        region_bottom = min(region_bottom, crop.shape[0])
        best_runs = 0
        for offset in (
            int(spacing * 0.45),
            int(spacing * 0.7),
            -int(spacing * 0.45),
            -int(spacing * 0.7),
        ):
            column = stem_column + offset
            if 0 <= column < crop.shape[1]:
                best_runs = max(
                    best_runs,
                    _count_runs(
                        crop[region_top:region_bottom, column],
                        max(2, int(spacing * 0.25)),
                    ),
                )
        flags = min(best_runs, 2)

    dot_left = head_right + int(spacing * 0.25)
    dot_right = head_right + int(spacing * 1.4)
    dot_top = head_row - int(spacing * 0.7)
    dot_bottom = head_row + int(spacing * 0.7)
    dot_region = without_stem[max(dot_top, 0) : dot_bottom, max(dot_left, 0) : dot_right]
    dotted = False
    if dot_region.size:
        count, _, dot_stats, _ = cv2.connectedComponentsWithStats(
            dot_region.astype(np.uint8),
            8,
        )
        for component in range(1, count):
            component_width = dot_stats[component, cv2.CC_STAT_WIDTH]
            component_height = dot_stats[component, cv2.CC_STAT_HEIGHT]
            area = dot_stats[component, cv2.CC_STAT_AREA]
            if (
                component_width <= spacing * 0.6
                and component_height <= spacing * 0.6
                and area >= (spacing * 0.15) ** 2
                and abs(component_width - component_height) <= spacing * 0.25
            ):
                dotted = True
                break

    if not filled:
        base_duration = 8 if has_stem else 16
    else:
        base_duration = {0: 4, 1: 2, 2: 1}[flags] if has_stem else 4
    duration = base_duration * 1.5 if dotted else base_duration

    return {
        "head_x": x0 + (head_x + head_right) / 2,
        "head_y": y0 + head_row,
        "filled": bool(filled),
        "fill_ratio": round(float(fill_ratio), 2),
        "has_stem": bool(has_stem),
        "stem_up": stem_up,
        "flags": int(flags),
        "dotted": bool(dotted),
        "duration": duration,
        "name": ("dotted " if dotted else "") + DURATION_NAMES[base_duration],
    }


def nearest_staff(page: dict, y: float) -> list[float]:
    if not page["staves"]:
        raise ValueError("No staff lines found in the image.")
    return min(
        page["staves"],
        key=lambda staff: 0
        if staff[0] <= y <= staff[4]
        else min(abs(y - staff[0]), abs(y - staff[4])),
    )


def head_to_abc_pitch(page: dict, head_y: float, clef: str = "treble") -> str:
    if clef not in CLEF_OFFSET:
        raise ValueError(f"Unsupported clef: {clef}")
    staff = nearest_staff(page, head_y)
    spacing = (staff[4] - staff[0]) / 4
    step = round((staff[4] - head_y) / (spacing / 2))
    index = step + CLEF_OFFSET[clef]
    octave = 4 + index // 7
    letter = LETTERS[index % 7]
    if octave <= 4:
        return letter + "," * (4 - octave)
    return letter.lower() + "'" * (octave - 5)


def abc_length(duration: int | float) -> str:
    """Convert sixteenth-note units into a suffix for an L:1/16 ABC header."""
    value = Fraction(str(duration)).limit_denominator(32)
    if value == 1:
        return ""
    return (
        str(value.numerator)
        if value.denominator == 1
        else f"{value.numerator}/{value.denominator}"
    )
