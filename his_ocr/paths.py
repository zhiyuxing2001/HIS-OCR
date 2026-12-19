"""Filesystem layout for the portable application folder."""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Self


def resolve_app_root() -> Path:
    """Return the folder that plays the role of the portable application root.

    In a frozen build this is the directory containing ``HIS-OCR.exe``. A
    PyStand package uses the launcher-provided home because PyStand does not
    set ``sys.frozen`` and its ``sys.executable`` is the native launcher.
    During development it is the repository root, so the source tree mirrors
    the portable layout without writing to the user's home directory.
    """
    pystand_home = getattr(sys, "PYSTAND_HOME", None)
    if pystand_home:
        return Path(pystand_home).resolve()
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


@dataclass(frozen=True, slots=True)
class AppPaths:
    """Resolved, read-only view of the application's folder structure."""

    root: Path

    @classmethod
    def current(cls) -> Self:
        return cls(root=resolve_app_root())

    @property
    def assets_dir(self) -> Path:
        return self.root / "assets"

    @property
    def manifest_path(self) -> Path:
        return self.assets_dir / "manifest.ini"

    @property
    def fonts_dir(self) -> Path:
        return self.assets_dir / "fonts"

    @property
    def models_dir(self) -> Path:
        return self.root / "models"

    @property
    def config_dir(self) -> Path:
        return self.root / "config"

    @property
    def licenses_dir(self) -> Path:
        return self.root / "licenses"

    @property
    def data_dir(self) -> Path:
        return self.root / "data"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    @property
    def tmp_dir(self) -> Path:
        return self.data_dir / "tmp"

    @property
    def settings_path(self) -> Path:
        return self.data_dir / "settings.ini"
