from __future__ import annotations

import ast
import sys
from pathlib import Path

FORBIDDEN_TOP_LEVEL_MODULES = {
    "http",
    "rapidocr",
    "requests",
    "socket",
    "subprocess",
    "tqdm",
    "urllib",
    "winreg",
}
FORBIDDEN_IMPORTED_NAMES = {
    "QDesktopServices",
    "QFileDialog",
    "QFileIconProvider",
    "QFileSystemModel",
    "QProcess",
    "QSettings",
    "QStandardPaths",
    "QStorageInfo",
}
ALLOWED_THIRD_PARTY_MODULES = {
    "PySide6",
    "cv2",
    "numpy",
    "onnxruntime",
    "pyclipper",
    "shapely",
}


def _application_sources(project_root: Path) -> list[Path]:
    return sorted((project_root / "his_ocr").rglob("*.py"))


def test_application_code_has_no_network_or_upstream_ocr_imports(
    project_root: Path,
) -> None:
    violations: list[str] = []

    for path in _application_sources(project_root):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top_level = alias.name.split(".", 1)[0]
                    if top_level in FORBIDDEN_TOP_LEVEL_MODULES:
                        violations.append(f"{path.name}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom):
                top_level = (node.module or "").split(".", 1)[0]
                if top_level in FORBIDDEN_TOP_LEVEL_MODULES:
                    violations.append(f"{path.name}: from {node.module} import ...")
                for alias in node.names:
                    if alias.name in FORBIDDEN_IMPORTED_NAMES:
                        violations.append(f"{path.name}: {alias.name}")

    assert not violations, "\n".join(violations)


def test_application_imports_stay_within_stdlib_and_runtime_dependencies(
    project_root: Path,
) -> None:
    violations: list[str] = []

    for path in _application_sources(project_root):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                modules = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                modules = [node.module or ""]
            else:
                continue
            for module in modules:
                top_level = module.split(".", 1)[0]
                if not top_level:
                    continue
                if (
                    top_level == "his_ocr"
                    or top_level in sys.stdlib_module_names
                    or top_level in ALLOWED_THIRD_PARTY_MODULES
                ):
                    continue
                violations.append(f"{path.name}: {module}")

    assert not violations, "\n".join(violations)


def test_native_os_imports_are_confined_to_the_native_package(
    project_root: Path,
) -> None:
    native_root = project_root / "his_ocr" / "ui" / "native"
    violations: list[str] = []

    for path in _application_sources(project_root):
        try:
            path.relative_to(native_root)
            continue
        except ValueError:
            pass
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                if any(alias.name.split(".", 1)[0] == "ctypes" for alias in node.names):
                    violations.append(f"{path.name}: imports ctypes")
            elif (
                isinstance(node, ast.ImportFrom)
                and (node.module or "").split(".", 1)[0] == "ctypes"
            ):
                violations.append(f"{path.name}: imports ctypes")

    assert not violations, "\n".join(violations)


def test_application_core_has_no_qt_ui_dependency(project_root: Path) -> None:
    """OCR and report builders must remain usable without Qt."""
    violations: list[str] = []
    for directory in ("ocr", "report"):
        for path in (project_root / "his_ocr" / directory).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    if any(alias.name.startswith("PySide6") for alias in node.names):
                        violations.append(f"{path.name}: imports PySide6")
                elif isinstance(node, ast.ImportFrom) and (
                    node.module or ""
                ).startswith("PySide6"):
                    violations.append(f"{path.name}: imports PySide6")
    assert not violations, "\n".join(violations)
