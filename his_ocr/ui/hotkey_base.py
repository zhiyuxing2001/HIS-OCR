"""Native global-hotkey backend interface."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal


class NativeHotkey(QObject):
    triggered = Signal()

    def register(self) -> str | None:
        """Return None on success, or a user-facing error message."""
        raise NotImplementedError

    def unregister(self) -> None:
        raise NotImplementedError
