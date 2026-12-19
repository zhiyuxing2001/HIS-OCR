"""Image operations needed by the local OCR pipeline.

The crop helper is derived from RapidOCR 3.10.1 (Apache-2.0) and adapted for
this runtime. See licenses/rapidocr/LICENSE.
"""

from __future__ import annotations

import numpy as np
from PIL import Image

from ...imaging import perspective_coefficients


def get_rotate_crop_image(image: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Crop a detected quadrilateral and rotate tall crops by 90 degrees."""
    crop_width = max(
        1,
        int(
            max(
                np.linalg.norm(points[0] - points[1]),
                np.linalg.norm(points[2] - points[3]),
            )
        ),
    )
    crop_height = max(
        1,
        int(
            max(
                np.linalg.norm(points[0] - points[3]),
                np.linalg.norm(points[1] - points[2]),
            )
        ),
    )
    destination = np.array(
        [
            [0, 0],
            [crop_width, 0],
            [crop_width, crop_height],
            [0, crop_height],
        ],
        dtype=np.float32,
    )
    padding = 4
    padded = np.pad(
        image, ((padding, padding), (padding, padding), (0, 0)), mode="edge"
    )
    coefficients = perspective_coefficients(
        destination,
        np.asarray(points, dtype=np.float64) + padding,
    )
    crop = np.asarray(
        Image.fromarray(padded).transform(
            (crop_width, crop_height),
            Image.Transform.PERSPECTIVE,
            coefficients,
            Image.Resampling.BICUBIC,
        )
    )
    if crop_height / crop_width >= 1.5:
        crop = np.rot90(crop)
    return crop
