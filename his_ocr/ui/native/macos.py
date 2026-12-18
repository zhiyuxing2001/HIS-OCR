"""macOS filesystem and screen-permission capability adapters."""

from __future__ import annotations

import ctypes
import os
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from .base import (
    MIN_SCREEN_WINDOW_HEIGHT,
    MIN_SCREEN_WINDOW_WIDTH,
    ScreenWindow,
)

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


@dataclass(frozen=True, slots=True)
class _MacWindowRecord:
    process_id: int
    owner_name: str
    layer: int
    alpha: float
    left: float
    top: float
    width: float
    height: float


class _WindowEnumerationApi(Protocol):
    def target_display_bounds(self) -> tuple[float, float, float, float] | None: ...

    def windows(self) -> Sequence[_MacWindowRecord]: ...


class _CGPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class _CGSize(ctypes.Structure):
    _fields_ = [("width", ctypes.c_double), ("height", ctypes.c_double)]


class _CGRect(ctypes.Structure):
    _fields_ = [("origin", _CGPoint), ("size", _CGSize)]


class _CoreGraphicsWindowApi:
    _WINDOW_LIST_OPTIONS = (1 << 0) | (1 << 4)
    _CF_NUMBER_SINT64 = 4
    _CF_NUMBER_DOUBLE = 13
    _UTF8 = 0x08000100

    def __init__(self) -> None:
        self._cg = ctypes.CDLL(
            "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
        )
        self._cf = ctypes.CDLL(
            "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )

        self._cg.CGEventCreate.argtypes = [ctypes.c_void_p]
        self._cg.CGEventCreate.restype = ctypes.c_void_p
        self._cg.CGEventGetLocation.argtypes = [ctypes.c_void_p]
        self._cg.CGEventGetLocation.restype = _CGPoint
        self._cg.CGGetDisplaysWithPoint.argtypes = [
            _CGPoint,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_uint32),
            ctypes.POINTER(ctypes.c_uint32),
        ]
        self._cg.CGGetDisplaysWithPoint.restype = ctypes.c_int32
        self._cg.CGDisplayBounds.argtypes = [ctypes.c_uint32]
        self._cg.CGDisplayBounds.restype = _CGRect
        self._cg.CGMainDisplayID.restype = ctypes.c_uint32
        self._cg.CGWindowListCopyWindowInfo.argtypes = [
            ctypes.c_uint32,
            ctypes.c_uint32,
        ]
        self._cg.CGWindowListCopyWindowInfo.restype = ctypes.c_void_p
        self._cg.CGRectMakeWithDictionaryRepresentation.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(_CGRect),
        ]
        self._cg.CGRectMakeWithDictionaryRepresentation.restype = ctypes.c_bool

        self._cf.CFRelease.argtypes = [ctypes.c_void_p]
        self._cf.CFRelease.restype = None
        self._cf.CFArrayGetCount.argtypes = [ctypes.c_void_p]
        self._cf.CFArrayGetCount.restype = ctypes.c_long
        self._cf.CFArrayGetValueAtIndex.argtypes = [
            ctypes.c_void_p,
            ctypes.c_long,
        ]
        self._cf.CFArrayGetValueAtIndex.restype = ctypes.c_void_p
        self._cf.CFDictionaryGetValue.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self._cf.CFDictionaryGetValue.restype = ctypes.c_void_p
        self._cf.CFNumberGetValue.argtypes = [
            ctypes.c_void_p,
            ctypes.c_int,
            ctypes.c_void_p,
        ]
        self._cf.CFNumberGetValue.restype = ctypes.c_bool
        self._cf.CFStringGetLength.argtypes = [ctypes.c_void_p]
        self._cf.CFStringGetLength.restype = ctypes.c_long
        self._cf.CFStringGetCString.argtypes = [
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_long,
            ctypes.c_uint32,
        ]
        self._cf.CFStringGetCString.restype = ctypes.c_bool

        self._keys = {
            name: ctypes.c_void_p.in_dll(self._cg, name).value
            for name in (
                "kCGWindowBounds",
                "kCGWindowOwnerPID",
                "kCGWindowLayer",
                "kCGWindowAlpha",
                "kCGWindowOwnerName",
            )
        }

    def target_display_bounds(self) -> tuple[float, float, float, float] | None:
        event = self._cg.CGEventCreate(None)
        if not event:
            return None
        try:
            point = self._cg.CGEventGetLocation(event)
        finally:
            self._cf.CFRelease(event)

        displays = (ctypes.c_uint32 * 8)()
        count = ctypes.c_uint32()
        status = self._cg.CGGetDisplaysWithPoint(
            point,
            len(displays),
            displays,
            ctypes.byref(count),
        )
        if status != 0 or count.value <= 0:
            display_id = self._cg.CGMainDisplayID()
        else:
            display_id = displays[0]
        bounds = self._cg.CGDisplayBounds(display_id)
        return (
            float(bounds.origin.x),
            float(bounds.origin.y),
            float(bounds.size.width),
            float(bounds.size.height),
        )

    def windows(self) -> tuple[_MacWindowRecord, ...]:
        array = self._cg.CGWindowListCopyWindowInfo(
            self._WINDOW_LIST_OPTIONS,
            0,
        )
        if not array:
            return ()
        try:
            records: list[_MacWindowRecord] = []
            for index in range(self._cf.CFArrayGetCount(array)):
                dictionary = self._cf.CFArrayGetValueAtIndex(array, index)
                if not dictionary:
                    continue
                bounds = self._cf.CFDictionaryGetValue(
                    dictionary,
                    self._keys["kCGWindowBounds"],
                )
                rectangle = _CGRect()
                if not bounds or not self._cg.CGRectMakeWithDictionaryRepresentation(
                    bounds,
                    ctypes.byref(rectangle),
                ):
                    continue
                process_id = ctypes.c_long()
                layer = ctypes.c_long()
                alpha = ctypes.c_double()
                if not self._number(
                    dictionary,
                    "kCGWindowOwnerPID",
                    self._CF_NUMBER_SINT64,
                    ctypes.byref(process_id),
                ):
                    continue
                self._number(
                    dictionary,
                    "kCGWindowLayer",
                    self._CF_NUMBER_SINT64,
                    ctypes.byref(layer),
                )
                self._number(
                    dictionary,
                    "kCGWindowAlpha",
                    self._CF_NUMBER_DOUBLE,
                    ctypes.byref(alpha),
                )
                owner = self._dictionary_string(dictionary, "kCGWindowOwnerName")
                records.append(
                    _MacWindowRecord(
                        process_id=int(process_id.value),
                        owner_name=owner,
                        layer=int(layer.value),
                        alpha=float(alpha.value),
                        left=float(rectangle.origin.x),
                        top=float(rectangle.origin.y),
                        width=float(rectangle.size.width),
                        height=float(rectangle.size.height),
                    )
                )
            return tuple(records)
        finally:
            self._cf.CFRelease(array)

    def _number(
        self,
        dictionary: int,
        key_name: str,
        number_type: int,
        destination: object,
    ) -> bool:
        value = self._cf.CFDictionaryGetValue(
            dictionary,
            self._keys[key_name],
        )
        if not value:
            return False
        return bool(self._cf.CFNumberGetValue(value, number_type, destination))

    def _dictionary_string(self, dictionary: int, key_name: str) -> str:
        value = self._cf.CFDictionaryGetValue(
            dictionary,
            self._keys[key_name],
        )
        if not value:
            return ""
        length = self._cf.CFStringGetLength(value)
        buffer = ctypes.create_string_buffer((length + 1) * 4)
        if not self._cf.CFStringGetCString(
            value,
            buffer,
            len(buffer),
            self._UTF8,
        ):
            return ""
        return buffer.value.decode("utf-8", "replace")


