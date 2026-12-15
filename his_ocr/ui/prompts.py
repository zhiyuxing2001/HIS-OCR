"""Confirmation dialogs used before discarding user-edited text."""

from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget


class Prompts:
    """Small seam around modal confirmations so controller tests stay headless."""

    def confirm_replace(self, parent: QWidget | None, message: str) -> bool:
        box = QMessageBox(parent)
        box.setWindowTitle("HIS-OCR")
        box.setIcon(QMessageBox.Icon.Warning)
        box.setText(message)
        continue_button = box.addButton(
            "丢弃修改并继续", QMessageBox.ButtonRole.DestructiveRole
        )
        cancel_button = box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(cancel_button)
        box.exec()
        return box.clickedButton() is continue_button
