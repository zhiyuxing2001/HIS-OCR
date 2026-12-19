from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from his_ocr.assets import AssetRepository
from his_ocr.modes import RecognitionMode
from his_ocr.ocr import OcrEngine, OcrEngineError
from his_ocr.paths import AppPaths
from his_ocr.report import ReportTextBuilder, load_report_config
from tests.support.synthetic import (
    exam_report_image,
    exam_report_inline_image,
    lab_report_grouped_image,
    lab_report_image,
    lab_report_two_column_image,
    medical_record_image,
    medical_record_inline_image,
)


@pytest.fixture(scope="module")
def engine(project_root: Path) -> OcrEngine:
    return OcrEngine.from_assets(AppPaths(project_root), intra_op_threads=1)


def test_engine_recognizes_synthetic_lab_report(engine: OcrEngine) -> None:
    page = engine.recognize(lab_report_image())

    texts = [line.text for line in page.lines]
    assert "WBC" in texts
    assert "12" in texts
    assert "结果" in texts
    assert page.width == 1000
    assert page.height == 520
    assert all(line.text.strip() for line in page.lines)


def test_engine_pipeline_produces_requested_lab_lines(
    engine: OcrEngine,
    project_root: Path,
) -> None:
    builder = ReportTextBuilder(load_report_config(project_root / "config"))
    page = engine.recognize(lab_report_image())

    result = builder.build(page, RecognitionMode.LAB_REPORT)

    assert result.text == ("WBC 12*10^8/L↑\nRBC 4.5*10^12/L\nPLT 210*10^9/L")
    assert result.warnings == ()


def test_engine_pipeline_with_table_image_uses_the_grid_path(
    engine: OcrEngine,
    project_root: Path,
) -> None:
    builder = ReportTextBuilder(load_report_config(project_root / "config"))
    image = lab_report_image()
    page = engine.recognize(image)

    result = builder.build(page, RecognitionMode.LAB_REPORT, image=image)

    assert result.text == ("WBC 12*10^8/L↑\nRBC 4.5*10^12/L\nPLT 210*10^9/L")
    assert result.warnings == ()


def test_exam_and_record_modes_work_through_ocr(
    engine: OcrEngine,
    project_root: Path,
) -> None:
    builder = ReportTextBuilder(load_report_config(project_root / "config"))

    exam_page = engine.recognize(exam_report_image())
    exam_result = builder.build(exam_page, RecognitionMode.EXAM_REPORT)
    assert "检查所见" in exam_result.text
    assert "\n\n诊断意见\n" in exam_result.text
    assert not exam_result.warnings

    record_page = engine.recognize(medical_record_image())
    record_result = builder.build(record_page, RecognitionMode.MEDICAL_RECORD)
    assert "主诉" in record_result.text
    assert "\n\n现病史\n" in record_result.text
    assert "\n\n初步诊断\n" in record_result.text
    assert not record_result.warnings


def test_m3_synthetic_examples_keep_headings_and_group_labels(
    engine: OcrEngine,
    project_root: Path,
) -> None:
    builder = ReportTextBuilder(load_report_config(project_root / "config"))

    exam_image = exam_report_inline_image()
    exam_result = builder.build(
        engine.recognize(exam_image),
        RecognitionMode.EXAM_REPORT,
        image=exam_image,
    )
    assert exam_result.text == (
        "检查报告\n\n检查所见：\n双肺纹理增多。\n\n"
        "诊断意见：\n双肺纹理增多，请结合临床。"
    )
    assert not exam_result.warnings

    record_image = medical_record_inline_image()
    record_result = builder.build(
        engine.recognize(record_image),
        RecognitionMode.MEDICAL_RECORD,
        image=record_image,
    )
    assert record_result.text == (
        "门诊病历\n\n主诉：\n咳嗽三天。\n\n现病史：\n"
        "患者三天前受凉后出现咳嗽。\n\n初步诊断：\n急性上呼吸道感染。"
    )
    assert not record_result.warnings

    lab_image = lab_report_grouped_image()
    lab_result = builder.build(
        engine.recognize(lab_image),
        RecognitionMode.LAB_REPORT,
        image=lab_image,
    )
    assert lab_result.text == (
        "血常规\nWBC 12*10^8/L↑\nRBC 4.5*10^12/L\n肝功能\nALT 32U/L"
    )
    assert not lab_result.warnings


def test_two_column_borderless_lab_sample_end_to_end(
    engine: OcrEngine,
    project_root: Path,
) -> None:
    builder = ReportTextBuilder(load_report_config(project_root / "config"))
    image = lab_report_two_column_image()

    result = builder.build(
        engine.recognize(image),
        RecognitionMode.LAB_REPORT,
        image=image,
    )

    assert result.text == (
        "*WBC 白细胞计数 7.77*10^9/L↑\n"
        "NEUT 中性粒细胞计数 3.33*10^9/L↑\n"
        "*RBC 红细胞 4.44*10^12/L\n"
        "*HGB 血红蛋白 111g/L\n"
        "*HCT 红细胞压积 33.30%\n"
        "MCV 红细胞平均体积 88.8fL\n"
        "*PLT 血小板 222*10^9/L\n"
        "ABO ABO血型正定型 A\n"
        "Rh Rh血型正定型 阳性(+)"
    )
    assert not result.warnings


def test_engine_requires_bundled_assets_without_fallback(tmp_path: Path) -> None:
    with pytest.raises(OcrEngineError):
        OcrEngine.from_assets(AppPaths(tmp_path))


def test_blank_image_produces_empty_page(engine: OcrEngine) -> None:
    blank = np.full((200, 300, 3), 255, dtype=np.uint8)

    page = engine.recognize(blank)

    assert page.is_empty
    assert page.lines == ()


def test_engine_rejects_invalid_input(engine: OcrEngine) -> None:
    with pytest.raises(OcrEngineError):
        engine.recognize("not an image")  # type: ignore[arg-type]
    with pytest.raises(OcrEngineError):
        engine.recognize(np.zeros((10, 10), dtype=np.float32))


def test_local_core_matches_upstream_rapidocr_on_upright_image(
    engine: OcrEngine,
    project_root: Path,
) -> None:
    pytest.importorskip("cv2")
    rapidocr = pytest.importorskip("rapidocr")

    repository = AssetRepository.load(AppPaths(project_root))
    det = repository.get("det_model")
    rec = repository.get("rec_model")
    assert det is not None
    assert rec is not None

    image = exam_report_image()
    our_page = engine.recognize(image)
    upstream = rapidocr.RapidOCR(
        params={
            "Det.model_path": str(det.path),
            "Rec.model_path": str(rec.path),
            "Global.use_cls": False,
        }
    )
    upstream_result = upstream(image)

    assert [line.text for line in our_page.lines] == list(upstream_result.txts)
    assert len(our_page.lines) == len(upstream_result.txts)
    for our_line, upstream_score in zip(
        our_page.lines, upstream_result.scores, strict=True
    ):
        assert our_line.confidence == pytest.approx(float(upstream_score), abs=1e-3)
