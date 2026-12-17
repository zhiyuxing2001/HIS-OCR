"""UI state orchestration for input, OCR, editing, warnings, and cache reuse."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from ..modes import (
    DEFAULT_INPUT_SOURCE,
    DEFAULT_MODE,
    InputSource,
    RecognitionMode,
)
from ..ocr.types import OcrPage
from ..report.builder import ReportTextBuilder
from ..report.types import ReportWarning
from .clipboard import ClipboardService
from .file_picker import FilePickerService
from .hotkey import HotkeyService, hotkey_label
from .main_window import MainWindow
from .prompts import Prompts
from .screenshot import ScreenshotService
from .types import OcrJob, OcrSuccess
from .worker import OcrService


def _beep() -> None:
    QApplication.beep()


@dataclass(frozen=True, slots=True)
class _CurrentResult:
    page: OcrPage
    image: np.ndarray
    source: InputSource
    path: Path | None
    mode: RecognitionMode
    text: str
    warnings: tuple[ReportWarning, ...]


class AppController(QObject):
    def __init__(
        self,
        window: MainWindow,
        builder: ReportTextBuilder,
        service: OcrService,
        prompts: Prompts,
        file_picker: FilePickerService,
        screenshot: ScreenshotService,
        hotkey: HotkeyService,
        clipboard: ClipboardService,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._window = window
        self._builder = builder
        self._service = service
        self._prompts = prompts
        self._file_picker = file_picker
        self._screenshot = screenshot
        self._hotkey = hotkey
        self._clipboard = clipboard

        self._source = DEFAULT_INPUT_SOURCE
        self._mode = DEFAULT_MODE
        self._engine_ready = False
        self._engine_failed = False
        self._screenshot_active = False
        self._current: _CurrentResult | None = None
        self._active_job: OcrJob | None = None
        self._pending_job: OcrJob | None = None
        self._latest_request_id = 0
        self._next_request_id = 1
        self._replacement_confirmed = False
        self._closed = False
        self._started = False

        self._configure_window()
        self._connect_signals()

    @property
    def source(self) -> InputSource:
        return self._source

    @property
    def mode(self) -> RecognitionMode:
        return self._mode

    @property
    def engine_ready(self) -> bool:
        return self._engine_ready

    @property
    def busy(self) -> bool:
        return self._active_job is not None or self._pending_job is not None

    def _configure_window(self) -> None:
        self._window.set_source(self._source)
        self._window.set_mode(self._mode)
        self._window.set_engine_ready(False)
        self._window.set_busy(False)
        self._window.set_result("", available=False)
        self._window.set_warnings(())
        self._window.set_current_source_label(None)
        self._window.clear_message()
        self._window.set_hotkey_hint(f"全局快捷键：{hotkey_label()}")
        self._window.set_close_handler(self.handle_close)
        self._window.set_status("正在加载识别引擎…")

    def _connect_signals(self) -> None:
        self._window.source_selected.connect(self._on_source_selected)
        self._window.mode_selected.connect(self._on_mode_selected)
        self._window.action_requested.connect(self._on_action_requested)
        self._window.copy_requested.connect(self._on_copy_requested)

        self._service.engine_ready.connect(self._on_engine_ready)
        self._service.engine_failed.connect(self._on_engine_failed)
        self._service.result_ready.connect(self._on_result_ready)
        self._service.request_failed.connect(self._on_request_failed)

        self._screenshot.succeeded.connect(self._on_screenshot_succeeded)
        self._screenshot.cancelled.connect(self._on_screenshot_cancelled)
        self._screenshot.failed.connect(self._on_screenshot_failed)
        self._hotkey.triggered.connect(self._on_hotkey)

    def start(self) -> None:
        if self._started or self._closed:
            return
        self._started = True
        self._service.start()

    def shutdown(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._active_job = None
        self._pending_job = None
        self._hotkey.unregister()
        self._screenshot.cancel()
        self._service.shutdown()

    def handle_close(self) -> bool:
        if self._closed:
            return True
        if (
            self._current is not None
            and self._is_current_text_modified()
            and not self._prompts.confirm_replace(
                self._window,
                "当前文本已修改，退出程序将丢失修改。是否继续？",
            )
        ):
            return False
        self.shutdown()
        return True

    def _update_status(self) -> None:
        if self._engine_failed:
            status = "引擎不可用"
        elif not self._engine_ready:
            status = "正在加载识别引擎…"
        elif self.busy:
            status = "正在识别…"
        elif self._screenshot_active:
            status = "正在截图…"
        else:
            status = "就绪"
        self._window.set_status(status)

    def _is_current_text_modified(self) -> bool:
        return (
            self._current is not None
            and self._window.result_text() != self._current.text
        )

    def _show_system_error(self, message: str) -> None:
        self._window.show_message(message, tone="error")

    def _on_engine_ready(self) -> None:
        if self._closed:
            return
        self._engine_ready = True
        self._engine_failed = False
        self._window.set_engine_ready(True)
        self._update_status()

        status = self._hotkey.register()
        label = hotkey_label()
        if status.global_scope:
            self._window.set_hotkey_hint(f"全局快捷键：{label}")
        elif status.available:
            self._window.set_hotkey_hint(
                f"应用内快捷键：{label}",
                warning=True,
                tooltip=status.message or "",
            )
            if status.message:
                self._window.show_message(status.message, tone="info")
        else:
            self._window.set_hotkey_hint(
                "全局快捷键不可用",
                warning=True,
                tooltip=status.message or "",
            )
            self._window.show_message(
                status.message or "全局快捷键不可用，请使用窗口内按钮。",
                tone="error",
            )

    def _on_engine_failed(self, message: str) -> None:
        if self._closed:
            return
        self._engine_ready = False
        self._engine_failed = True
        self._window.set_engine_ready(False)
        self._window.set_hotkey_hint(
            "全局快捷键不可用",
            warning=True,
            tooltip=message,
        )
        self._show_system_error(message)
        self._update_status()

    def _on_source_selected(self, source: InputSource) -> None:
        if self._closed:
            return
        self._source = source

    def _select_source(self, source: InputSource) -> None:
        self._source = source
        self._window.set_source(source)

    def _on_mode_selected(self, mode: RecognitionMode) -> None:
        if self._closed or self.busy or mode is self._mode:
            self._window.set_mode(self._mode)
            return

        current = self._current
        if current is None:
            self._mode = mode
            return

        if self._is_current_text_modified() and not self._prompts.confirm_replace(
            self._window,
            "当前文本已修改，切换模式将丢弃这些修改。是否继续？",
        ):
            self._window.set_mode(self._mode)
            return

        try:
            result = self._builder.build(current.page, mode, image=current.image)
        except Exception as exc:  # noqa: BLE001 - formatting must not crash the window
            self._window.set_mode(self._mode)
            self._show_system_error(f"切换识别模式失败：{exc}")
            return

        self._mode = mode
        self._current = replace(
            current,
            mode=mode,
            text=result.text,
            warnings=result.warnings,
        )
        self._window.set_result(result.text)
        self._window.set_warnings(result.warnings)
        self._window.clear_message()
        self._update_status()

    def _on_action_requested(self) -> None:
        if (
            self._closed
            or not self._engine_ready
            or self.busy
            or self._screenshot_active
        ):
            return
        if self._source is InputSource.SCREENSHOT:
            self._start_screenshot(cursor_target=False)
            return
        self._choose_file()

    def _choose_file(self) -> None:
        path = self._file_picker.choose_image(self._window)
        if path is None or self._closed:
            return
        if not self._engine_ready or self.busy:
            return
        self._accept_new_input(path=path, source=InputSource.FILE_UPLOAD)

    def _start_screenshot(self, *, cursor_target: bool) -> None:
        if self._closed or not self._engine_ready or self._screenshot_active:
            return
        self._screenshot_active = True
        self._window.clear_message()
        self._update_status()
        try:
            started = self._screenshot.start(
                self._window,
                cursor_target=cursor_target,
            )
        except Exception as exc:  # noqa: BLE001 - permission/capture APIs vary
            self._screenshot_active = False
            self._update_status()
            self._show_system_error(f"无法开始截图：{exc}")
            return
        if not started:
            self._screenshot_active = False
            self._update_status()

    def _on_hotkey(self) -> None:
        if self._closed or not self._engine_ready or self._screenshot_active:
            return
        if QApplication.activeModalWidget() is not None:
            return
        self._select_source(InputSource.SCREENSHOT)
        self._start_screenshot(cursor_target=True)

    def _on_screenshot_succeeded(self, image: np.ndarray) -> None:
        if self._closed:
            return
        self._screenshot_active = False
        self._update_status()
        self._accept_new_input(image=image, source=InputSource.SCREENSHOT)

    def _on_screenshot_cancelled(self) -> None:
        if self._closed:
            return
        self._screenshot_active = False
        self._update_status()

    def _on_screenshot_failed(self, message: str) -> None:
        if self._closed:
            return
        self._screenshot_active = False
        self._update_status()
        self._show_system_error(message)

    def _accept_new_input(
        self,
        *,
        image: np.ndarray | None = None,
        path: Path | None = None,
        source: InputSource,
    ) -> None:
        if self._closed or not self._engine_ready:
            return
        if (
            self._current is not None
            and self._is_current_text_modified()
            and not self._replacement_confirmed
            and not self._prompts.confirm_replace(
                self._window,
                "当前文本已修改，开始新的识别将替换这些修改。是否继续？",
            )
        ):
            return
        if self._current is not None and self._is_current_text_modified():
            self._replacement_confirmed = True

        job = OcrJob(
            request_id=self._next_request_id,
            source=source,
            path=path,
            image=image,
        )
        self._next_request_id += 1
        self._latest_request_id = job.request_id
        self._submit_job(job)

    def _submit_job(self, job: OcrJob) -> None:
        self._window.clear_message()
        if self._active_job is None:
            self._active_job = job
            self._window.set_busy(True)
            self._update_status()
            self._service.submit(job)
            return
        self._pending_job = job
        self._window.set_busy(True)
        self._update_status()

    def _start_pending_job(self, job: OcrJob) -> None:
        self._active_job = job
        self._window.set_busy(True)
        self._window.clear_message()
        self._update_status()
        self._service.submit(job)

    def _on_result_ready(self, success: OcrSuccess) -> None:
        if self._closed:
            return
        active = self._active_job
        if active is None or success.request_id != active.request_id:
            return
        self._active_job = None

        pending = self._pending_job
        if pending is not None:
            self._pending_job = None
            self._start_pending_job(pending)
            return

        applied = False
        if success.request_id == self._latest_request_id:
            applied = self._apply_success(success)
        self._finish_ocr_busy()
        if applied:
            self._deliver_result()

    def _on_request_failed(self, request_id: object, message: str) -> None:
        if self._closed:
            return
        active = self._active_job
        if active is None or request_id != active.request_id:
            return
        self._active_job = None

        pending = self._pending_job
        if pending is not None:
            self._pending_job = None
            self._start_pending_job(pending)
            return

        self._finish_ocr_busy()
        if request_id == self._latest_request_id:
            self._show_system_error(message)

    def _apply_success(self, success: OcrSuccess) -> bool:
        try:
            result = self._builder.build(
                success.page,
                self._mode,
                image=success.image,
            )
        except Exception as exc:  # noqa: BLE001 - formatting must not crash the window
            self._show_system_error(f"生成识别结果失败：{exc}")
            return False

        self._current = _CurrentResult(
            page=success.page,
            image=success.image,
            source=success.source,
            path=success.path,
            mode=self._mode,
            text=result.text,
            warnings=result.warnings,
        )
        self._window.set_result(result.text)
        self._window.set_warnings(result.warnings)
        self._window.set_current_source_label(
            self._source_label(success.source, success.path)
        )
        self._window.clear_message()
        self._replacement_confirmed = False
        self._update_status()
        return True

    def _deliver_result(self) -> None:
        if self._closed:
            return
        if self._window.completion_sound:
            _beep()
        if self._should_pause_auto_copy():
            self._window.show_message(
                "识别结果存在提示，已暂停自动复制，请核对。",
                tone="info",
                timeout_ms=4000,
            )
            self._window.present_result()
            return
        completed_without_error = True
        if self._window.auto_copy_after_recognition:
            completed_without_error = self._auto_copy_result()
        if self._window.show_window_after_recognition:
            self._window.present_result()
        elif completed_without_error:
            self._window.collapse()

    def _should_pause_auto_copy(self) -> bool:
        return bool(
            self._window.auto_copy_after_recognition
            and self._window.pause_auto_copy_on_warnings
            and self._current is not None
            and self._current.warnings
        )

    def _auto_copy_result(self) -> bool:
        text = self._window.result_text()
        if not text:
            return True
        try:
            self._clipboard.set_text(text)
        except Exception as exc:  # noqa: BLE001 - clipboard failures vary
            self._show_system_error(f"自动复制失败：{exc}")
            self._window.present_result()
            return False
        self._window.show_message(
            "已自动复制文本。",
            tone="info",
            timeout_ms=2000,
        )
        return True

    @staticmethod
    def _source_label(source: InputSource, path: Path | None) -> str:
        if source is InputSource.SCREENSHOT:
            return "当前结果：截图"
        if path is not None:
            return f"当前结果：{path.name}"
        return "当前结果：文件"

    def _finish_ocr_busy(self) -> None:
        self._window.set_busy(False)
        self._replacement_confirmed = False
        self._update_status()

    def _on_copy_requested(self) -> None:
        if self._closed:
            return
        text = self._window.result_text()
        if not text:
            return
        try:
            self._clipboard.set_text(text)
        except Exception as exc:  # noqa: BLE001 - clipboard failures vary
            self._show_system_error(f"复制失败：{exc}")
            return
        self._window.show_message("已复制文本。", tone="info", timeout_ms=2000)
