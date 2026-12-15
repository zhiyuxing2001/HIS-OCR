from __future__ import annotations

from his_ocr.paths import AppPaths
from his_ocr.ui.app import apply_bundled_font


def test_bundled_ui_font_loads(qapp, project_root) -> None:
    original_font = qapp.font()
    try:
        warning = apply_bundled_font(qapp, AppPaths(project_root))
        assert warning is None
        assert qapp.font().family() == "Noto Sans SC"
    finally:
        qapp.setFont(original_font)
