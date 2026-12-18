"""Windows filesystem and screen-permission capability adapters."""

from __future__ import annotations

import ctypes
import ntpath
import os
from collections.abc import Sequence
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .base import (
    MIN_SCREEN_WINDOW_HEIGHT,
    MIN_SCREEN_WINDOW_WIDTH,
    ScreenWindow,
)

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


@dataclass(frozen=True, slots=True)
class _WindowRecord:
    process_id: int
    class_name: str
    visible: bool
    minimized: bool
    cloaked: bool
    left: int
    top: int
    width: int
    height: int


class _WindowEnumerationApi(Protocol):
    def target_monitor_rect(self) -> tuple[int, int, int, int] | None: ...

    def windows(self) -> Sequence[_WindowRecord]: ...


class _Win32Rect(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class _Win32MonitorInfo(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint32),
        ("rcMonitor", _Win32Rect),
        ("rcWork", _Win32Rect),
        ("dwFlags", ctypes.c_uint32),
    ]


class _Win32WindowEnumerator:
    _GW_HWNDNEXT = 2
    _MONITOR_DEFAULTTONEAREST = 2
    _DWMWA_EXTENDED_FRAME_BOUNDS = 9
    _DWMWA_CLOAKED = 14

    def __init__(self) -> None:
        self._user32 = ctypes.WinDLL("user32", use_last_error=True)
        self._dwmapi = ctypes.WinDLL("dwmapi", use_last_error=True)

        self._user32.GetTopWindow.argtypes = [ctypes.c_void_p]
        self._user32.GetTopWindow.restype = ctypes.c_void_p
        self._user32.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
        self._user32.GetWindow.restype = ctypes.c_void_p
        self._user32.IsWindowVisible.argtypes = [ctypes.c_void_p]
        self._user32.IsWindowVisible.restype = ctypes.c_int
        self._user32.IsIconic.argtypes = [ctypes.c_void_p]
        self._user32.IsIconic.restype = ctypes.c_int
        self._user32.GetClassNameW.argtypes = [
            ctypes.c_void_p,
            wintypes.LPWSTR,
            ctypes.c_int,
        ]
        self._user32.GetClassNameW.restype = ctypes.c_int
        self._user32.GetWindowThreadProcessId.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(wintypes.DWORD),
        ]
        self._user32.GetWindowThreadProcessId.restype = wintypes.DWORD
        self._user32.GetWindowRect.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_Win32Rect),
        ]
        self._user32.GetWindowRect.restype = ctypes.c_int
        self._user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        self._user32.GetCursorPos.restype = ctypes.c_int
        self._user32.MonitorFromPoint.argtypes = [
            wintypes.POINT,
            ctypes.c_uint32,
        ]
        self._user32.MonitorFromPoint.restype = ctypes.c_void_p
        self._user32.GetMonitorInfoW.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_Win32MonitorInfo),
        ]
        self._user32.GetMonitorInfoW.restype = ctypes.c_int

        self._dwmapi.DwmGetWindowAttribute.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_uint32,
        ]
        self._dwmapi.DwmGetWindowAttribute.restype = ctypes.c_long

    def target_monitor_rect(self) -> tuple[int, int, int, int] | None:
        point = wintypes.POINT()
        if not self._user32.GetCursorPos(ctypes.byref(point)):
            return None
        monitor = self._user32.MonitorFromPoint(
            point,
            self._MONITOR_DEFAULTTONEAREST,
        )
        if not monitor:
            return None
        info = _Win32MonitorInfo()
        info.cbSize = ctypes.sizeof(_Win32MonitorInfo)
        if not self._user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            return None
        return (
            int(info.rcMonitor.left),
            int(info.rcMonitor.top),
            int(info.rcMonitor.right - info.rcMonitor.left),
            int(info.rcMonitor.bottom - info.rcMonitor.top),
        )

    def windows(self) -> tuple[_WindowRecord, ...]:
        records: list[_WindowRecord] = []
        handle = self._user32.GetTopWindow(None)
        seen = 0
        while handle and seen < 2048:
            record = self._read_window(handle)
            if record is not None:
                records.append(record)
            handle = self._user32.GetWindow(handle, self._GW_HWNDNEXT)
            seen += 1
        return tuple(records)

    def _read_window(self, handle: int) -> _WindowRecord | None:
        process_id = wintypes.DWORD()
        self._user32.GetWindowThreadProcessId(
            handle,
            ctypes.byref(process_id),
        )
        class_buffer = ctypes.create_unicode_buffer(256)
        self._user32.GetClassNameW(handle, class_buffer, len(class_buffer))
        rectangle = self._visible_bounds(handle)
        if rectangle is None:
            return None
        return _WindowRecord(
            process_id=int(process_id.value),
            class_name=class_buffer.value,
            visible=bool(self._user32.IsWindowVisible(handle)),
            minimized=bool(self._user32.IsIconic(handle)),
            cloaked=self._is_cloaked(handle),
            left=int(rectangle.left),
            top=int(rectangle.top),
            width=int(rectangle.right - rectangle.left),
            height=int(rectangle.bottom - rectangle.top),
        )

    def _visible_bounds(self, handle: int) -> _Win32Rect | None:
        rectangle = _Win32Rect()
        result = self._dwmapi.DwmGetWindowAttribute(
            handle,
            self._DWMWA_EXTENDED_FRAME_BOUNDS,
            ctypes.byref(rectangle),
            ctypes.sizeof(rectangle),
        )
        if result == 0 and rectangle.right > rectangle.left:
            return rectangle
        if self._user32.GetWindowRect(handle, ctypes.byref(rectangle)):
            return rectangle
        return None

    def _is_cloaked(self, handle: int) -> bool:
        cloaked = wintypes.DWORD()
        result = self._dwmapi.DwmGetWindowAttribute(
            handle,
            self._DWMWA_CLOAKED,
            ctypes.byref(cloaked),
            ctypes.sizeof(cloaked),
        )
        return result == 0 and bool(cloaked.value)


