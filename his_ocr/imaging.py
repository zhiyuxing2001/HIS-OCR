"""Small OpenCV-free image operations used by the OCR runtime."""

from __future__ import annotations

import io

import numpy as np
from PIL import Image, ImageDraw, ImageOps


def decode_bgr(data: bytes) -> np.ndarray | None:
    """Decode image bytes into a BGR uint8 array, or return None if invalid."""

    try:
        with Image.open(io.BytesIO(data)) as source:
            source = ImageOps.exif_transpose(source)
            source.load()
            rgb = source.convert("RGB")
            return np.ascontiguousarray(np.asarray(rgb)[:, :, ::-1])
    except Exception:  # noqa: BLE001 - malformed image inputs are user data
        return None


def bgr_to_gray(image: np.ndarray) -> np.ndarray:
    """Convert a BGR/BGRA image to a uint8 grayscale array."""

    if image.ndim == 2:
        return image
    if image.ndim == 3 and image.shape[2] == 4:
        image = image[:, :, :3]
    if image.ndim != 3 or image.shape[2] != 3:
        raise ValueError("expected a BGR or BGRA image")
    rgb = image[:, :, ::-1]
    return np.asarray(Image.fromarray(rgb).convert("L"))


def resize_bilinear(image: np.ndarray, width: int, height: int) -> np.ndarray:
    """Resize with the same half-pixel-centered bilinear mapping as OpenCV."""

    source_height, source_width = image.shape[:2]
    if source_width == width and source_height == height:
        return image.copy()
    if width <= 0 or height <= 0:
        raise ValueError("resize dimensions must be positive")

    x = (np.arange(width) + 0.5) * (source_width / width) - 0.5
    y = (np.arange(height) + 0.5) * (source_height / height) - 0.5
    x0 = np.floor(x).astype(np.intp)
    y0 = np.floor(y).astype(np.intp)
    x1 = x0 + 1
    y1 = y0 + 1
    wx = (x - x0).astype(np.float32)[None, :, None]
    wy = (y - y0).astype(np.float32)[:, None, None]
    x0 = np.clip(x0, 0, source_width - 1)
    x1 = np.clip(x1, 0, source_width - 1)
    y0 = np.clip(y0, 0, source_height - 1)
    y1 = np.clip(y1, 0, source_height - 1)
    top_left = image[np.ix_(y0, x0)].astype(np.float32)
    top_right = image[np.ix_(y0, x1)].astype(np.float32)
    bottom_left = image[np.ix_(y1, x0)].astype(np.float32)
    bottom_right = image[np.ix_(y1, x1)].astype(np.float32)
    top = top_left * (1 - wx) + top_right * wx
    bottom = bottom_left * (1 - wx) + bottom_right * wx
    result = np.clip(np.round(top * (1 - wy) + bottom * wy), 0, 255)
    return result.astype(np.uint8)


def otsu_threshold(gray: np.ndarray) -> float:
    """Return the Otsu threshold for an 8-bit grayscale image."""

    histogram = np.bincount(gray.ravel(), minlength=256).astype(np.float64)
    total = float(gray.size)
    sum_all = float(np.dot(np.arange(256), histogram))
    sum_background = 0.0
    weight_background = 0.0
    best = -1.0
    threshold = 0.0
    for value in range(256):
        weight_background += histogram[value]
        if weight_background == 0:
            continue
        weight_foreground = total - weight_background
        if weight_foreground == 0:
            break
        sum_background += value * histogram[value]
        mean_background = sum_background / weight_background
        mean_foreground = (sum_all - sum_background) / weight_foreground
        between = (
            weight_background
            * weight_foreground
            * (mean_background - mean_foreground) ** 2
        )
        if between > best:
            best = between
            threshold = float(value)
    return threshold


def binary_inverse(gray: np.ndarray, threshold: float) -> np.ndarray:
    """Apply OpenCV's THRESH_BINARY_INV semantics."""

    return np.where(gray <= threshold, 255, 0).astype(np.uint8)


def _morph_axis(
    image: np.ndarray,
    length: int,
    axis: int,
    *,
    operation: str,
) -> np.ndarray:
    anchor = length // 2
    after = length - 1 - anchor
    padding = [(0, 0), (0, 0)]
    padding[axis] = (anchor, after)
    if operation == "dilate":
        padded = np.pad(image, padding, mode="constant", constant_values=0)
        windows = np.lib.stride_tricks.sliding_window_view(padded, length, axis=axis)
        return windows.max(axis=-1).astype(np.uint8)
    padded = np.pad(image, padding, mode="constant", constant_values=255)
    windows = np.lib.stride_tricks.sliding_window_view(padded, length, axis=axis)
    return windows.min(axis=-1).astype(np.uint8)


def morph_open(binary: np.ndarray, horizontal_length: int, vertical_length: int):
    """Apply OpenCV's rectangular MORPH_OPEN to a binary uint8 image."""

    horizontal = _morph_axis(
        _morph_axis(binary, horizontal_length, 1, operation="erode"),
        horizontal_length,
        1,
        operation="dilate",
    )
    vertical = _morph_axis(
        _morph_axis(binary, vertical_length, 0, operation="erode"),
        vertical_length,
        0,
        operation="dilate",
    )
    return horizontal, vertical


def dilate_binary_2x2(mask: np.ndarray) -> np.ndarray:
    """OpenCV-compatible 2x2 dilation with the default anchor."""

    height, width = mask.shape
    padded = np.zeros((height + 1, width + 1), dtype=bool)
    padded[1:, 1:] = mask.astype(bool)
    return (
        padded[:height, :width]
        | padded[1:, :width]
        | padded[:height, 1:]
        | padded[1:, 1:]
    )


