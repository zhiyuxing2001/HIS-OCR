"""Global screenshot hotkey service with an in-app fallback."""

from __future__ import annotations

import sys
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QWidget

from .hotkey_base import NativeHotkey

HOTKEY_KEY = Qt.Key.Key_O


@dataclass(frozen=True, slots=True)
class HotkeyStatus:
    available: bool
    global_scope: bool
    message: str | None = None


def hotkey_label() -> str:
    if sys.platform == "darwin":
        return "Ctrl+Option+Shift+O"
    return "Ctrl+Alt+Shift+O"


def _fallback_sequence() -> QKeySequence:
    modifiers = (
        Qt.KeyboardModifier.ControlModifier
        | Qt.KeyboardModifier.AltModifier
        | Qt.KeyboardModifier.ShiftModifier
    )
    return QKeySequence(modifiers | HOTKEY_KEY)


def create_native_hotkey() -> NativeHotkey:
    if sys.platform == "win32":
        from .native.hotkey_windows import WindowsHotkey

        return WindowsHotkey()
    if sys.platform == "darwin":
        from .native.hotkey_macos import MacHotkey

        return MacHotkey()
    raise RuntimeError("HIS-OCR only supports Windows and macOS.")


class HotkeyService(QObject):
    triggered = Signal()

    def __init__(
        self,
        parent: QWidget,
        *,
        native_factory: Callable[[], NativeHotkey] = create_native_hotkey,
    ) -> None:
        super().__init__(parent)
        self._parent = parent
        self._native_factory = native_factory
        self._native: NativeHotkey | None = None
        self._shortcut: QShortcut | None = None
        self._status = HotkeyStatus(False, False)
        self._started = False

    @property
    def status(self) -> HotkeyStatus:
        return self._status

    def register(self) -> HotkeyStatus:
        if self._started:
            return self._status
        self._started = True

        try:
            native = self._native_factory()
        except Exception as exc:  # noqa: BLE001 - platform setup failures vary
            return self._install_fallback(str(exc))

        native.triggered.connect(self.triggered)
        error = native.register()
        if error is None:
            self._native = native
            self._status = HotkeyStatus(True, True)
            return self._status

        native.unregister()
        native.deleteLater()
        return self._install_fallback(error)

    def unregister(self) -> None:
        self._started = False
        native = self._native
        self._native = None
        if native is not None:
            native.unregister()
            native.deleteLater()
        shortcut = self._shortcut
        self._shortcut = None
        if shortcut is not None:
            shortcut.setEnabled(False)
            shortcut.deleteLater()

    def _install_fallback(self, native_error: str) -> HotkeyStatus:
        try:
            shortcut = QShortcut(_fallback_sequence(), self._parent)
            shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            shortcut.activated.connect(self.triggered)
        except Exception:  # noqa: BLE001 - only a last-resort fallback
            self._status = HotkeyStatus(False, False, native_error)
            return self._status

        self._shortcut = shortcut
        message = f"{native_error} 已启用应用内快捷键。"
        self._status = HotkeyStatus(True, False, message)
        return self._status
