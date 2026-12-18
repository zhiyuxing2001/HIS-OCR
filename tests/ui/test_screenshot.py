from __future__ import annotations

import numpy as np
import pytest
from PySide6.QtCore import QEvent, QPoint, QRect, QSize, Qt
from PySide6.QtGui import QColor, QImage, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from his_ocr.ui.native.base import ScreenWindow
from his_ocr.ui.overlay import ScreenshotOverlay
from his_ocr.ui.qimage import crop_screen_selection, qimage_to_bgr
from his_ocr.ui.screenshot import ScreenshotService
from tests.support.ui_fakes import (
    FakeScreen,
    FakeScreenPermission,
    FakeScreenshotOverlay,
    FakeScreenWindowProvider,
)


def _image(width: int = 4, height: int = 2) -> QImage:
    result = QImage(width, height, QImage.Format.Format_RGB32)
    for y in range(height):
        for x in range(width):
            result.setPixelColor(x, y, QColor(10 * x, 20 * y, 30))
    return result


def test_qimage_to_bgr_returns_contiguous_bgr() -> None:
    result = qimage_to_bgr(_image())

    assert result.shape == (2, 4, 3)
    assert result.dtype == np.uint8
    assert result.flags["C_CONTIGUOUS"]
    assert result[0, 1].tolist() == [30, 0, 10]


def test_crop_maps_logical_selection_to_physical_pixels() -> None:
    source = QImage(200, 100, QImage.Format.Format_RGB32)
    source.fill(QColor(255, 255, 255))

    result = crop_screen_selection(
        source,
        QRect(10, 10, 40, 20),
        QSize(100, 50),
        2.0,
    )

    assert result.width() == 80
    assert result.height() == 40


def test_crop_rejects_empty_selection() -> None:
    with pytest.raises(ValueError):
        crop_screen_selection(
            _image(),
            QRect(0, 0, 0, 0),
            QSize(4, 2),
            1.0,
        )


def test_overlay_is_a_tool_window() -> None:
    overlay = ScreenshotOverlay(_image(), QRect(0, 0, 100, 50))

    assert overlay.windowFlags() & Qt.WindowType.Tool
    assert overlay.testAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)


def test_overlay_drag_emits_logical_selection(qtbot) -> None:
    overlay = ScreenshotOverlay(_image(), QRect(0, 0, 100, 50))
    qtbot.addWidget(overlay)
    selected: list[QRect] = []
    overlay.selected.connect(selected.append)
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    QTest.mousePress(overlay, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    QTest.mouseMove(overlay, QPoint(40, 30))
    QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=QPoint(40, 30))

    assert selected == [QRect(10, 10, 31, 21)]


def test_overlay_right_click_cancels(qtbot) -> None:
    overlay = ScreenshotOverlay(_image(), QRect(0, 0, 100, 50))
    qtbot.addWidget(overlay)
    cancelled: list[bool] = []
    overlay.cancelled.connect(lambda: cancelled.append(True))
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    QTest.mouseClick(
        overlay,
        Qt.MouseButton.RightButton,
        pos=QPoint(20, 20),
    )

    assert cancelled == [True]
    assert overlay.selection is None


def test_overlay_escape_cancels(qtbot) -> None:
    overlay = ScreenshotOverlay(_image(), QRect(0, 0, 100, 50))
    qtbot.addWidget(overlay)
    cancelled: list[bool] = []
    overlay.cancelled.connect(lambda: cancelled.append(True))
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    event = QKeyEvent(
        QEvent.Type.KeyPress,
        Qt.Key.Key_Escape,
        Qt.KeyboardModifier.NoModifier,
    )
    overlay.keyPressEvent(event)

    assert cancelled == [True]


