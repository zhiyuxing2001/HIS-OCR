"""Platform capability interfaces; no native calls live in this module."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol


class LocalFileSystemPolicy(Protocol):
    def local_roots(self) -> tuple[Path, ...]: ...

    def is_local(self, path: Path) -> bool: ...

    def default_directory(self) -> Path: ...


class ScreenPermissionProvider(Protocol):
    def is_granted(self) -> bool: ...

    def request_access(self) -> bool: ...

    def denied_message(self) -> str: ...
