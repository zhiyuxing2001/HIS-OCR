"""Background OCR worker and its Qt-facing service."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot

from ..input import ImageFileError, load_image_file
from ..ocr import OcrEngine
from ..paths import AppPaths
from .types import OcrJob, OcrSuccess

EngineFactory = Callable[[AppPaths], OcrEngine]
_INIT_ERROR_PREFIX = "识别引擎初始化失败："
_REQUEST_ERROR_PREFIX = "识别失败："


class OcrWorker(QObject):
    """Lives in the worker thread and owns the ONNX Runtime sessions."""

    engine_ready = Signal()
    engine_failed = Signal(str)
    result_ready = Signal(object)
    request_failed = Signal(object, str)

    def __init__(
        self,
        paths: AppPaths,
        engine_factory: EngineFactory,
    ) -> None:
        super().__init__()
        self._paths = paths
        self._engine_factory = engine_factory
        self._engine: OcrEngine | None = None

    @Slot()
    def initialize(self) -> None:
        try:
            self._engine = self._engine_factory(self._paths)
        except Exception as exc:  # noqa: BLE001 - report all initialization failures
            self.engine_failed.emit(f"{_INIT_ERROR_PREFIX}{exc}")
            return
        self.engine_ready.emit()

    @Slot(object)
    def process(self, job: OcrJob) -> None:
        if self._engine is None:
            self.request_failed.emit(job.request_id, "识别引擎尚未就绪，请稍后重试。")
            return

        try:
            image = job.image
            if image is None:
                if job.path is None:
                    raise ImageFileError("识别任务缺少图片。")
                image = load_image_file(job.path)
            page = self._engine.recognize(image)
        except ImageFileError as exc:
            self.request_failed.emit(job.request_id, str(exc))
        except Exception as exc:  # noqa: BLE001 - worker must always report completion
            self.request_failed.emit(job.request_id, f"{_REQUEST_ERROR_PREFIX}{exc}")
        else:
            self.result_ready.emit(
                OcrSuccess(
                    request_id=job.request_id,
                    page=page,
                    image=image,
                    source=job.source,
                    path=job.path,
                )
            )


class OcrService(QObject):
    """Interface consumed by the UI controller; fakes can implement it in tests."""

    engine_ready = Signal()
    engine_failed = Signal(str)
    result_ready = Signal(object)
    request_failed = Signal(object, str)

    def start(self) -> None:
        raise NotImplementedError

    def submit(self, job: OcrJob) -> None:
        raise NotImplementedError

    def shutdown(self) -> None:
        raise NotImplementedError


class OcrWorkerService(OcrService):
    """Runs one dedicated worker thread and loads the local models once."""

    _submit_to_worker = Signal(object)

    def __init__(
        self,
        paths: AppPaths,
        *,
        engine_factory: EngineFactory = OcrEngine.from_assets,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._paths = paths
        self._engine_factory = engine_factory
        self._thread: QThread | None = None
        self._worker: OcrWorker | None = None
        self._closing = False

    def start(self) -> None:
        if self._thread is not None:
            return

        thread = QThread()
        worker = OcrWorker(self._paths, self._engine_factory)
        worker.moveToThread(thread)
        thread.started.connect(worker.initialize)
        self._submit_to_worker.connect(worker.process)
        worker.engine_ready.connect(self.engine_ready)
        worker.engine_failed.connect(self.engine_failed)
        worker.result_ready.connect(self.result_ready)
        worker.request_failed.connect(self.request_failed)
        thread.finished.connect(worker.deleteLater)
        self._thread = thread
        self._worker = worker
        thread.start()

    def submit(self, job: OcrJob) -> None:
        if self._closing:
            return
        if self._worker is None:
            raise RuntimeError("OCR service has not been started")
        self._submit_to_worker.emit(job)

    def shutdown(self) -> None:
        if self._closing:
            if self._thread is not None:
                self._thread.wait()
            return
        self._closing = True
        thread = self._thread
        if thread is None:
            return
        thread.quit()
        thread.wait()
        self._thread = None
        self._worker = None
