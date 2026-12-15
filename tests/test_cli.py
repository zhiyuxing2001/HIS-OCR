from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from his_ocr.__main__ import main
from tests.support.synthetic import lab_report_image


def _save_lab_image(path: Path) -> None:
    bgr = lab_report_image()
    rgb = np.ascontiguousarray(bgr[:, :, ::-1])
    Image.fromarray(rgb).save(path, format="PNG")


def test_development_cli_recognizes_local_image(
    tmp_path: Path,
    capsys,
) -> None:
    image_path = tmp_path / "laboratory.png"
    _save_lab_image(image_path)

    exit_code = main(["--ocr-file", str(image_path), "--mode", "lab_report"])

    captured = capsys.readouterr()
    assert exit_code == 0
    assert captured.err == ""
    assert captured.out == ("WBC 12*10^8/L↑\nRBC 4.5*10^12/L\nPLT 210*10^9/L\n")


def test_development_cli_reports_missing_file(
    tmp_path: Path,
    capsys,
) -> None:
    exit_code = main(["--ocr-file", str(tmp_path / "missing.png")])

    captured = capsys.readouterr()
    assert exit_code == 1
    assert captured.out == ""
    assert "错误:" in captured.err


def test_no_argument_invocation_launches_gui(monkeypatch) -> None:
    calls: list[bool] = []

    def fake_launch() -> int:
        calls.append(True)
        return 0

    monkeypatch.setattr("his_ocr.__main__._launch_gui", fake_launch)

    assert main([]) == 0
    assert calls == [True]
