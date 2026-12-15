"""Helpers for moving Qt images into the OCR engine's BGR format."""

from __future__ import annotations

import numpy as np
from PySide6.QtCore import QRect, QSize
from PySide6.QtGui import QImage


def qimage_to_bgr(image: QImage) -> np.ndarray:
    """Return a contiguous BGR uint8 array without altering the source image."""
    if image.isNull() or image.width() == 0 or image.height() == 0:
        raise ValueError("cannot convert an empty image")

    converted = image.convertToFormat(QImage.Format.Format_BGR888)
    width, height = converted.width(), converted.height()
    bytes_per_line = converted.bytesPerLine()
    buffer = np.frombuffer(
        converted.constBits(),
        dtype=np.uint8,
        count=bytes_per_line * height,
    )
    rows = buffer.reshape(height, bytes_per_line)
    return rows[:, : width * 3].reshape(height, width, 3).copy()


def crop_screen_selection(
    image: QImage,
    logical_rect: QRect,
    logical_size: QSize,
    device_pixel_ratio: float,
) -> QImage:
    """Map a logical selection on one screen to physical image pixels."""
    if image.isNull():
        raise ValueError("cannot crop an empty screenshot")
    if device_pixel_ratio <= 0:
        raise ValueError("device pixel ratio must be positive")

    bounds = QRect(0, 0, logical_size.width(), logical_size.height())
    clipped = logical_rect.normalized().intersected(bounds)
    if clipped.width() <= 0 or clipped.height() <= 0:
        raise ValueError("selection is empty")

    left = round(clipped.x() * device_pixel_ratio)
    top = round(clipped.y() * device_pixel_ratio)
    right = round((clipped.x() + clipped.width()) * device_pixel_ratio)
    bottom = round((clipped.y() + clipped.height()) * device_pixel_ratio)
    physical = QRect(left, top, right - left, bottom - top).intersected(image.rect())
    if physical.width() <= 0 or physical.height() <= 0:
        raise ValueError("selection falls outside the screenshot")
    return image.copy(physical)
