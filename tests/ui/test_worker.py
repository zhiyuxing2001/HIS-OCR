from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from his_ocr.modes import InputSource
from his_ocr.paths import AppPaths
from his_ocr.ui.types import OcrJob, OcrSuccess
from his_ocr.ui.worker import OcrWorkerService
from tests.support.synthetic import lab_report_image
from tests.support.ui_fakes import FakeEngine, fake_engine_factory
from tests.support.ui_pages import sample_image, simple_page


class _SignalCollector:
    def __init__(self) -> None:
        self.ready = 0
        self.results: list[OcrSuccess] = []
        self.failures: list[str] = []
        self.request_failures: list[tuple[object, str]] = []

    def attach(self, service: OcrWorkerService) -> None:
        service.engine_ready.connect(self._on_ready)
        service.engine_failed.connect(self._on_failed)
        service.result_ready.connect(self._on_result)
        service.request_failed.connect(self._on_request_failed)

    def _on_ready(self) -> None:
        self.ready += 1

    def _on_failed(self, message: str) -> None:
        self.failures.append(message)

    def _on_result(self, result: OcrSuccess) -> None:
        self.results.append(result)

    def _on_request_failed(self, request_id: object, message: str) -> None:
        self.request_failures.append((request_id, message))


def test_worker_thread_initializes_and_recognizes_an_image(qtbot) -> None:
    engine = FakeEngine(simple_page("线程结果"))
    service = OcrWorkerService(
        AppPaths.current(),
        engine_factory=fake_engine_factory(engine),
    )
    collector = _SignalCollector()
    collector.attach(service)
    service.start()
    qtbot.waitUntil(lambda: collector.ready == 1, timeout=5000)

    image = sample_image()
    service.submit(
        OcrJob(
            request_id=7,
            source=InputSource.SCREENSHOT,
            image=image,
        )
    )
    qtbot.waitUntil(lambda: len(collector.results) == 1, timeout=5000)

    result = collector.results[0]
    assert result.request_id == 7
    assert result.page.lines[0].text == "线程结果"
    assert result.image.shape == image.shape
    assert engine.images[0].shape == image.shape
    assert collector.failures == []
    assert collector.request_failures == []
    service.shutdown()


def test_worker_thread_loads_a_file(qtbot, tmp_path: Path) -> None:
    image_path = tmp_path / "report.png"
    rgb = np.ascontiguousarray(lab_report_image()[:, :, ::-1])
    Image.fromarray(rgb).save(image_path, format="PNG")

    engine = FakeEngine(simple_page("文件线程结果"))
    service = OcrWorkerService(
        AppPaths.current(),
        engine_factory=fake_engine_factory(engine),
    )
    collector = _SignalCollector()
    collector.attach(service)
    service.start()
    qtbot.waitUntil(lambda: collector.ready == 1, timeout=5000)

    service.submit(
        OcrJob(
            request_id=8,
            source=InputSource.FILE_UPLOAD,
            path=image_path,
        )
    )
    qtbot.waitUntil(lambda: len(collector.results) == 1, timeout=5000)

    result = collector.results[0]
    assert result.request_id == 8
    assert result.path == image_path
    assert result.source is InputSource.FILE_UPLOAD
    assert engine.images[0].shape[:2] == (520, 1000)
    service.shutdown()


def test_worker_reports_initialization_failure(qtbot) -> None:
    def broken_factory(_paths: AppPaths):
        raise RuntimeError("broken model")

    service = OcrWorkerService(
        AppPaths.current(),
        engine_factory=broken_factory,
    )
    collector = _SignalCollector()
    collector.attach(service)
    service.start()
    qtbot.waitUntil(lambda: bool(collector.failures), timeout=5000)

    assert "broken model" in collector.failures[0]
    assert collector.ready == 0
    service.shutdown()


def test_real_engine_worker_integration(qtbot, tmp_path: Path) -> None:
    image_path = tmp_path / "report.png"
    rgb = np.ascontiguousarray(lab_report_image()[:, :, ::-1])
    Image.fromarray(rgb).save(image_path, format="PNG")

    service = OcrWorkerService(AppPaths.current())
    collector = _SignalCollector()
    collector.attach(service)
    service.start()
    qtbot.waitUntil(lambda: collector.ready == 1, timeout=10000)
    service.submit(
        OcrJob(
            request_id=9,
            source=InputSource.FILE_UPLOAD,
            path=image_path,
        )
    )
    qtbot.waitUntil(lambda: bool(collector.results), timeout=10000)

    texts = [line.text for line in collector.results[0].page.lines]
    assert "WBC" in texts
    assert "12" in texts
    service.shutdown()
