"""Local RapidOCR-derived OCR engine for in-memory BGR images."""

from __future__ import annotations

import time
from pathlib import Path

import cv2
import numpy as np

from ..assets import AssetManifestError, AssetRepository, AssetSpec
from ..paths import AppPaths
from .rapidocr_core.detection import DetectionConfig, TextDetector
from .rapidocr_core.image_ops import get_rotate_crop_image
from .rapidocr_core.onnx_session import OnnxCpuSession
from .rapidocr_core.recognition import LineRecognizer, RecognitionConfig
from .types import OcrLine, OcrPage


class OcrEngineError(RuntimeError):
    """Raised when the engine cannot be constructed or run."""


class OcrEngine:
    """Load local PP-OCRv6 models once and recognize images in memory."""

    def __init__(
        self,
        detection_model: Path,
        recognition_model: Path,
        *,
        intra_op_threads: int = 2,
        detection_config: DetectionConfig | None = None,
        recognition_config: RecognitionConfig | None = None,
    ) -> None:
        self.detection_model = Path(detection_model)
        self.recognition_model = Path(recognition_model)

        detector_session = OnnxCpuSession(
            self.detection_model, intra_op_threads=intra_op_threads
        )
        recognizer_session = OnnxCpuSession(
            self.recognition_model, intra_op_threads=intra_op_threads
        )
        self._detector = TextDetector(detector_session, detection_config)
        self._recognizer = LineRecognizer(recognizer_session, recognition_config)

    @classmethod
    def from_assets(
        cls,
        paths: AppPaths | None = None,
        *,
        intra_op_threads: int = 2,
    ) -> OcrEngine:
        paths = paths or AppPaths.current()
        try:
            repository = AssetRepository.load(paths)
        except AssetManifestError as exc:
            raise OcrEngineError(f"offline asset manifest failed: {exc}") from exc
        issues = repository.verify()
        if issues:
            messages = "; ".join(
                f"{issue.section}: {issue.message}" for issue in issues
            )
            raise OcrEngineError(f"offline asset verification failed: {messages}")

        detection = _required_model(repository, "det_model")
        recognition = _required_model(repository, "rec_model")
        try:
            return cls(
                detection.path,
                recognition.path,
                intra_op_threads=intra_op_threads,
            )
        except Exception as exc:
            raise OcrEngineError(str(exc)) from exc

    def recognize(self, image_bgr: np.ndarray) -> OcrPage:
        """Recognize a BGR uint8 image and return lines in original coordinates."""
        image = _validate_image(image_bgr)
        height, width = image.shape[:2]
        started = time.perf_counter()

        try:
            detection = self._detector.detect(image)
            if len(detection.boxes) == 0:
                return OcrPage(
                    width=width,
                    height=height,
                    lines=(),
                    elapsed_seconds=time.perf_counter() - started,
                )

            boxes: list[np.ndarray] = []
            crops: list[np.ndarray] = []
            for box in detection.boxes:
                crop = get_rotate_crop_image(image, box)
                if crop.size == 0:
                    continue
                boxes.append(box)
                crops.append(crop)

            if not crops:
                return OcrPage(
                    width=width,
                    height=height,
                    lines=(),
                    elapsed_seconds=time.perf_counter() - started,
                )

            recognized = self._recognizer.recognize(crops)
        except Exception as exc:
            raise OcrEngineError(f"OCR failed: {exc}") from exc

        lines: list[OcrLine] = []
        for box, (text, confidence) in zip(boxes, recognized):
            if not text.strip():
                continue
            points = tuple((float(x), float(y)) for x, y in box)
            lines.append(
                OcrLine(
                    text=text,
                    confidence=float(confidence),
                    points=points,
                )
            )

        return OcrPage(
            width=width,
            height=height,
            lines=tuple(lines),
            elapsed_seconds=time.perf_counter() - started,
        )


def _required_model(repository: AssetRepository, kind: str) -> AssetSpec:
    asset = repository.get(kind)
    if asset is None:
        raise OcrEngineError(f"required offline asset is missing: {kind}")
    return asset


def _validate_image(image_bgr: np.ndarray) -> np.ndarray:
    if not isinstance(image_bgr, np.ndarray):
        raise OcrEngineError("OCR input must be a NumPy BGR image")
    if image_bgr.dtype != np.uint8:
        raise OcrEngineError("OCR input must have dtype uint8")
    if image_bgr.ndim == 2:
        image = cv2.cvtColor(image_bgr, cv2.COLOR_GRAY2BGR)
    elif image_bgr.ndim == 3 and image_bgr.shape[2] == 3:
        image = image_bgr
    elif image_bgr.ndim == 3 and image_bgr.shape[2] == 4:
        image = cv2.cvtColor(image_bgr, cv2.COLOR_BGRA2BGR)
    else:
        raise OcrEngineError("OCR input must be an 8-bit grayscale, BGR, or BGRA image")
    if image.shape[0] == 0 or image.shape[1] == 0:
        raise OcrEngineError("OCR input image is empty")
    return np.ascontiguousarray(image)