_SYSTEM_WINDOW_OWNERS = frozenset(
    {
        "Control Center",
        "Dock",
        "Notification Center",
        "SystemUIServer",
        "Window Server",
        "WindowManager",
    }
)


class MacScreenWindowProvider:
    """Enumerate visible normal-layer windows on the cursor's display."""

    def __init__(self, api: _WindowEnumerationApi | None = None) -> None:
        self._api = api or _CoreGraphicsWindowApi()

    def screen_windows(
        self,
        device_pixel_ratio: float,
    ) -> tuple[ScreenWindow, ...]:
        del device_pixel_ratio
        display = self._api.target_display_bounds()
        if display is None:
            return ()
        display_left, display_top, display_width, display_height = display
        if display_width <= 0 or display_height <= 0:
            return ()
        own_process = os.getpid()
        result: list[ScreenWindow] = []
        for window in self._api.windows():
            if window.process_id == own_process:
                continue
            if window.layer != 0 or window.alpha <= 0:
                continue
            if window.owner_name in _SYSTEM_WINDOW_OWNERS:
                continue
            left = max(window.left - display_left, 0.0)
            top = max(window.top - display_top, 0.0)
            right = min(window.left - display_left + window.width, display_width)
            bottom = min(window.top - display_top + window.height, display_height)
            if right <= left or bottom <= top:
                continue
            local_left = round(left)
            local_top = round(top)
            local_right = round(right)
            local_bottom = round(bottom)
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
