from __future__ import annotations

from his_ocr.report.normalize import format_visual_rows, normalize_text
from his_ocr.report.section_text import format_sectioned
from tests.support.lines import make_line, make_page


def test_normalize_text_removes_only_cjk_spacing() -> None:
    assert (
        normalize_text("检 查 所 见 ： 双 肺 纹 理 增 多 。")
        == "检查所见：双肺纹理增多。"
    )
    assert normalize_text("WBC 12 *10^8/L") == "WBC 12 *10^8/L"
    assert normalize_text("CT 检 查") == "CT 检查"


def test_same_row_fragments_are_joined_with_contextual_spacing() -> None:
    page = make_page(
        [
            make_line("检查", 20, 20, width=40),
            make_line("所见", 61, 20, width=40),
            make_line("WBC", 20, 80, width=40),
            make_line("12", 70, 80, width=20),
            make_line("左", 20, 140, width=20),
            make_line("右", 300, 140, width=20),
        ]
    )

    assert format_visual_rows(page.lines) == "检查所见\nWBC 12\n左 右"


def test_section_heading_with_inline_content_is_split() -> None:
    page = make_page(
        [
            make_line("检查报告", 20, 10, width=120),
            make_line("检 查 所 见：双肺纹理增多。", 20, 70, width=320),
            make_line("诊断意见：", 20, 150, width=100),
        ]
    )

    text, found = format_sectioned(page.lines, ("检查所见", "诊断意见"))

    assert found
    assert text == ("检查报告\n\n检查所见：\n双肺纹理增多。\n\n诊断意见：")


def test_inline_heading_without_a_colon_stays_inline() -> None:
    page = make_page([make_line("诊断意见 双肺纹理增多。", 20, 20, width=300)])

    text, found = format_sectioned(page.lines, ("诊断意见",))

    assert found
    assert text == "诊断意见 双肺纹理增多。"


def test_inline_heading_requires_content_after_the_colon() -> None:
    page = make_page([make_line("诊断意见：", 20, 20, width=100)])

    text, found = format_sectioned(page.lines, ("诊断意见",))

    assert found
    assert text == "诊断意见："


def test_normalization_preserves_every_non_whitespace_character() -> None:
    source = "检 查 所 见：双 肺 纹 理 增 多。WBC 12 *10^8/L"

    normalized = normalize_text(source)

    assert "".join(normalized.split()) == "".join(source.split())
