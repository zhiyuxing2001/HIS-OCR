"""Full-screen frozen-image overlay used to select one OCR region."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPoint, QRect, Qt, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QCursor,
    QImage,
    QKeyEvent,
    QPainter,
    QPen,
)
from PySide6.QtWidgets import QWidget

MIN_SELECTION_SIZE = 8
CLICK_MOVE_TOLERANCE = 4


class ScreenshotOverlay(QWidget):
    selected = Signal(object)
    cancelled = Signal()

    def __init__(
        self,
        image: QImage,
        screen_geometry: QRect,
        window_rects: Sequence[QRect] = (),
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._image = image
        self._press_point: QPoint | None = None
        self._current_point: QPoint | None = None
        self._selection: QRect | None = None
        self._window_preview: QRect | None = None
        self._drag_started = False
        self._completed = False

        overlay_rect = QRect(0, 0, screen_geometry.width(), screen_geometry.height())
        self._window_rects = tuple(
            clipped
            for rect in window_rects
            if (clipped := rect.intersected(overlay_rect)).width() >= MIN_SELECTION_SIZE
            and clipped.height() >= MIN_SELECTION_SIZE
        )

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)
        self.setGeometry(screen_geometry)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

    @property
    def selection(self) -> QRect | None:
        return self._selection

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self.raise_()
        self.activateWindow()
        self.setFocus(Qt.FocusReason.ActiveWindowFocusReason)
        self._update_window_preview(self.mapFromGlobal(QCursor.pos()))

    def paintEvent(self, event) -> None:
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawImage(self.rect(), self._image)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 120))

        selection = self._visible_selection()
        if selection is not None:
            painter.save()
            painter.setClipRect(selection)
            painter.drawImage(self.rect(), self._image)
            painter.restore()
            painter.setPen(QPen(QColor(255, 255, 255), 2))
            painter.drawRect(selection)

        self._paint_instruction(painter)
        painter.end()

    def _visible_selection(self) -> QRect | None:
        if (
            self._drag_started
            and self._press_point is not None
            and self._current_point is not None
        ):
            rectangle = QRect(self._press_point, self._current_point).normalized()
            return rectangle.intersected(self.rect())
        if self._window_preview is not None:
            return self._window_preview
        return None

    def _paint_instruction(self, painter: QPainter) -> None:
        if self._window_rects:
            text = "悬停选中窗口，单击确认；拖动框选区域，按 Esc 或右键取消"
        else:
            text = "拖动选择识别区域，按 Esc 或右键取消"
        metrics = painter.fontMetrics()
        text_width = metrics.horizontalAdvance(text)
        box = QRect(16, 16, text_width + 24, metrics.height() + 14)
        painter.fillRect(box, QColor(0, 0, 0, 180))
        painter.setPen(QColor(255, 255, 255))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            self._finish(None)
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_point = event.position().toPoint()
            self._current_point = self._press_point
            self._drag_started = False
            self.update()

    def mouseMoveEvent(self, event) -> None:
        point = event.position().toPoint()
        if self._press_point is None:
            self._update_window_preview(point)
            return
        self._current_point = point
        if not self._drag_started and self._movement_exceeds_click_tolerance(point):
            self._drag_started = True
            self.setCursor(Qt.CursorShape.CrossCursor)
        if not self._drag_started:
            self._update_window_preview(point)
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() != Qt.MouseButton.LeftButton or self._press_point is None:
            return
        self._current_point = event.position().toPoint()
        if not self._drag_started:
            window = self._window_at(self._press_point)
            self._finish(window)
            return
        rectangle = QRect(self._press_point, self._current_point).normalized()
        rectangle = rectangle.intersected(self.rect())
        if (
            rectangle.width() < MIN_SELECTION_SIZE
            or rectangle.height() < MIN_SELECTION_SIZE
        ):
            self._finish(None)
            return
        self._finish(rectangle)

    def _movement_exceeds_click_tolerance(self, point: QPoint) -> bool:
        if self._press_point is None:
            return False
        return (
            abs(point.x() - self._press_point.x()) > CLICK_MOVE_TOLERANCE
            or abs(point.y() - self._press_point.y()) > CLICK_MOVE_TOLERANCE
        )

    def _update_window_preview(self, point: QPoint) -> None:
        window = self._window_at(point)
        if window == self._window_preview:
            return
        self._window_preview = window
        if not self._drag_started:
            self.setCursor(
                Qt.CursorShape.PointingHandCursor
                if window is not None
                else Qt.CursorShape.CrossCursor
            )
        self.update()

    def _window_at(self, point: QPoint) -> QRect | None:
        if not self.rect().contains(point):
            return None
        for rectangle in self._window_rects:
            if rectangle.contains(point):
                return rectangle
        return None

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self._finish(None)
            return
        super().keyPressEvent(event)

    def closeEvent(self, event: QCloseEvent) -> None:
        if not self._completed:
            self._completed = True
            self.cancelled.emit()
        super().closeEvent(event)

    def _finish(self, selection: QRect | None) -> None:
        if self._completed:
            return
        self._completed = True
        self._selection = selection
        self.close()
        if selection is None:
            self.cancelled.emit()
        else:
            self.selected.emit(selection)
