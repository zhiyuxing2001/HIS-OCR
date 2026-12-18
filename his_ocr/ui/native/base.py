"""Platform capability interfaces; no native calls live in this module."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

MIN_SCREEN_WINDOW_WIDTH = 80
MIN_SCREEN_WINDOW_HEIGHT = 60


class LocalFileSystemPolicy(Protocol):
    def local_roots(self) -> tuple[Path, ...]: ...

    def is_local(self, path: Path) -> bool: ...

    def default_directory(self) -> Path: ...


class ScreenPermissionProvider(Protocol):
    def is_granted(self) -> bool: ...

    def request_access(self) -> bool: ...

    def denied_message(self) -> str: ...


@dataclass(frozen=True, slots=True)
class ScreenWindow:
    """A top-level window rectangle local to the target screen."""

    left: int
    top: int
    width: int
    height: int


class ScreenWindowProvider(Protocol):
    """Return selectable windows ordered from front to back.

    Coordinates are logical, screen-local pixels, matching the screenshot
    overlay. The provider targets the display containing the pointer, which is
    also the display selected by the screenshot flow.
    """

    def screen_windows(self, device_pixel_ratio: float) -> tuple[ScreenWindow, ...]: ...
