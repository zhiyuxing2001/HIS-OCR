"""Windows filesystem and screen-permission capability adapters."""

from __future__ import annotations

import ctypes
import ntpath
from pathlib import Path
from typing import Protocol

DRIVE_REMOVABLE = 2
DRIVE_FIXED = 3
DRIVE_REMOTE = 4
DRIVE_CDROM = 5
DRIVE_RAMDISK = 6
_LOCAL_DRIVE_TYPES = frozenset(
    {DRIVE_REMOVABLE, DRIVE_FIXED, DRIVE_CDROM, DRIVE_RAMDISK}
)


class _DriveApi(Protocol):
    def logical_drives(self) -> int: ...

    def drive_type(self, root: str) -> int: ...


class _Win32DriveApi:
    def __init__(self) -> None:
        from ctypes import wintypes

        self._kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        self._kernel32.GetLogicalDrives.restype = wintypes.DWORD
        self._kernel32.GetDriveTypeW.argtypes = [wintypes.LPCWSTR]
        self._kernel32.GetDriveTypeW.restype = wintypes.UINT

    def logical_drives(self) -> int:
        return int(self._kernel32.GetLogicalDrives())

    def drive_type(self, root: str) -> int:
        return int(self._kernel32.GetDriveTypeW(root))


def _drive_root(path: str) -> str | None:
    """Return ``X:\\`` for a drive-letter path, rejecting UNC paths."""
    drive, _rest = ntpath.splitdrive(path)
    if len(drive) != 2 or drive[1] != ":" or not drive[0].isalpha():
        return None
    return drive.upper() + "\\"


def _drive_roots(api: _DriveApi) -> tuple[Path, ...]:
    mask = api.logical_drives()
    roots: list[Path] = []
    for offset in range(26):
        if not mask & (1 << offset):
            continue
        root = f"{chr(ord('A') + offset)}:\\"
        if api.drive_type(root) in _LOCAL_DRIVE_TYPES:
            roots.append(Path(root))
    return tuple(roots)


class WindowsLocalFileSystem:
    def __init__(self, api: _DriveApi | None = None) -> None:
        self._api = api or _Win32DriveApi()

    def local_roots(self) -> tuple[Path, ...]:
        return _drive_roots(self._api)

    def is_local(self, path: Path) -> bool:
        root = _drive_root(str(path))
        if root is None:
            return False
        return self._api.drive_type(root) in _LOCAL_DRIVE_TYPES

    def default_directory(self) -> Path:
        home = Path.home()
        if home.is_dir() and self.is_local(home):
            return home
        roots = self.local_roots()
        if roots:
            return roots[0]
        return home


class WindowsScreenPermission:
    def is_granted(self) -> bool:
        return True

    def request_access(self) -> bool:
        return True

    def denied_message(self) -> str:
        return "无法读取屏幕内容，请检查系统设置后重试。"
