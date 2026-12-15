"""macOS filesystem and screen-permission capability adapters."""

from __future__ import annotations

import ctypes
import os
from pathlib import Path

MNT_LOCAL = 0x00001000
_KNOWN_NETWORK_ROOTS = (
    Path("/net"),
    Path("/home"),
    Path("/Network"),
)


class _Statfs(ctypes.Structure):
    """The 64-bit macOS ``struct statfs`` layout."""

    _fields_ = [
        ("f_bsize", ctypes.c_uint32),
        ("f_iosize", ctypes.c_int32),
        ("f_blocks", ctypes.c_uint64),
        ("f_bfree", ctypes.c_uint64),
        ("f_bavail", ctypes.c_uint64),
        ("f_files", ctypes.c_uint64),
        ("f_ffree", ctypes.c_uint64),
        ("f_fsid", ctypes.c_int32 * 2),
        ("f_owner", ctypes.c_uint32),
        ("f_type", ctypes.c_uint32),
        ("f_flags", ctypes.c_uint32),
        ("f_fssubtype", ctypes.c_uint32),
        ("f_fstypename", ctypes.c_char * 16),
        ("f_mntonname", ctypes.c_char * 1024),
        ("f_mntfromname", ctypes.c_char * 1024),
        ("f_flags_ext", ctypes.c_uint32),
        ("f_reserved", ctypes.c_uint32 * 7),
    ]


class MacLocalFileSystem:
    def __init__(self) -> None:
        libc = ctypes.CDLL(None)
        self._statfs = libc.statfs
        self._statfs.argtypes = [ctypes.c_char_p, ctypes.POINTER(_Statfs)]
        self._statfs.restype = ctypes.c_int

    def is_local(self, path: Path) -> bool:
        for network_root in _KNOWN_NETWORK_ROOTS:
            if path == network_root or network_root in path.parents:
                return False
        try:
            encoded = os.fsencode(path)
        except (TypeError, UnicodeError):
            return False
        info = _Statfs()
        if self._statfs(encoded, ctypes.byref(info)) != 0:
            return False
        return bool(info.f_flags & MNT_LOCAL)

    def local_roots(self) -> tuple[Path, ...]:
        roots = [Path("/")]
        volumes = Path("/Volumes")
        try:
            entries = sorted(volumes.iterdir(), key=lambda item: item.name.casefold())
        except OSError:
            return tuple(roots)
        for entry in entries:
            try:
                if entry.is_symlink() or not entry.is_dir():
                    continue
            except OSError:
                continue
            if self.is_local(entry):
                roots.append(entry)
        return tuple(roots)

    def default_directory(self) -> Path:
        home = Path.home()
        if home.is_dir() and self.is_local(home):
            return home
        roots = self.local_roots()
        return roots[0] if roots else home


class MacScreenPermission:
    def __init__(self) -> None:
        self._coregraphics = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
        self._preflight = self._coregraphics.CGPreflightScreenCaptureAccess
        self._preflight.restype = ctypes.c_bool
        self._request = self._coregraphics.CGRequestScreenCaptureAccess
        self._request.restype = ctypes.c_bool

    def is_granted(self) -> bool:
        return bool(self._preflight())

    def request_access(self) -> bool:
        return bool(self._request())

    def denied_message(self) -> str:
        return (
            "无法读取屏幕。请在“系统设置 → 隐私与安全性 → 屏幕录制”中"
            "允许本应用，然后重新尝试截图。"
        )
