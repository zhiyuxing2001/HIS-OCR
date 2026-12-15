"""Non-native local image picker.

The dialog deliberately uses plain file-system calls and a QListWidget instead
of QFileDialog, QFileSystemModel, or Shell icon providers. This keeps the
Windows implementation away from common-dialog and Shell/registry paths.
"""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..input import SUPPORTED_IMAGE_SUFFIXES
from .native.base import LocalFileSystemPolicy


@dataclass(frozen=True, slots=True)
class DirectoryListing:
    directories: tuple[Path, ...]
    images: tuple[Path, ...]


def _is_link(path: Path) -> bool:
    try:
        return path.is_symlink() or os.path.isjunction(path)
    except OSError:
        return True


def read_image_directory(
    directory: Path,
    policy: LocalFileSystemPolicy,
) -> DirectoryListing:
    """Read one local folder, excluding links and non-image files."""
    directories: list[Path] = []
    images: list[Path] = []
    with os.scandir(directory) as entries:
        for entry in entries:
            if entry.name.startswith("."):
                continue
            item_path = Path(entry.path)
            if _is_link(item_path):
                continue
            try:
                if entry.is_dir(follow_symlinks=False):
                    if policy.is_local(item_path):
                        directories.append(item_path)
                elif (
                    entry.is_file(follow_symlinks=False)
                    and item_path.suffix.lower() in SUPPORTED_IMAGE_SUFFIXES
                ):
                    images.append(item_path)
            except OSError:
                continue

    directories.sort(key=lambda path: path.name.casefold())
    images.sort(key=lambda path: path.name.casefold())
    return DirectoryListing(tuple(directories), tuple(images))


