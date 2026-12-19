"""Line recognition for the local RapidOCR-derived CPU core.

The normalization and CTC decoding follow RapidOCR 3.10.1 / PaddleOCR
(Apache-2.0). Downloading, orientation classification, visualization and
word-level alignment were removed for this runtime.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from ...imaging import resize_bilinear
from .onnx_session import OnnxCpuSession


class RecognitionError(RuntimeError):
    """Raised when the recognition model or its metadata is invalid."""


@dataclass(frozen=True, slots=True)
class RecognitionConfig:
    image_height: int = 48
    image_width: int = 320
    batch_size: int = 6


class LineRecognizer:
    """Recognize cropped text-line images using a PP-OCR CTC ONNX model."""

    def __init__(
        self,
        session: OnnxCpuSession,
        config: RecognitionConfig | None = None,
    ) -> None:
        self.session = session
        self.config = config or RecognitionConfig()
        if self.config.image_height <= 0 or self.config.image_width <= 0:
            raise RecognitionError("recognition image shape must be positive")
        if self.config.batch_size <= 0:
            raise RecognitionError("recognition batch size must be positive")

        metadata = session.metadata_value("character")
        if not isinstance(metadata, str) or not metadata:
            raise RecognitionError(
                "recognition model has no embedded character metadata"
            )

        characters = metadata.splitlines()
        characters.append(" ")
        characters.insert(0, "blank")
        self.character_list = characters

    def recognize(self, crops: Sequence[np.ndarray]) -> list[tuple[str, float]]:
        """Return ``(text, confidence)`` for each crop, preserving input order."""
        if not crops:
            return []

        for index, crop in enumerate(crops):
            if crop.ndim != 3 or crop.shape[2] != 3 or crop.shape[0] == 0:
                raise RecognitionError(
                    f"invalid recognition crop at index {index}: shape={crop.shape}"
                )

        ratios = [crop.shape[1] / float(crop.shape[0]) for crop in crops]
        sorted_indices = list(np.argsort(np.asarray(ratios)).tolist())
        results: list[tuple[str, float] | None] = [None] * len(crops)

        for start in range(0, len(crops), self.config.batch_size):
            batch_indices = sorted_indices[start : start + self.config.batch_size]
            batch = self._prepare_batch(crops, batch_indices)
            predictions = self.session.run(batch)
            if predictions.ndim != 3:
                raise RecognitionError(
                    f"unexpected recognition output shape: {predictions.shape}"
                )
            if predictions.shape[-1] != len(self.character_list):
                raise RecognitionError(
                    "recognition output classes do not match character metadata"
                )

            for index, value in zip(
                batch_indices, _decode_ctc(predictions, self.character_list)
            ):
                results[index] = value

        if any(value is None for value in results):
            raise RecognitionError("recognition did not return a result for every crop")
        return [value for value in results if value is not None]

    def _prepare_batch(
        self,
        crops: Sequence[np.ndarray],
        batch_indices: Sequence[int],
    ) -> np.ndarray:
        height = self.config.image_height
        max_wh_ratio = self.config.image_width / float(height)

        for index in batch_indices:
            crop = crops[index]
            max_wh_ratio = max(max_wh_ratio, crop.shape[1] / float(crop.shape[0]))

        normalized = [
            self._resize_and_normalize(crops[index], max_wh_ratio)
            for index in batch_indices
        ]
        return np.concatenate([item[np.newaxis, ...] for item in normalized], axis=0)

    def _resize_and_normalize(
        self,
        crop: np.ndarray,
        max_wh_ratio: float,
    ) -> np.ndarray:
        target_height = self.config.image_height
        max_width = max(1, int(target_height * max_wh_ratio))

        height, width = crop.shape[:2]
        ratio = width / float(height)
        resized_width = min(max_width, max(1, math.ceil(target_height * ratio)))
        resized = resize_bilinear(crop, resized_width, target_height)
        resized = resized.astype(np.float32).transpose((2, 0, 1)) / 255.0
        resized -= 0.5
        resized /= 0.5

        padded = np.zeros((3, target_height, max_width), dtype=np.float32)
        padded[:, :, :resized_width] = resized
        return padded


def _decode_ctc(
    predictions: np.ndarray,
    character_list: Sequence[str],
) -> list[tuple[str, float]]:
    token_indices = np.argmax(predictions, axis=-1)
    token_probabilities = np.max(predictions, axis=-1)
    decoded: list[tuple[str, float]] = []

    for index in range(predictions.shape[0]):
        tokens = token_indices[index]
        probabilities = token_probabilities[index]

        selection = np.ones(len(tokens), dtype=bool)
        selection[1:] = tokens[1:] != tokens[:-1]
        selection &= tokens != 0  # CTC blank

        characters = [character_list[token] for token in tokens[selection]]
        text = "".join(characters)
        if characters:
            confidence = round(float(np.mean(probabilities[selection])), 5)
        else:
            confidence = 0.0
        decoded.append((text, confidence))

    return decoded
