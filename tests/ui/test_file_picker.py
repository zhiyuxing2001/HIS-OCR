from __future__ import annotations

import sys
from pathlib import Path

import pytest
from PySide6.QtWidgets import QDialog

from his_ocr.ui.file_picker import (
    FilePickerService,
    LocalImagePickerDialog,
    read_image_directory,
)
from his_ocr.ui.native.macos import MacLocalFileSystem
from his_ocr.ui.native.windows import WindowsLocalFileSystem
from tests.support.ui_fakes import FakeFileSystemPolicy


def _create_tree(root: Path) -> None:
    (root / "alpha").mkdir()
    (root / "beta").mkdir()
    (root / ".hidden-dir").mkdir()
    (root / "alpha" / "nested.png").write_bytes(b"not decoded by this test")
    (root / "b.png").write_bytes(b"")
    (root / "a.JPG").write_bytes(b"")
    (root / "c.webp").write_bytes(b"")
    (root / "notes.txt").write_text("not an image", encoding="utf-8")
    (root / ".hidden.png").write_bytes(b"")
    (root / "remote").mkdir()
    (root / "remote" / "network.png").write_bytes(b"")


def test_directory_listing_filters_images_and_links(tmp_path: Path) -> None:
    _create_tree(tmp_path)
    policy = FakeFileSystemPolicy(
        [tmp_path],
        tmp_path,
        local_roots={tmp_path},
    )
    linked_dir = False
    linked_file = False
    try:
        (tmp_path / "linked-dir").symlink_to(
            tmp_path / "alpha", target_is_directory=True
        )
        linked_dir = True
    except OSError:
        pass
    try:
        (tmp_path / "linked.png").symlink_to(tmp_path / "b.png")
        linked_file = True
    except OSError:
        pass

    listing = read_image_directory(tmp_path, policy)

    assert [path.name for path in listing.directories] == [
        "alpha",
        "beta",
        "remote",
    ]
    assert [path.name for path in listing.images] == [
        "a.JPG",
        "b.png",
        "c.webp",
    ]
    if linked_dir:
        assert all(path.name != "linked-dir" for path in listing.directories)
    if linked_file:
        assert all(path.name != "linked.png" for path in listing.images)


def test_directory_listing_respects_local_policy(tmp_path: Path) -> None:
    local = tmp_path / "local"
    remote = tmp_path / "remote"
    local.mkdir()
    remote.mkdir()
    (remote / "remote.png").write_bytes(b"")
    policy = FakeFileSystemPolicy(
        [local],
        local,
        local_roots={local},
    )

    listing = read_image_directory(tmp_path, policy)

    assert [path.name for path in listing.directories] == ["local"]
    assert listing.images == ()


def test_picker_dialog_selects_only_images(qtbot, tmp_path: Path) -> None:
    _create_tree(tmp_path)
    policy = FakeFileSystemPolicy(
        [tmp_path],
        tmp_path,
        local_roots={tmp_path},
    )
    dialog = LocalImagePickerDialog(policy, tmp_path)
    qtbot.addWidget(dialog)

    labels = [dialog._list.item(row).text() for row in range(dialog._list.count())]
    assert "notes.txt" not in labels
    assert ".hidden.png" not in labels
    assert "b.png" in labels
    assert dialog.selected_path is None

    file_row = labels.index("b.png")
    dialog._list.setCurrentRow(file_row)
    assert dialog._open_button.isEnabled()
    dialog._open_button.click()

    assert dialog.result() == dialog.DialogCode.Accepted
    assert dialog.selected_path == tmp_path / "b.png"


def test_file_picker_service_remembers_last_directory(
    qtbot,
    tmp_path: Path,
    monkeypatch,
) -> None:
    first_dir = tmp_path / "first"
    first_dir.mkdir()
    report = first_dir / "report.png"
    report.write_bytes(b"")
    policy = FakeFileSystemPolicy(
        [tmp_path],
        first_dir,
        local_roots={tmp_path},
    )
    starts: list[Path] = []

    class StubDialog:
        def __init__(self, _policy, start_directory, _parent=None) -> None:
            starts.append(start_directory)
            self.selected_path: Path | None = report

        def exec(self):
            return QDialog.DialogCode.Accepted

    monkeypatch.setattr(
        "his_ocr.ui.file_picker.LocalImagePickerDialog",
        StubDialog,
    )
    service = FilePickerService(policy)

    assert service.choose_image(None) == report
    assert starts == [first_dir]
    assert service.choose_image(None) == report
    assert starts == [first_dir, first_dir]


def test_picker_dialog_double_click_enters_directory(qtbot, tmp_path: Path) -> None:
    _create_tree(tmp_path)
    policy = FakeFileSystemPolicy(
        [tmp_path],
        tmp_path,
        local_roots={tmp_path},
    )
    dialog = LocalImagePickerDialog(policy, tmp_path)
    qtbot.addWidget(dialog)

    labels = [dialog._list.item(row).text() for row in range(dialog._list.count())]
    dialog._on_item_activated(dialog._list.item(labels.index("alpha/")))

    assert dialog._list.count() == 1
    assert dialog._list.item(0).text() == "nested.png"


def test_windows_policy_uses_fixed_and_removable_drives() -> None:
    class FakeApi:
        def logical_drives(self) -> int:
            # C: fixed, D: remote, E: removable, F: CD-ROM.
            return sum(1 << (ord(letter) - ord("A")) for letter in "CDEF")

        def drive_type(self, root: str) -> int:
            return {
                "C:\\": 3,
                "D:\\": 4,
                "E:\\": 2,
                "F:\\": 5,
            }.get(root, 0)

    policy = WindowsLocalFileSystem(FakeApi())

    assert [str(root) for root in policy.local_roots()] == [
        "C:\\",
        "E:\\",
        "F:\\",
    ]
    assert policy.is_local(Path("C:\\folder\\report.png"))
    assert not policy.is_local(Path("D:\\folder\\report.png"))
    assert not policy.is_local(Path("\\\\server\\share\\report.png"))


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-only drive policy")
def test_windows_policy_enumerates_real_drives() -> None:
    policy = WindowsLocalFileSystem()

    roots = policy.local_roots()

    assert roots
    assert any(root.drive.upper() == "C:" for root in roots)
    assert all(policy.is_local(root) for root in roots)


def test_windows_policy_has_no_remote_fallback() -> None:
    class RemoteApi:
        def logical_drives(self) -> int:
            return 1 << (ord("Z") - ord("A"))

        def drive_type(self, root: str) -> int:
            return 4

    policy = WindowsLocalFileSystem(RemoteApi())

    assert policy.local_roots() == ()
    assert not policy.is_local(Path("Z:\\folder\\report.png"))


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS-only mount policy")
def test_macos_policy_recognizes_local_root() -> None:
    policy = MacLocalFileSystem()

    assert policy.is_local(Path("/"))
    assert policy.is_local(Path.home())
    assert Path("/") in policy.local_roots()
    assert not policy.is_local(Path("/net"))
    assert not policy.is_local(Path("/net/server/share/report.png"))
    assert not policy.is_local(Path("/home"))
