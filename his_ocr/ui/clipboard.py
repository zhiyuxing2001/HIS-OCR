"""Clipboard output adapter; the UI only writes plain text."""

from __future__ import annotations

from PySide6.QtGui import QGuiApplication


class ClipboardService:
    def set_text(self, text: str) -> None:
        clipboard = QGuiApplication.clipboard()
        if clipboard is None:
            raise RuntimeError("剪贴板不可用。")
        clipboard.setText(text)
