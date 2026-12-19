from __future__ import annotations

import sys
from pathlib import Path

from his_ocr.paths import AppPaths, resolve_app_root


def test_development_root_is_project_root(project_root: Path) -> None:
    assert resolve_app_root() == project_root
    assert AppPaths.current().root == project_root


def test_portable_paths_are_under_root(project_root: Path) -> None:
    paths = AppPaths(root=project_root)

    assert paths.models_dir == project_root / "models"
    assert paths.manifest_path == project_root / "assets" / "manifest.ini"
    assert paths.fonts_dir == project_root / "assets" / "fonts"
    assert paths.licenses_dir == project_root / "licenses"
    assert paths.data_dir == project_root / "data"
    assert paths.settings_path == project_root / "data" / "settings.ini"


def test_pystand_root_uses_launcher_home(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "PYSTAND_HOME", str(tmp_path), raising=False)
    monkeypatch.delattr(sys, "frozen", raising=False)

    assert resolve_app_root() == tmp_path.resolve()


def test_pystand_home_keeps_precedence_when_frozen_is_true(
    monkeypatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "PYSTAND_HOME", str(tmp_path), raising=False)
    monkeypatch.setattr(sys, "frozen", True, raising=False)

    assert resolve_app_root() == tmp_path.resolve()