def connected_components(mask: np.ndarray) -> list[np.ndarray]:
    """Return 8-connected component pixel coordinates in row-major order."""

    height, width = mask.shape
    mask = mask.astype(bool, copy=False)
    visited = np.zeros(mask.shape, dtype=bool)
    ys, xs = np.nonzero(mask)
    components: list[np.ndarray] = []
    for start_y, start_x in zip(ys.tolist(), xs.tolist()):
        if visited[start_y, start_x]:
            continue
        visited[start_y, start_x] = True
        stack = [(start_y, start_x)]
        points: list[tuple[int, int]] = []
        while stack:
            y, x = stack.pop()
            points.append((x, y))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    if dx == 0 and dy == 0:
                        continue
                    ny = y + dy
                    nx = x + dx
                    if (
                        0 <= ny < height
                        and 0 <= nx < width
                        and mask[ny, nx]
                        and not visited[ny, nx]
                    ):
                        visited[ny, nx] = True
                        stack.append((ny, nx))
        components.append(np.asarray(points, dtype=np.float64))
    return components


def _convex_hull(points: np.ndarray) -> np.ndarray:
    unique = sorted(set(map(tuple, points.tolist())))
    if len(unique) <= 1:
        return np.asarray(unique, dtype=np.float64)

    def cross(origin, first, second):
        return (first[0] - origin[0]) * (second[1] - origin[1]) - (
            first[1] - origin[1]
        ) * (second[0] - origin[0])

    lower: list[tuple[float, float]] = []
    for point in unique:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], point) <= 0:
            lower.pop()
        lower.append(point)
    upper: list[tuple[float, float]] = []
    for point in reversed(unique):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], point) <= 0:
            upper.pop()
        upper.append(point)
    return np.asarray(lower[:-1] + upper[:-1], dtype=np.float64)


def minimum_area_rectangle(points: np.ndarray) -> tuple[np.ndarray, float]:
    """Return a four-corner minimum-area rectangle and its shorter side."""

    hull = _convex_hull(points.reshape(-1, 2))
    if len(hull) == 0:
        empty = np.empty((4, 2), dtype=np.float64)
        return empty, 0.0
    if len(hull) == 1:
        return np.repeat(hull, 4, axis=0), 0.0

    best_area = None
    best_corners = None
    best_short = 0.0
    for index in range(len(hull)):
        start = hull[index]
        end = hull[(index + 1) % len(hull)]
        delta = end - start
        length = float(np.hypot(delta[0], delta[1]))
        if length <= 0:
            continue
        ux, uy = delta[0] / length, delta[1] / length
        vx, vy = -uy, ux
        along = hull[:, 0] * ux + hull[:, 1] * uy
        across = hull[:, 0] * vx + hull[:, 1] * vy
        u0, u1 = float(along.min()), float(along.max())
        v0, v1 = float(across.min()), float(across.max())
        area = (u1 - u0) * (v1 - v0)
        if best_area is None or area < best_area - 1e-9:
            best_area = area
            best_corners = np.array(
                [
                    [u0 * ux + v0 * vx, u0 * uy + v0 * vy],
                    [u1 * ux + v0 * vx, u1 * uy + v0 * vy],
                    [u1 * ux + v1 * vx, u1 * uy + v1 * vy],
                    [u0 * ux + v1 * vx, u0 * uy + v1 * vy],
                ],
                dtype=np.float64,
            )
            best_short = min(u1 - u0, v1 - v0)
    if best_corners is None:
        best_corners = np.repeat(hull[:1], 4, axis=0)
    return best_corners, best_short


def polygon_mean(bitmap: np.ndarray, polygon: np.ndarray) -> float:
    """Mean of a bitmap inside a polygon, using the bounding box for masking."""

    height, width = bitmap.shape[:2]
    polygon = np.asarray(polygon, dtype=np.int32).reshape(-1, 2)
    xmin = int(np.clip(np.floor(polygon[:, 0].min()), 0, width - 1))
    xmax = int(np.clip(np.ceil(polygon[:, 0].max()), 0, width - 1))
    ymin = int(np.clip(np.floor(polygon[:, 1].min()), 0, height - 1))
    ymax = int(np.clip(np.ceil(polygon[:, 1].max()), 0, height - 1))
    mask_image = Image.new("L", (xmax - xmin + 1, ymax - ymin + 1), 0)
    shifted = [(int(x) - xmin, int(y) - ymin) for x, y in polygon.tolist()]
    ImageDraw.Draw(mask_image).polygon(shifted, fill=1)
    mask = np.asarray(mask_image, dtype=bool)
    if not mask.any():
        return 0.0
    region = bitmap[ymin : ymax + 1, xmin : xmax + 1]
    return float(region[mask].mean())


def perspective_coefficients(
    destination: np.ndarray,
    source: np.ndarray,
) -> tuple[float, float, float, float, float, float, float, float]:
    """Return Pillow PERSPECTIVE coefficients mapping destination to source."""

    matrix = []
    vector = []
    for (x, y), (u, v) in zip(destination, source, strict=True):
        matrix.append([x, y, 1, 0, 0, 0, -u * x, -u * y])
        vector.append(u)
        matrix.append([0, 0, 0, x, y, 1, -v * x, -v * y])
        vector.append(v)
    solution = np.linalg.solve(np.asarray(matrix), np.asarray(vector))
    return tuple(float(value) for value in solution)
