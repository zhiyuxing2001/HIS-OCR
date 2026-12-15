from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtWidgets import QWidget

from his_ocr.ui.hotkey import HotkeyService, hotkey_label
from his_ocr.ui.native.hotkey_windows import (
    HOTKEY_ID,
    WM_HOTKEY,
    _WindowsHotkeyFilter,
)
from tests.support.ui_fakes import FakeNativeHotkey


def test_native_hotkey_success_is_forwarded_and_unregistered(qtbot) -> None:
    parent = QWidget()
    qtbot.addWidget(parent)
    native = FakeNativeHotkey()
    service = HotkeyService(parent, native_factory=lambda: native)
    triggered: list[bool] = []
    service.triggered.connect(lambda: triggered.append(True))

    status = service.register()

    assert status.available
    assert status.global_scope
    assert native.register_calls == 1
    assert native.unregister_calls == 0
    native.emit_triggered()
    assert triggered == [True]

    service.unregister()
    assert native.unregister_calls == 1
    assert service.status.available


def test_native_hotkey_failure_installs_in_app_fallback(qtbot) -> None:
    parent = QWidget()
    qtbot.addWidget(parent)
    native = FakeNativeHotkey("已被占用")
    service = HotkeyService(parent, native_factory=lambda: native)
    triggered: list[bool] = []
    service.triggered.connect(lambda: triggered.append(True))

    status = service.register()

    assert status.available
    assert not status.global_scope
    assert status.message == "已被占用 已启用应用内快捷键。"
    assert native.unregister_calls == 1
    assert service._shortcut is not None

    service._shortcut.activated.emit()
    assert triggered == [True]

    service.unregister()
    assert service._shortcut is None


def test_missing_fallback_reports_hotkey_unavailable(qtbot, monkeypatch) -> None:
    parent = QWidget()
    qtbot.addWidget(parent)
    native = FakeNativeHotkey("已被占用")
    service = HotkeyService(parent, native_factory=lambda: native)

    def broken_shortcut(*args, **kwargs):
        raise RuntimeError("no shortcut")

    monkeypatch.setattr("his_ocr.ui.hotkey.QShortcut", broken_shortcut)

    status = service.register()

    assert not status.available
    assert not status.global_scope
    assert status.message == "已被占用"


def test_factory_exception_falls_back_without_crashing(qtbot) -> None:
    parent = QWidget()
    qtbot.addWidget(parent)

    def broken_factory():
        raise RuntimeError("no native backend")

    service = HotkeyService(parent, native_factory=broken_factory)
    status = service.register()

    assert status.available
    assert not status.global_scope
    assert "no native backend" in (status.message or "")


def test_hotkey_label_contains_the_physical_o_key() -> None:
    assert hotkey_label().endswith("+O")


def test_windows_native_event_filter_recognizes_our_hotkey() -> None:
    fired: list[bool] = []
    event_filter = _WindowsHotkeyFilter(lambda: fired.append(True), HOTKEY_ID)
    message = wintypes.MSG()
    message.message = WM_HOTKEY
    message.wParam = HOTKEY_ID

    handled, result = event_filter.nativeEventFilter(
        b"windows_dispatcher_MSG",
        ctypes.addressof(message),
    )
    ignored, ignored_result = event_filter.nativeEventFilter(
        b"windows_dispatcher_MSG",
        ctypes.addressof(wintypes.MSG()),
    )

    assert handled
    assert result == 0
    assert fired == [True]
    assert not ignored
    assert ignored_result == 0
