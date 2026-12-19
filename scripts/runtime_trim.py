"""Conservative size trimming for staged Windows runtime directories."""

from __future__ import annotations

import shutil
from pathlib import Path

# PySide6-Essentials contains modules and tools for the whole Qt stack. The
# desktop preview only imports these three bindings; the DLLs are their
# link-time dependencies from the PySide6 6.12.1 Windows wheel.
_PYSIDE_KEEP_FILES = frozenset(
    {
        "__init__.py",
        "_config.py",
        "_git_pyside_version.py",
        "pyside6.abi3.dll",
        "QtCore.pyd",
        "QtGui.pyd",
        "QtWidgets.pyd",
        "Qt6Core.dll",
        "Qt6Gui.dll",
        "Qt6Widgets.dll",
    }
)
_PYSIDE_KEEP_PREFIXES = (
    "msvcp140",
    "vcruntime140",
    "concrt140",
    "vcamp140",
    "vccorlib140",
    "vcomp140",
)
_PYSIDE_PLATFORM_PLUGINS = frozenset({"qwindows.dll", "qoffscreen.dll"})
_PILLOW_OPTIONAL_MODULES = frozenset(
    {
        "_avif",
        "_imagingcms",
        "_imagingft",
        "_imagingmath",
        "_imagingmorph",
        "_imagingtk",
    }
)


def _remove(path: Path) -> None:
    if path.is_dir():
        shutil.rmtree(path)
    elif path.exists():
        path.unlink()


def _prune_plugins(plugins: Path) -> None:
    for plugin in list(plugins.iterdir()):
        if plugin.name == "platforms":
            for dynamic_platform in list(plugin.iterdir()):
                if dynamic_platform.name not in _PYSIDE_PLATFORM_PLUGINS:
                    _remove(dynamic_platform)
        elif plugin.name == "styles":
            continue
        else:
            _remove(plugin)


def _prune_pyside6(site_packages: Path) -> None:
    pyside = site_packages / "PySide6"
    for child in list(pyside.iterdir()):
        if child.is_dir():
            if child.name == "plugins":
                _prune_plugins(child)
            elif child.name == "translations":
                for translation in list(child.iterdir()):
                    if not translation.name.endswith("_zh_CN.qm"):
                        _remove(translation)
            else:
                _remove(child)
            continue
        if child.name in _PYSIDE_KEEP_FILES or child.suffix == ".py":
            continue
        if child.name.startswith(_PYSIDE_KEEP_PREFIXES):
            continue
        _remove(child)


def _prune_onnxruntime(site_packages: Path) -> None:
    onnx_dir = site_packages / "onnxruntime"
    for name in ("backend", "datasets", "quantization", "tools", "transformers"):
        _remove(onnx_dir / name)


def _prune_pillow(site_packages: Path) -> None:
    pillow_dir = site_packages / "PIL"
    if not pillow_dir.is_dir():
        return
    for child in list(pillow_dir.iterdir()):
        if child.name.split(".", 1)[0] in _PILLOW_OPTIONAL_MODULES:
            _remove(child)


def _prune_metadata(site_packages: Path) -> None:
    for sbom in site_packages.glob("*.dist-info/sboms"):
        _remove(sbom)


def trim_site_packages(site_packages: Path) -> None:
    """Remove modules and assets that are not used by the desktop preview."""

    _prune_pyside6(site_packages)
    _prune_onnxruntime(site_packages)
    _prune_pillow(site_packages)
    _prune_metadata(site_packages)
