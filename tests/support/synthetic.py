"""Generate synthetic report screenshots for tests.

These images contain only synthetic labels and values. They are rendered with
the same bundled font as the application so they do not depend on host fonts.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

PROJECT_ROOT = Path(__file__).resolve().parents[2]
FONT_PATH = PROJECT_ROOT / "assets" / "fonts" / "NotoSansSC-Regular.otf"


@lru_cache(maxsize=16)
def _font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONT_PATH), size)


def pil_to_bgr(image: Image.Image) -> np.ndarray:
    """Convert a Pillow RGB image to an OpenCV-style BGR uint8 array."""
    rgb = np.asarray(image.convert("RGB"), dtype=np.uint8)
    return np.ascontiguousarray(rgb[:, :, ::-1])


def lab_report_image() -> np.ndarray:
    """A simple three-row laboratory table with a printed arrow."""
    image = Image.new("RGB", (1000, 520), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 20), "检验报告单", font=_font(30), fill="black")

    headers = ["项目", "结果", "单位", "参考区间", "提示"]
    xs = [30, 300, 500, 690, 870]
    for x, text in zip(xs, headers, strict=True):
        draw.text((x, 100), text, font=_font(26), fill="black")

    rows = [
        ("WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
        ("RBC", "4.5", "*10^12/L", "3.5-5.5", ""),
        ("PLT", "210", "*10^9/L", "100-300", ""),
    ]
    for row_index, row in enumerate(rows):
        y = 160 + row_index * 60
        for x, text in zip(xs, row, strict=True):
            draw.text((x, y), text, font=_font(26), fill="black")

    for x in [20, 290, 490, 680, 860, 980]:
        draw.line((x, 90, x, 390), fill=(180, 180, 180), width=1)
    for y in [90, 150, 210, 270, 330, 390]:
        draw.line((20, y, 980, y), fill=(180, 180, 180), width=1)

    return pil_to_bgr(image)


def exam_report_image() -> np.ndarray:
    """A narrative examination report with two recognizable section headings."""
    image = Image.new("RGB", (1000, 600), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 20), "检查报告", font=_font(30), fill="black")

    draw.text((30, 100), "检查所见", font=_font(30), fill="black")
    draw.text(
        (30, 155),
        "肝脏形态大小正常，实质回声均匀，未见明显异常回声。",
        font=_font(26),
        fill="black",
    )
    draw.text(
        (30, 205),
        "胆囊大小正常，腔内未见明显异常。",
        font=_font(26),
        fill="black",
    )
    draw.text((30, 285), "诊断意见", font=_font(30), fill="black")
    draw.text(
        (30, 340),
        "肝胆超声未见明显异常。",
        font=_font(26),
        fill="black",
    )
    return pil_to_bgr(image)


def exam_report_inline_image() -> np.ndarray:
    """An examination report whose headings share a line with their content."""
    image = Image.new("RGB", (1000, 420), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 20), "检查报告", font=_font(30), fill="black")
    draw.text(
        (30, 100),
        "检查所见：双肺纹理增多。",
        font=_font(28),
        fill="black",
    )
    draw.text(
        (30, 180),
        "诊断意见：双肺纹理增多，请结合临床。",
        font=_font(28),
        fill="black",
    )
    return pil_to_bgr(image)


def medical_record_image() -> np.ndarray:
    """A synthetic outpatient record with recognizable section headings."""
    image = Image.new("RGB", (1000, 620), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 20), "门诊病历", font=_font(30), fill="black")

    draw.text((30, 100), "主诉", font=_font(30), fill="black")
    draw.text((30, 155), "咳嗽三天。", font=_font(26), fill="black")
    draw.text((30, 225), "现病史", font=_font(30), fill="black")
    draw.text(
        (30, 280),
        "患者三天前受凉后出现咳嗽，无明显发热。",
        font=_font(26),
        fill="black",
    )
    draw.text((30, 350), "初步诊断", font=_font(30), fill="black")
    draw.text((30, 405), "急性上呼吸道感染。", font=_font(26), fill="black")
    return pil_to_bgr(image)


def medical_record_inline_image() -> np.ndarray:
    """An outpatient record with inline colon-separated headings."""
    image = Image.new("RGB", (1000, 430), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 20), "门诊病历", font=_font(30), fill="black")
    draw.text((30, 100), "主诉：咳嗽三天。", font=_font(28), fill="black")
    draw.text(
        (30, 170),
        "现病史：患者三天前受凉后出现咳嗽。",
        font=_font(28),
        fill="black",
    )
    draw.text(
        (30, 240),
        "初步诊断：急性上呼吸道感染。",
        font=_font(28),
        fill="black",
    )
    return pil_to_bgr(image)


def lab_report_grouped_image() -> np.ndarray:
    """A laboratory report with printed group headings and compact rows."""
    image = Image.new("RGB", (1000, 560), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 20), "检验报告单", font=_font(30), fill="black")
    headers = ["项目", "结果", "单位", "参考区间", "提示"]
    xs = [30, 300, 500, 690, 870]
    for x, text in zip(xs, headers, strict=True):
        draw.text((x, 100), text, font=_font(26), fill="black")
    draw.text((30, 160), "血常规", font=_font(28), fill="black")
    rows = [
        (210, "WBC", "12", "*10^8/L", "4.0-10.0", "↑"),
        (270, "RBC", "4.5", "*10^12/L", "3.5-5.5", ""),
    ]
    for y, name, value, unit, reference, flag in rows:
        for x, text in zip(xs, (name, value, unit, reference, flag), strict=True):
            if text:
                draw.text((x, y), text, font=_font(26), fill="black")
    draw.text((30, 350), "肝功能", font=_font(28), fill="black")
    for x, text in zip(
        xs,
        ("ALT", "32", "U/L", "9-50", ""),
        strict=True,
    ):
        if text:
            draw.text((x, 410), text, font=_font(26), fill="black")
    return pil_to_bgr(image)


def simple_text_image() -> np.ndarray:
    """A short general-purpose text sample."""
    image = Image.new("RGB", (900, 360), "white")
    draw = ImageDraw.Draw(image)
    draw.text((30, 30), "通用识别示例", font=_font(30), fill="black")
    draw.text((30, 100), "第一行文本", font=_font(26), fill="black")
    draw.text((30, 160), "第二行文本", font=_font(26), fill="black")
    draw.text((30, 220), "Third line 123", font=_font(26), fill="black")
    return pil_to_bgr(image)
