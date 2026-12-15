from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from his_ocr.input.image_file import ImageFileError, load_image_file
from tests.support.synthetic import simple_text_image


def _save_image(path: Path, *, format_name: str) -> None:
    bgr = simple_text_image()
    rgb = np.ascontiguousarray(bgr[:, :, ::-1])
    Image.fromarray(rgb).save(path, format=format_name)


@pytest.mark.parametrize(
    ("suffix", "format_name"),
    [
        (".png", "PNG"),
        (".jpg", "JPEG"),
        (".bmp", "BMP"),
        (".tif", "TIFF"),
        (".webp", "WEBP"),
    ],
)
def test_load_supported_local_image_formats(
    tmp_path: Path,
    suffix: str,
    format_name: str,
) -> None:
    path = tmp_path / f"报告{suffix}"
    _save_image(path, format_name=format_name)

    image = load_image_file(path)

    assert image.dtype == np.uint8
    assert image.ndim == 3
    assert image.shape[2] == 3
    assert image.shape[:2] == simple_text_image().shape[:2]


def test_uppercase_suffix_is_accepted(tmp_path: Path) -> None:
    path = tmp_path / "REPORT.PNG"
    _save_image(path, format_name="PNG")

    assert load_image_file(path).shape[2] == 3


def test_unsupported_suffix_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "report.pdf"
    path.write_bytes(b"not an image")

    with pytest.raises(ImageFileError, match="不支持"):
        load_image_file(path)


def test_empty_and_corrupt_files_are_rejected(tmp_path: Path) -> None:
    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not an image")

    with pytest.raises(ImageFileError):
        load_image_file(empty)
    with pytest.raises(ImageFileError):
        load_image_file(corrupt)


def test_file_size_and_pixel_limits_are_enforced(tmp_path: Path) -> None:
    path = tmp_path / "report.png"
    _save_image(path, format_name="PNG")

    with pytest.raises(ImageFileError, match="过大"):
        load_image_file(path, max_bytes=10)
    with pytest.raises(ImageFileError, match="像素"):
        load_image_file(path, max_pixels=100)
