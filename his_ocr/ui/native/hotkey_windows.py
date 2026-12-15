"""Windows global hotkey via ``RegisterHotKey`` and Qt's native event filter."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication

from ..hotkey_base import NativeHotkey

WM_HOTKEY = 0x0312
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_NOREPEAT = 0x4000
HOTKEY_ID = 0x4F43
HOTKEY_VK_O = 0x4F


class _WindowsHotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, callback, hotkey_id: int) -> None:
        super().__init__()
        self._callback = callback
        self._hotkey_id = hotkey_id

    def nativeEventFilter(self, event_type, message) -> tuple[bool, int]:
        if bytes(event_type) not in (
            b"windows_generic_MSG",
            b"windows_dispatcher_MSG",
        ):
            return False, 0
        address = message if isinstance(message, int) else int(message)
        msg = wintypes.MSG.from_address(address)
        if msg.message == WM_HOTKEY and int(msg.wParam) == self._hotkey_id:
            self._callback()
            return True, 0
        return False, 0


class WindowsHotkey(NativeHotkey):
    def __init__(self) -> None:
        super().__init__()
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._user32.RegisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.UINT,
            wintypes.UINT,
        ]
        self._user32.RegisterHotKey.restype = wintypes.BOOL
        self._user32.UnregisterHotKey.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
        ]
        self._user32.UnregisterHotKey.restype = wintypes.BOOL
        self._filter: _WindowsHotkeyFilter | None = None
        self._registered = False

    def register(self) -> str | None:
        if self._registered:
            return None
        app = QCoreApplication.instance()
        if app is None:
            return "Qt 事件循环尚未创建。"
        filter_object = _WindowsHotkeyFilter(self.triggered.emit, HOTKEY_ID)
        app.installNativeEventFilter(filter_object)
        modifiers = MOD_CONTROL | MOD_ALT | MOD_SHIFT | MOD_NOREPEAT
        if not self._user32.RegisterHotKey(
            None,
            HOTKEY_ID,
            modifiers,
            HOTKEY_VK_O,
        ):
            app.removeNativeEventFilter(filter_object)
            error_code = ctypes.get_last_error()
            return f"全局快捷键注册失败（Windows 错误 {error_code}），可能已被其他程序占用。"
        self._filter = filter_object
        self._registered = True
        return None

    def unregister(self) -> None:
        if not self._registered:
            return
        self._user32.UnregisterHotKey(None, HOTKEY_ID)
        app = QCoreApplication.instance()
        if app is not None and self._filter is not None:
            app.removeNativeEventFilter(self._filter)
        self._filter = None
        self._registered = False
