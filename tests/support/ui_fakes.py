"""Small UI service fakes for controller, hotkey, worker, and capture tests."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PySide6.QtCore import QObject, QRect, Signal
from PySide6.QtGui import QImage

from his_ocr.input import MAX_IMAGE_PIXELS, SUPPORTED_IMAGE_SUFFIXES
from his_ocr.modes import InputSource
from his_ocr.ocr.types import OcrPage
from his_ocr.paths import AppPaths
from his_ocr.report.types import ReportWarning
from his_ocr.ui.hotkey import HotkeyStatus
from his_ocr.ui.hotkey_base import NativeHotkey
from his_ocr.ui.native.base import ScreenWindow
from his_ocr.ui.types import OcrJob, OcrSuccess
from his_ocr.ui.worker import OcrService


class FakeOcrService(OcrService):
    def __init__(self) -> None:
        super().__init__()
        self.started = False
        self.shutdown_called = False
        self.jobs: list[OcrJob] = []

    def start(self) -> None:
        self.started = True

    def submit(self, job: OcrJob) -> None:
        self.jobs.append(job)

    def shutdown(self) -> None:
        self.shutdown_called = True

    def emit_engine_ready(self) -> None:
        self.engine_ready.emit()

    def emit_engine_failed(self, message: str) -> None:
        self.engine_failed.emit(message)

    def emit_result(self, success: OcrSuccess) -> None:
        self.result_ready.emit(success)

    def emit_request_failed(self, request_id: int, message: str) -> None:
        self.request_failed.emit(request_id, message)


class FakeScreenshotService(QObject):
    succeeded = Signal(object)
    cancelled = Signal()
    failed = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.start_calls: list[bool] = []
        self.cancel_calls = 0
        self.start_returns = True

    def start(self, window: Any, *, cursor_target: bool) -> bool:
        self.start_calls.append(cursor_target)
        return self.start_returns

    def cancel(self) -> None:
        self.cancel_calls += 1


class FakeFilePickerService:
    def __init__(self) -> None:
        self.calls = 0
        self.path: Path | None = None

    def choose_image(self, parent: Any) -> Path | None:
        self.calls += 1
        return self.path


class FakePrompts:
    def __init__(self) -> None:
        self.messages: list[str] = []
        self.answers: list[bool] = []

    def confirm_replace(self, parent: Any, message: str) -> bool:
        self.messages.append(message)
        if not self.answers:
            return False
        return self.answers.pop(0)


class FakeClipboardService:
    def __init__(self) -> None:
        self.texts: list[str] = []

    def set_text(self, text: str) -> None:
        self.texts.append(text)


class FakeHotkeyService(QObject):
    triggered = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.status = HotkeyStatus(True, True)
        self.register_calls = 0
        self.unregister_calls = 0

    def register(self) -> HotkeyStatus:
        self.register_calls += 1
        return self.status

    def unregister(self) -> None:
        self.unregister_calls += 1

    def emit_triggered(self) -> None:
        self.triggered.emit()


class FakeNativeHotkey(NativeHotkey):
    def __init__(self, error: str | None = None) -> None:
        super().__init__()
        self.error = error
        self.register_calls = 0
        self.unregister_calls = 0

    def register(self) -> str | None:
        self.register_calls += 1
        return self.error

    def unregister(self) -> None:
        self.unregister_calls += 1

    def emit_triggered(self) -> None:
        self.triggered.emit()


class FakeScreen:
    def __init__(self, geometry: QRect | None = None, dpr: float = 2.0) -> None:
        self._geometry = geometry or QRect(0, 0, 100, 50)
        self._dpr = dpr

    def geometry(self) -> QRect:
        return self._geometry

    def devicePixelRatio(self) -> float:
        return self._dpr


class FakeScreenPermission:
    def __init__(self, granted: bool = True, request_result: bool = True) -> None:
        self.granted = granted
        self.request_result = request_result
        self.request_calls = 0

    def is_granted(self) -> bool:
        return self.granted

    def request_access(self) -> bool:
        self.request_calls += 1
        self.granted = self.request_result
        return self.request_result

    def denied_message(self) -> str:
        return "需要屏幕录制权限。"


class FakeScreenshotOverlay(QObject):
    selected = Signal(object)
    cancelled = Signal()

    def __init__(
        self,
        image: QImage,
        geometry: QRect,
        window_rects: tuple[QRect, ...] = (),
    ) -> None:
        super().__init__()
        self.image = image
        self.geometry = geometry
        self.window_rects = window_rects
        self.shown = 0
        self.closed = 0

    def show(self) -> None:
        self.shown += 1

    def raise_(self) -> None:
        return None

    def activateWindow(self) -> None:
        return None

    def close(self) -> None:
        self.closed += 1

    def emit_selected(self, rectangle: QRect) -> None:
        self.selected.emit(rectangle)

    def emit_cancelled(self) -> None:
        self.cancelled.emit()


class FakeScreenWindowProvider:
    def __init__(
        self,
        windows: tuple[ScreenWindow, ...] = (),
        *,
        error: Exception | None = None,
    ) -> None:
        self.windows = windows
        self.error = error
        self.calls: list[float] = []

    def screen_windows(self, device_pixel_ratio: float) -> tuple[ScreenWindow, ...]:
        self.calls.append(device_pixel_ratio)
        if self.error is not None:
            raise self.error
        return self.windows


class FakeEngine:
    def __init__(self, page: OcrPage, *, error: Exception | None = None) -> None:
        self.page = page
        self.error = error
        self.images: list[np.ndarray] = []

    def recognize(self, image: np.ndarray) -> OcrPage:
        self.images.append(image)
        if self.error is not None:
            raise self.error
        return self.page


class FakeFileSystemPolicy:
    def __init__(
        self,
        roots: list[Path],
        default: Path,
        *,
        local_roots: set[Path] | None = None,
        max_pixels: int = MAX_IMAGE_PIXELS,
        suffixes: tuple[str, ...] = tuple(SUPPORTED_IMAGE_SUFFIXES),
    ) -> None:
        self._roots = tuple(roots)
        self._default = default
        self._local_roots = local_roots
        self.max_pixels = max_pixels
        self.suffixes = suffixes

    def local_roots(self) -> tuple[Path, ...]:
        return self._roots

    def is_local(self, path: Path) -> bool:
        if self._local_roots is None:
            return True
        return any(path == root or root in path.parents for root in self._local_roots)

    def default_directory(self) -> Path:
        return self._default


def make_success(
    request_id: int,
    *,
    source: InputSource = InputSource.SCREENSHOT,
    path: Path | None = None,
    page: OcrPage,
    image: np.ndarray | None = None,
) -> OcrSuccess:
    if image is None:
        image = np.zeros((20, 30, 3), dtype=np.uint8)
    return OcrSuccess(
        request_id=request_id,
        page=page,
        image=image,
        source=source,
        path=path,
    )


def make_job(
    request_id: int,
    *,
    source: InputSource = InputSource.SCREENSHOT,
    image: np.ndarray | None = None,
    path: Path | None = None,
) -> OcrJob:
    if image is None and path is None:
        image = np.zeros((20, 30, 3), dtype=np.uint8)
    return OcrJob(request_id=request_id, source=source, image=image, path=path)


def sample_warning(message: str = "示例提示") -> ReportWarning:
    return ReportWarning("sample", message)


def fake_engine_factory(engine: FakeEngine):
    def factory(_paths: AppPaths) -> FakeEngine:
        return engine

    return factory