class LocalImagePickerDialog(QDialog):
    def __init__(
        self,
        policy: LocalFileSystemPolicy,
        start_directory: Path,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._policy = policy
        self._current_directory: Path | None = None
        self._selected_path: Path | None = None
        self._roots: tuple[Path, ...] = policy.local_roots()

        self.setWindowTitle("选择图片")
        self.setModal(True)
        self.resize(700, 480)
        self.setMinimumSize(560, 360)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("根目录：", self))
        self._root_combo = QComboBox(self)
        for local_root in self._roots:
            self._root_combo.addItem(str(local_root), local_root)
        self._root_combo.currentIndexChanged.connect(self._on_root_changed)
        top_row.addWidget(self._root_combo, 1)
        self._up_button = QPushButton("上一级", self)
        self._up_button.clicked.connect(self._go_up)
        top_row.addWidget(self._up_button)
        root.addLayout(top_row)

        path_row = QHBoxLayout()
        path_row.addWidget(QLabel("当前目录：", self))
        self._path_edit = QLineEdit(self)
        self._path_edit.setReadOnly(True)
        path_row.addWidget(self._path_edit, 1)
        root.addLayout(path_row)

        self._list = QListWidget(self)
        self._list.itemSelectionChanged.connect(self._on_selection_changed)
        self._list.itemActivated.connect(self._on_item_activated)
        root.addWidget(self._list, 1)

        self._message_label = QLabel(self)
        self._message_label.setWordWrap(True)
        self._message_label.setStyleSheet("color: #c62828;")
        self._message_label.setVisible(False)
        root.addWidget(self._message_label)

        bottom_row = QHBoxLayout()
        hint = QLabel("仅显示本地 PNG、JPEG、BMP、TIFF、WebP 图片", self)
        hint.setStyleSheet("color: palette(mid);")
        bottom_row.addWidget(hint)
        bottom_row.addStretch(1)
        self._open_button = QPushButton("打开", self)
        self._open_button.setEnabled(False)
        self._open_button.setDefault(True)
        self._open_button.clicked.connect(self._accept_selected)
        bottom_row.addWidget(self._open_button)
        self._cancel_button = QPushButton("取消", self)
        self._cancel_button.clicked.connect(self.reject)
        bottom_row.addWidget(self._cancel_button)
        root.addLayout(bottom_row)

        self._navigate(start_directory, initial=True)

    @property
    def selected_path(self) -> Path | None:
        return self._selected_path

    def _set_message(self, text: str) -> None:
        self._message_label.setText(text)
        self._message_label.setVisible(bool(text))

    def _is_usable_directory(self, path: Path) -> bool:
        try:
            return path.is_dir() and not _is_link(path) and self._policy.is_local(path)
        except OSError:
            return False

    def _sync_root_combo(self, directory: Path) -> None:
        matching_index: int | None = None
        for index, local_root in enumerate(self._roots):
            try:
                if directory.is_relative_to(local_root):
                    if matching_index is None:
                        matching_index = index
                    else:
                        current_root = self._roots[matching_index]
                        if len(str(local_root)) > len(str(current_root)):
                            matching_index = index
            except ValueError:
                continue
        blocked = self._root_combo.blockSignals(True)
        self._root_combo.setCurrentIndex(
            matching_index if matching_index is not None else -1
        )
        self._root_combo.blockSignals(blocked)

    def _navigate(self, target: Path, *, initial: bool = False) -> bool:
        if not self._is_usable_directory(target):
            self._set_message("无法访问该文件夹。")
            return False
        try:
            listing = read_image_directory(target, self._policy)
        except OSError as exc:
            self._set_message(f"无法读取文件夹：{exc}")
            return False

        self._current_directory = target
        self._path_edit.setText(str(target))
        self._path_edit.setToolTip(str(target))
        self._set_message("")

        self._list.clear()
        for directory in listing.directories:
            item = QListWidgetItem(f"{directory.name}/")
            item.setData(Qt.ItemDataRole.UserRole, (directory, True))
            self._list.addItem(item)
        for image in listing.images:
            item = QListWidgetItem(image.name)
            item.setData(Qt.ItemDataRole.UserRole, (image, False))
            self._list.addItem(item)

        self._open_button.setEnabled(False)
        self._sync_root_combo(target)
        self._update_up_button()
        if initial:
            self._list.setCurrentRow(-1)
        return True

    def _update_up_button(self) -> None:
        directory = self._current_directory
        if directory is None:
            self._up_button.setEnabled(False)
            return
        parent = directory.parent
        self._up_button.setEnabled(
            parent != directory and self._is_usable_directory(parent)
        )

    def _on_root_changed(self, index: int) -> None:
        if index < 0:
            return
        local_root = self._root_combo.itemData(index)
        if isinstance(local_root, Path) and not self._navigate(local_root):
            self._sync_root_combo(self._current_directory or local_root)

    def _go_up(self) -> None:
        directory = self._current_directory
        if directory is None:
            return
        parent = directory.parent
        if parent != directory:
            self._navigate(parent)

    def _on_selection_changed(self) -> None:
        info = self._selected_item_info()
        self._open_button.setEnabled(info is not None and not info[1])

    def _selected_item_info(self) -> tuple[Path, bool] | None:
        item = self._list.currentItem()
        if item is None:
            return None
        data = item.data(Qt.ItemDataRole.UserRole)
        if (
            isinstance(data, tuple)
            and len(data) == 2
            and isinstance(data[0], Path)
            and isinstance(data[1], bool)
        ):
            return data
        return None

    def _on_item_activated(self, item: QListWidgetItem) -> None:
        data = item.data(Qt.ItemDataRole.UserRole)
        if (
            not isinstance(data, tuple)
            or len(data) != 2
            or not isinstance(data[0], Path)
            or not isinstance(data[1], bool)
        ):
            return
        path, is_directory = data
        if is_directory:
            self._navigate(path)
        else:
            self._select_file(path)

    def _accept_selected(self) -> None:
        info = self._selected_item_info()
        if info is None or info[1]:
            return
        self._select_file(info[0])

    def _select_file(self, path: Path) -> None:
        if not self._is_usable_file(path):
            self._set_message("只能选择受支持的本地图片文件。")
            return
        self._selected_path = path
        self.accept()

    def _is_usable_file(self, path: Path) -> bool:
        try:
            return (
                path.is_file()
                and not _is_link(path)
                and path.suffix.lower() in SUPPORTED_IMAGE_SUFFIXES
                and self._policy.is_local(path)
            )
        except OSError:
            return False


class FilePickerService:
    def __init__(self, policy: LocalFileSystemPolicy) -> None:
        self._policy = policy
        self._last_directory: Path | None = None

    def choose_image(self, parent: QWidget | None) -> Path | None:
        start = self._start_directory()
        dialog = LocalImagePickerDialog(self._policy, start, parent)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        selected = dialog.selected_path
        if (
            selected is None
            or not selected.is_file()
            or selected.suffix.lower() not in SUPPORTED_IMAGE_SUFFIXES
            or not self._policy.is_local(selected)
        ):
            return None
        self._last_directory = selected.parent
        return selected

    def _start_directory(self) -> Path:
        if (
            self._last_directory is not None
            and self._last_directory.is_dir()
            and self._policy.is_local(self._last_directory)
        ):
            return self._last_directory

        default = self._policy.default_directory()
        if default.is_dir() and self._policy.is_local(default):
            return default

        roots = self._policy.local_roots()
        for local_root in roots:
            if local_root.is_dir() and self._policy.is_local(local_root):
                return local_root
        return default

    @staticmethod
    def supported_suffixes() -> Sequence[str]:
        return tuple(sorted(SUPPORTED_IMAGE_SUFFIXES))
