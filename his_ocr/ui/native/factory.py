"""Select native adapters for the current platform."""

from __future__ import annotations

import sys

from .base import (
    LocalFileSystemPolicy,
    ScreenPermissionProvider,
    ScreenWindowProvider,
)


def create_local_filesystem_policy() -> LocalFileSystemPolicy:
    if sys.platform == "win32":
        from .windows import WindowsLocalFileSystem

        return WindowsLocalFileSystem()
    if sys.platform == "darwin":
        from .macos import MacLocalFileSystem

        return MacLocalFileSystem()
    raise RuntimeError("HIS-OCR only supports Windows and macOS.")


def create_screen_permission_provider() -> ScreenPermissionProvider:
    if sys.platform == "win32":
        from .windows import WindowsScreenPermission

        return WindowsScreenPermission()
    if sys.platform == "darwin":
        from .macos import MacScreenPermission

        return MacScreenPermission()
    raise RuntimeError("HIS-OCR only supports Windows and macOS.")


def create_screen_window_provider() -> ScreenWindowProvider:
    if sys.platform == "win32":
        from .windows import WindowsScreenWindowProvider

        return WindowsScreenWindowProvider()
    if sys.platform == "darwin":
        from .macos import MacScreenWindowProvider

        return MacScreenWindowProvider()
    raise RuntimeError("HIS-OCR only supports Windows and macOS.")
