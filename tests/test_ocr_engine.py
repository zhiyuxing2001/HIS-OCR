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
    lab_report_image,
    medical_record_image,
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