def test_overlay_tiny_drag_cancels(qtbot) -> None:
    overlay = ScreenshotOverlay(_image(), QRect(0, 0, 100, 50))
    qtbot.addWidget(overlay)
    cancelled: list[bool] = []
    overlay.cancelled.connect(lambda: cancelled.append(True))
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    QTest.mousePress(overlay, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))
    QTest.mouseMove(overlay, QPoint(13, 13))
    QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=QPoint(13, 13))

    assert cancelled == [True]


def test_overlay_hover_previews_window_and_click_selects_it(qtbot) -> None:
    window_rect = QRect(10, 10, 30, 20)
    overlay = ScreenshotOverlay(_image(100, 50), QRect(0, 0, 100, 50), (window_rect,))
    qtbot.addWidget(overlay)
    selected: list[QRect] = []
    overlay.selected.connect(selected.append)
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    QTest.mouseMove(overlay, QPoint(20, 20))

    assert overlay._visible_selection() == window_rect
    assert selected == []

    QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))

    assert selected == [window_rect]


def test_overlay_show_previews_window_under_cursor(qtbot, monkeypatch) -> None:
    window_rect = QRect(10, 10, 30, 20)

    class _FakeCursor:
        @staticmethod
        def pos() -> QPoint:
            return QPoint(20, 20)

    monkeypatch.setattr("his_ocr.ui.overlay.QCursor", _FakeCursor)
    overlay = ScreenshotOverlay(_image(100, 50), QRect(0, 0, 100, 50), (window_rect,))
    qtbot.addWidget(overlay)
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    assert overlay._visible_selection() == window_rect


def test_overlay_window_preview_uses_frontmost_rectangle(qtbot) -> None:
    front = QRect(10, 10, 30, 20)
    behind = QRect(5, 5, 60, 40)
    overlay = ScreenshotOverlay(_image(100, 50), QRect(0, 0, 100, 50), (front, behind))
    qtbot.addWidget(overlay)
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    QTest.mouseMove(overlay, QPoint(20, 20))

    assert overlay._visible_selection() == front


def test_overlay_drag_still_selects_custom_region_inside_window(qtbot) -> None:
    overlay = ScreenshotOverlay(
        _image(100, 50),
        QRect(0, 0, 100, 50),
        (QRect(10, 10, 50, 30),),
    )
    qtbot.addWidget(overlay)
    selected: list[QRect] = []
    overlay.selected.connect(selected.append)
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    QTest.mousePress(overlay, Qt.MouseButton.LeftButton, pos=QPoint(20, 20))
    QTest.mouseMove(overlay, QPoint(40, 30))
    QTest.mouseRelease(overlay, Qt.MouseButton.LeftButton, pos=QPoint(40, 30))

    assert selected == [QRect(20, 20, 21, 11)]


def test_overlay_click_outside_a_window_cancels(qtbot) -> None:
    overlay = ScreenshotOverlay(
        _image(100, 50),
        QRect(0, 0, 100, 50),
        (QRect(50, 20, 40, 20),),
    )
    qtbot.addWidget(overlay)
    cancelled: list[bool] = []
    overlay.cancelled.connect(lambda: cancelled.append(True))
    overlay.show()
    qtbot.waitUntil(overlay.isVisible)

    QTest.mouseClick(overlay, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))

    assert cancelled == [True]
    assert overlay.selection is None


class _CaptureHarness:
    def __init__(self) -> None:
        self.permission = FakeScreenPermission()
        self.screen = FakeScreen(QRect(0, 0, 100, 50), dpr=2.0)
        self.image = QImage(200, 100, QImage.Format.Format_RGB32)
        self.image.fill(QColor(255, 255, 255))
        self.window_provider = FakeScreenWindowProvider()
        self.overlays: list[FakeScreenshotOverlay] = []
        self.service = ScreenshotService(
            self.permission,
            overlay_factory=self._make_overlay,
            screen_grabber=lambda _screen: self.image,
            screen_resolver=lambda _window, _cursor: self.screen,
            window_provider=self.window_provider,
            hide_delay_ms=0,
        )
        self.window = QWidget()
        self.window.resize(120, 80)
        self.window.show()
        self.succeeded: list[np.ndarray] = []
        self.cancelled: list[bool] = []
        self.failed: list[str] = []
        self.service.succeeded.connect(self.succeeded.append)
        self.service.cancelled.connect(lambda: self.cancelled.append(True))
        self.service.failed.connect(self.failed.append)

    def _make_overlay(
        self,
        image: QImage,
        geometry: QRect,
        window_rects: tuple[QRect, ...],
    ) -> FakeScreenshotOverlay:
        overlay = FakeScreenshotOverlay(image, geometry, window_rects)
        self.overlays.append(overlay)
        return overlay


