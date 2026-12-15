"""Fixtures and service fakes for headless UI tests."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest

from his_ocr.report import ReportTextBuilder, load_report_config
from his_ocr.ui.controller import AppController
from his_ocr.ui.main_window import MainWindow
from tests.support.ui_fakes import (
    FakeClipboardService,
    FakeFilePickerService,
    FakeHotkeyService,
    FakeOcrService,
    FakePrompts,
    FakeScreenshotService,
)


@dataclass
class UiEnvironment:
    window: MainWindow
    controller: AppController
    service: FakeOcrService
    screenshot: FakeScreenshotService
    hotkey: FakeHotkeyService
    prompts: FakePrompts
    picker: FakeFilePickerService
    clipboard: FakeClipboardService


@pytest.fixture
def ui_env(qtbot, project_root: Path) -> UiEnvironment:
    window = MainWindow(auto_hide=False)
    window.show()
    qtbot.addWidget(window)

    service = FakeOcrService()
    screenshot = FakeScreenshotService()
    hotkey = FakeHotkeyService()
    prompts = FakePrompts()
    picker = FakeFilePickerService()
    clipboard = FakeClipboardService()
    controller = AppController(
        window,
        ReportTextBuilder(load_report_config(project_root / "config")),
        service,
        prompts,
        picker,
        screenshot,
        hotkey,
        clipboard,
    )
    controller.start()

    environment = UiEnvironment(
        window=window,
        controller=controller,
        service=service,
        screenshot=screenshot,
        hotkey=hotkey,
        prompts=prompts,
        picker=picker,
        clipboard=clipboard,
    )
    yield environment
    controller.shutdown()


@pytest.fixture
def ready_env(ui_env: UiEnvironment) -> UiEnvironment:
    ui_env.service.emit_engine_ready()
    return ui_env
