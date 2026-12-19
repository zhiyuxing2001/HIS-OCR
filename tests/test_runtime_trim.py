from __future__ import annotations

from pathlib import Path

from scripts.runtime_trim import trim_site_packages


def _touch(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")


def test_runtime_trim_keeps_the_qt_allowlist_and_removes_optional_content(
    tmp_path: Path,
) -> None:
    site_packages = tmp_path
    pyside = site_packages / "PySide6"
    for name in (
        "__init__.py",
        "QtCore.pyd",
        "QtGui.pyd",
        "QtWidgets.pyd",
        "Qt6Core.dll",
        "Qt6Gui.dll",
        "Qt6Widgets.dll",
        "pyside6.abi3.dll",
        "msvcp140.dll",
        "vcruntime140_1.dll",
    ):
        _touch(pyside / name)
    for name in (
        "QtQuick.pyd",
        "Qt6Quick.dll",
        "opengl32sw.dll",
        "QtOpenGL.pyd",
    ):
        _touch(pyside / name)
    for name in ("qwindows.dll", "qoffscreen.dll", "qdirect2d.dll"):
        _touch(pyside / "plugins" / "platforms" / name)
    _touch(pyside / "plugins" / "styles" / "qmodernwindowsstyle.dll")
    _touch(pyside / "plugins" / "imageformats" / "qjpeg.dll")
    _touch(pyside / "translations" / "qt_zh_CN.qm")
    _touch(pyside / "translations" / "qt_ja.qm")
    _touch(pyside / "resources" / "icudtl.dat")

    _touch(site_packages / "onnxruntime" / "capi" / "onnxruntime.dll")
    _touch(site_packages / "onnxruntime" / "tools" / "tool.py")
    _touch(site_packages / "shiboken6" / "shiboken6.abi3.dll")
    _touch(site_packages / "PIL" / "_imaging.cp313-win_amd64.pyd")
    _touch(site_packages / "PIL" / "_webp.cp313-win_amd64.pyd")
    _touch(site_packages / "PIL" / "_avif.cp313-win_amd64.pyd")
    _touch(site_packages / "PIL" / "_imagingft.cp313-win_amd64.pyd")
    _touch(site_packages / "PIL" / "_avif.pyi")
    _touch(site_packages / "PIL" / "Image.py")
    _touch(
        site_packages / "pyside6_essentials-6.12.1.dist-info" / "sboms" / "x.spdx.json"
    )
    _touch(site_packages / "pyside6_essentials-6.12.1.dist-info" / "METADATA")

    trim_site_packages(site_packages)

    assert (pyside / "QtCore.pyd").is_file()
    assert (pyside / "Qt6Gui.dll").is_file()
    assert (pyside / "plugins" / "platforms" / "qwindows.dll").is_file()
    assert (pyside / "plugins" / "styles" / "qmodernwindowsstyle.dll").is_file()
    assert (pyside / "translations" / "qt_zh_CN.qm").is_file()
    assert not (pyside / "QtQuick.pyd").exists()
    assert not (pyside / "opengl32sw.dll").exists()
    assert not (pyside / "plugins" / "imageformats").exists()
    assert not (pyside / "translations" / "qt_ja.qm").exists()
    assert not (pyside / "resources").exists()
    assert (site_packages / "onnxruntime" / "capi" / "onnxruntime.dll").is_file()
    assert not (site_packages / "onnxruntime" / "tools").exists()
    assert (site_packages / "shiboken6" / "shiboken6.abi3.dll").is_file()
    assert (site_packages / "PIL" / "_imaging.cp313-win_amd64.pyd").is_file()
    assert (site_packages / "PIL" / "_webp.cp313-win_amd64.pyd").is_file()
    assert (site_packages / "PIL" / "Image.py").is_file()
    assert not (site_packages / "PIL" / "_avif.cp313-win_amd64.pyd").exists()
    assert not (site_packages / "PIL" / "_imagingft.cp313-win_amd64.pyd").exists()
    assert not (site_packages / "PIL" / "_avif.pyi").exists()
    assert not (
        site_packages / "pyside6_essentials-6.12.1.dist-info" / "sboms"
    ).exists()
    assert (
        site_packages / "pyside6_essentials-6.12.1.dist-info" / "METADATA"
    ).is_file()