def _start(harness: _CaptureHarness) -> bool:
    return harness.service.start(harness.window, cursor_target=True)


def test_screenshot_service_hides_and_restores_window(qtbot) -> None:
    harness = _CaptureHarness()
    qtbot.addWidget(harness.window)
    window: QWidget = harness.window
    assert window.isVisible()

    assert _start(harness)
    assert window.isHidden()
    qtbot.waitUntil(lambda: bool(harness.overlays))

    overlay = harness.overlays[0]
    assert overlay.shown == 1
    overlay.emit_selected(QRect(10, 10, 40, 20))

    assert not harness.service.is_active
    assert harness.window.isVisible()
    assert harness.overlays[0].closed >= 1
    assert [item.shape for item in harness.succeeded] == [(40, 80, 3)]


def test_screenshot_service_cancel_restores_window(qtbot) -> None:
    harness = _CaptureHarness()
    qtbot.addWidget(harness.window)

    assert _start(harness)
    qtbot.waitUntil(lambda: bool(harness.overlays))
    harness.overlays[0].emit_cancelled()

    assert not harness.service.is_active
    assert harness.window.isVisible()
    assert harness.cancelled == [True]
    assert harness.succeeded == []
    assert harness.failed == []


def test_screenshot_service_denied_permission_does_not_hide_window(qtbot) -> None:
    harness = _CaptureHarness()
    qtbot.addWidget(harness.window)
    harness.permission.granted = False
    harness.permission.request_result = False

    assert not _start(harness)

    assert harness.permission.request_calls == 1
    assert harness.window.isVisible()
    assert harness.failed == ["需要屏幕录制权限。"]
    assert harness.succeeded == []
    assert harness.overlays == []


def test_screenshot_service_passes_detected_windows_to_overlay(qtbot) -> None:
    harness = _CaptureHarness()
    harness.window_provider.windows = (ScreenWindow(10, 5, 50, 20),)
    qtbot.addWidget(harness.window)

    assert _start(harness)
    qtbot.waitUntil(lambda: bool(harness.overlays))

    assert harness.overlays[0].window_rects == (QRect(10, 5, 50, 20),)
    assert harness.window_provider.calls == [2.0]


def test_screenshot_service_ignores_window_detection_failure(qtbot) -> None:
    harness = _CaptureHarness()
    harness.window_provider.error = RuntimeError("window enumeration failed")
    qtbot.addWidget(harness.window)

    assert _start(harness)
    qtbot.waitUntil(lambda: bool(harness.overlays))

    assert harness.overlays[0].window_rects == ()
    assert harness.failed == []


def test_screenshot_service_skips_windows_when_pointer_is_elsewhere(
    qtbot,
    monkeypatch,
) -> None:
    harness = _CaptureHarness()
    harness.window_provider.windows = (ScreenWindow(10, 5, 50, 20),)
    qtbot.addWidget(harness.window)

    class _FakeCursor:
        @staticmethod
        def pos() -> QPoint:
            return QPoint(200, 200)

    monkeypatch.setattr("his_ocr.ui.screenshot.QCursor", _FakeCursor)

    assert _start(harness)
    qtbot.waitUntil(lambda: bool(harness.overlays))

    assert harness.overlays[0].window_rects == ()
    assert harness.window_provider.calls == []
