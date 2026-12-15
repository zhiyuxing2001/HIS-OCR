"""Load user-selected local image files into BGR NumPy arrays."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np

SUPPORTED_IMAGE_SUFFIXES = frozenset(
    {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp"}
)
MAX_IMAGE_FILE_BYTES = 50 * 1024 * 1024
MAX_IMAGE_PIXELS = 40_000_000


class ImageFileError(RuntimeError):
    """Raised when a local image file cannot be accepted or decoded."""


def load_image_file(
    path: Path,
    *,
    max_bytes: int = MAX_IMAGE_FILE_BYTES,
    max_pixels: int = MAX_IMAGE_PIXELS,
) -> np.ndarray:
    """Read a supported local image without modifying or copying the file."""
    path = Path(path)
    if path.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES:
        raise ImageFileError(f"不支持的图片格式: {path.suffix or '(无扩展名)'}")
    if not path.is_file():
        raise ImageFileError(f"文件不存在或不是普通文件: {path}")

    try:
        size = path.stat().st_size
    except OSError as exc:
        raise ImageFileError(f"无法读取文件信息: {exc}") from exc
    if size > max_bytes:
        raise ImageFileError(f"图片文件过大（{size} 字节），上限为 {max_bytes} 字节。")
    if size == 0:
        raise ImageFileError("图片文件为空。")

    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ImageFileError(f"无法读取图片文件: {exc}") from exc

    image = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ImageFileError("无法解码图片，文件可能已损坏或格式不受支持。")

    height, width = image.shape[:2]
    if height == 0 or width == 0:
        raise ImageFileError("图片尺寸无效。")
    if height * width > max_pixels:
        raise ImageFileError(
            f"图片像素过多（{width}x{height}），上限为 {max_pixels} 像素。"
        )

    return image