_SHELL_WINDOW_CLASSES = frozenset(
    {
        "Progman",
        "WorkerW",
        "Shell_TrayWnd",
        "Shell_SecondaryTrayWnd",
        "Windows.UI.Core.CoreWindow",
        "MultitaskingViewFrame",
    }
)


class WindowsScreenWindowProvider:
    """Enumerate visible top-level windows over the cursor's monitor."""

    def __init__(self, api: _WindowEnumerationApi | None = None) -> None:
        self._api = api or _Win32WindowEnumerator()

    def screen_windows(
        self,
        device_pixel_ratio: float,
    ) -> tuple[ScreenWindow, ...]:
        if device_pixel_ratio <= 0:
            return ()
        monitor = self._api.target_monitor_rect()
        if monitor is None:
            return ()
        monitor_left, monitor_top, monitor_width, monitor_height = monitor
        if monitor_width <= 0 or monitor_height <= 0:
            return ()
        monitor_right = monitor_left + monitor_width
        monitor_bottom = monitor_top + monitor_height
        own_process = os.getpid()
        result: list[ScreenWindow] = []
        for window in self._api.windows():
            if window.process_id == own_process:
                continue
            if not window.visible or window.minimized or window.cloaked:
                continue
            if window.class_name in _SHELL_WINDOW_CLASSES:
                continue
            left = max(window.left, monitor_left)
            top = max(window.top, monitor_top)
            right = min(window.left + window.width, monitor_right)
            bottom = min(window.top + window.height, monitor_bottom)
            if right <= left or bottom <= top:
                continue
            local_left = round((left - monitor_left) / device_pixel_ratio)
            local_top = round((top - monitor_top) / device_pixel_ratio)
            local_right = round((right - monitor_left) / device_pixel_ratio)
            local_bottom = round((bottom - monitor_top) / device_pixel_ratio)
            width = local_right - local_left
            height = local_bottom - local_top
            if width < MIN_SCREEN_WINDOW_WIDTH or height < MIN_SCREEN_WINDOW_HEIGHT:
                continue
            result.append(
                ScreenWindow(
                    left=local_left,
                    top=local_top,
                    width=width,
                    height=height,
                )
            )
        return tuple(result)
