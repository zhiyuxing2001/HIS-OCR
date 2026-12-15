"""Reusable synthetic OCR pages for UI tests."""

from __future__ import annotations

import numpy as np

from his_ocr.ocr.types import OcrPage
from tests.support.lines import make_line, make_page


def sample_image(width: int = 80, height: int = 40) -> np.ndarray:
    return np.full((height, width, 3), 250, dtype=np.uint8)


def lab_page() -> OcrPage:
    header_top = 100
    lines = [
        make_line("检验报告单", 20, 20, width=140, height=36),
        make_line("项目", 20, header_top, width=60),
        make_line("结果", 300, header_top, width=60),
        make_line("单位", 500, header_top, width=60),
        make_line("参考区间", 690, header_top, width=120),
        make_line("提示", 870, header_top, width=60),
        make_line("WBC", 20, 160, width=80),
        make_line("12", 300, 160, width=60),
        make_line("*10^8/L", 500, 160, width=120),
        make_line("4.0-10.0", 690, 160, width=120),
        make_line("↑", 870, 160, width=30),
        make_line("RBC", 20, 220, width=80),
        make_line("4.5", 300, 220, width=60),
        make_line("*10^12/L", 500, 220, width=120),
        make_line("3.5-5.5", 690, 220, width=120),
    ]
    return make_page(lines)


def simple_page(text: str = "普通文本") -> OcrPage:
    return make_page([make_line(text, 20, 20, width=160)])
