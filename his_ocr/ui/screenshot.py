"""Screen capture orchestration and frozen-region selection."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QObject, QRect, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication, QImage, QScreen
from PySide6.QtWidgets import QWidget

from ..input import MAX_IMAGE_PIXELS
from .native.base import ScreenPermissionProvider, ScreenWindowProvider
from .overlay import ScreenshotOverlay
from .qimage import crop_screen_selection, qimage_to_bgr

ScreenGrabber = Callable[[object], QImage | None]
ScreenResolver = Callable[[QWidget, bool], object | None]
OverlayFactory = Callable[[QImage, QRect, tuple[QRect, ...]], QObject]


def _default_grab_screen(screen: object) -> QImage | None:
    pixmap = screen.grabWindow(0)
    if pixmap is None or pixmap.isNull():
        return None
    return pixmap.toImage()


def _default_resolve_screen(window: QWidget, cursor_target: bool) -> object | None:
    if cursor_target:
        screen = QGuiApplication.screenAt(QCursor.pos())
        if screen is not None:
            return screen
    screen = window.screen()
    if screen is not None:
        return screen
    return QGuiApplication.primaryScreen()


class ScreenshotService(QObject):
    succeeded = Signal(object)
    cancelled = Signal()
    failed = Signal(str)

    def __init__(
        self,
        permission: ScreenPermissionProvider,
        *,
        overlay_factory: OverlayFactory = ScreenshotOverlay,
        screen_grabber: ScreenGrabber | None = None,
        screen_resolver: ScreenResolver | None = None,
        window_provider: ScreenWindowProvider | None = None,
        hide_delay_ms: int = 120,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._permission = permission
        self._overlay_factory = overlay_factory
        self._screen_grabber = screen_grabber or _default_grab_screen
        self._screen_resolver = screen_resolver or _default_resolve_screen
        self._window_provider = window_provider
        self._hide_delay_ms = max(0, hide_delay_ms)

        self._active = False
        self._window: QWidget | None = None
        self._screen: object | None = None
        self._image: QImage | None = None
        self._logical_size = None
        self._device_pixel_ratio = 1.0
        self._overlay: QObject | None = None
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._grab_and_show_overlay)

    @property
    def is_active(self) -> bool:
        return self._active

    def start(self, window: QWidget, *, cursor_target: bool) -> bool:
        if self._active:
            return False

        screen = self._screen_resolver(window, cursor_target)
        if screen is None:
            self.failed.emit("无法确定要截取的显示器。")
            return False

        if not self._permission.is_granted() and not self._permission.request_access():
            self.failed.emit(self._permission.denied_message())
            return False

        self._active = True
        self._window = window
        self._screen = screen
        window.hide()
        self._timer.start(self._hide_delay_ms)
        return True

    def cancel(self) -> None:
        if not self._active:
            return
        self._active = False
        self._timer.stop()
        overlay = self._overlay
        self._overlay = None
        if overlay is not None:
            overlay.close()
        self._restore_window()
        self._clear_state()
        self.cancelled.emit()

    def _grab_and_show_overlay(self) -> None:
        if not self._active:
            return
        screen = self._screen
        if screen is None:
            self._finish(error="无法确定要截取的显示器。")
            return

        try:
            image = self._screen_grabber(screen)
        except Exception as exc:  # noqa: BLE001 - native capture failures vary
            self._finish(error=f"读取屏幕失败：{exc}")
            return
        if image is None or image.isNull() or image.width() == 0 or image.height() == 0:
            self._finish(error="无法读取屏幕内容，请检查系统权限后重试。")
            return

        geometry = screen.geometry()
        try:
            device_pixel_ratio = float(screen.devicePixelRatio())
        except (AttributeError, TypeError, ValueError):
            device_pixel_ratio = 1.0
        if device_pixel_ratio <= 0:
            device_pixel_ratio = 1.0

        self._image = image
        self._logical_size = geometry.size()
        self._device_pixel_ratio = device_pixel_ratio
        window_rects = self._screen_window_rects(device_pixel_ratio, geometry)

        try:
            overlay = self._overlay_factory(image, geometry, window_rects)
        except Exception as exc:  # noqa: BLE001 - overlay construction is user-facing
            self._finish(error=f"无法打开截图选择区域：{exc}")
            return

        self._overlay = overlay
        overlay.selected.connect(self._on_overlay_selected)
        overlay.cancelled.connect(self._on_overlay_cancelled)
        if isinstance(overlay, QWidget) and isinstance(screen, QScreen):
            overlay.setScreen(screen)
        overlay.show()
        overlay.raise_()
        overlay.activateWindow()

    def _screen_window_rects(
        self,
        device_pixel_ratio: float,
        geometry: QRect,
    ) -> tuple[QRect, ...]:
        provider = self._window_provider
        if provider is None:
            return ()
        # Native window enumeration targets the monitor containing the pointer.
        # Skip it if keyboard input started this capture while the pointer was
        # on another display; free-form selection still works.
        if not geometry.contains(QCursor.pos()):
            return ()
        try:
            windows = provider.screen_windows(device_pixel_ratio)
        except Exception:  # noqa: BLE001 - window detection is optional
            return ()
        screen_rect = QRect(0, 0, geometry.width(), geometry.height())
        result: list[QRect] = []
        for window in windows:
            if window.width <= 0 or window.height <= 0:
                continue
            rectangle = QRect(
                window.left,
                window.top,
                window.width,
                window.height,
            ).intersected(screen_rect)
            if rectangle.width() * rectangle.height() > MAX_IMAGE_PIXELS:
                continue
            if rectangle.width() > 0 and rectangle.height() > 0:
                result.append(rectangle)
        return tuple(result)

    def _on_overlay_selected(self, selection: QRect) -> None:
        if not self._active:
            return
        image = self._image
        logical_size = self._logical_size
        if image is None or logical_size is None:
            self._finish(error="截图数据已失效，请重试。")
            return
        try:
            crop = crop_screen_selection(
                image,
                selection,
                logical_size,
                self._device_pixel_ratio,
            )
            if crop.width() * crop.height() > MAX_IMAGE_PIXELS:
                raise ValueError("所选区域像素过多，请缩小截图范围。")
            bgr = qimage_to_bgr(crop)
        except Exception as exc:  # noqa: BLE001 - conversion failures are user-facing
            self._finish(error=f"无法处理截图：{exc}")
            return
        self._finish(result=bgr)

    def _on_overlay_cancelled(self) -> None:
        self._finish(cancelled=True)

    def _finish(
        self,
        *,
        result: object | None = None,
        error: str | None = None,
        cancelled: bool = False,
    ) -> None:
        if not self._active:
            if error is not None:
                self.failed.emit(error)
            return

        self._active = False
        self._timer.stop()
        overlay = self._overlay
        self._overlay = None
        if overlay is not None:
            overlay.close()
        self._restore_window()
        self._clear_state()

        if error is not None:
            self.failed.emit(error)
        elif cancelled:
            self.cancelled.emit()
        else:
            self.succeeded.emit(result)

    def _restore_window(self) -> None:
        window = self._window
        if window is None:
            return
        window.show()
        window.raise_()
        window.activateWindow()

    def _clear_state(self) -> None:
        self._window = None
        self._screen = None
        self._image = None
        self._logical_size = None
        self._device_pixel_ratio = 1.0
