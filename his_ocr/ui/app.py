"""Application bootstrap for the PySide6 desktop preview."""

from __future__ import annotations

import sys

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication, QMessageBox

from ..assets import AssetRepository
from ..paths import AppPaths
from ..report import ReportConfigError, ReportTextBuilder, load_report_config
from ..settings import SettingsStore
from .clipboard import ClipboardService
from .controller import AppController
from .file_picker import FilePickerService
from .hotkey import HotkeyService
from .main_window import MainWindow
from .native.factory import (
    create_local_filesystem_policy,
    create_screen_permission_provider,
    create_screen_window_provider,
)
from .prompts import Prompts
from .screenshot import ScreenshotService
from .worker import OcrWorkerService


def apply_bundled_font(app: QApplication, paths: AppPaths) -> str | None:
    """Load the manifest UI font; return a warning if the fallback is used."""
    try:
        repository = AssetRepository.load(paths)
        font_asset = repository.get("ui_font")
        if font_asset is None:
            return "未找到界面字体资源，已使用系统字体。"
        font_id = QFontDatabase.addApplicationFont(str(font_asset.path))
        if font_id < 0:
            return "界面字体加载失败，已使用系统字体。"
        families = QFontDatabase.applicationFontFamilies(font_id)
    except Exception as exc:  # noqa: BLE001 - startup must still offer a fallback
        return f"界面字体加载失败，已使用系统字体：{exc}"
    if not families:
        return "界面字体加载失败，已使用系统字体。"
    app.setFont(QFont(families[0], 10))
    return None


def run_gui(paths: AppPaths | None = None) -> int:
    paths = paths or AppPaths.current()
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    app.setApplicationName("HIS-OCR")
    app.setApplicationDisplayName("HIS-OCR 离线识别助手")

    try:
        config = load_report_config(paths.config_dir)
    except ReportConfigError as exc:
        QMessageBox.critical(None, "HIS-OCR", f"无法加载报告配置：{exc}")
        return 1

    font_warning = apply_bundled_font(app, paths)
    settings_store = SettingsStore(paths.settings_path)

    try:
        policy = create_local_filesystem_policy()
        permission = create_screen_permission_provider()
        try:
            window_provider = create_screen_window_provider()
        except Exception:  # noqa: BLE001 - window snapping is optional
            window_provider = None
        window = MainWindow(
            settings=settings_store.load(),
            settings_store=settings_store,
        )
        controller = AppController(
            window,
            ReportTextBuilder(config),
            OcrWorkerService(paths),
            Prompts(),
            FilePickerService(policy),
            ScreenshotService(permission, window_provider=window_provider),
            HotkeyService(window),
            ClipboardService(),
        )
    except Exception as exc:  # noqa: BLE001 - startup errors need a readable message
        QMessageBox.critical(None, "HIS-OCR", f"无法启动界面：{exc}")
        return 1

    app.aboutToQuit.connect(controller.shutdown)
    window.show()
    if font_warning is not None:
        window.show_message(font_warning, tone="error")
    try:
        controller.start()
    except Exception as exc:  # noqa: BLE001 - startup errors need a readable message
        QMessageBox.critical(window, "HIS-OCR", f"无法启动识别引擎：{exc}")
        controller.shutdown()
        return 1
    return int(app.exec())
