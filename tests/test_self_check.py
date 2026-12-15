from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from his_ocr.diagnostics import run_self_check


def test_self_check_reports_success(project_root: Path) -> None:
    report = run_self_check(project_root)

    assert report.ok, [failure.name for failure in report.failures]
    assert "character 元数据" in report.format()


def test_cli_self_check_sets_telemetry_guard_before_runtime_import(
    project_root: Path,
) -> None:
    env = os.environ.copy()
    env.pop("ORT_DISABLE_TELEMETRY", None)

    result = subprocess.run(
        [sys.executable, "-m", "his_ocr", "--self-check"],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )

    combined_output = result.stdout + result.stderr
    assert result.returncode == 0, combined_output
    assert "[FAIL]" not in result.stdout
    assert "telemetry device ID" not in combined_output


def test_cli_self_check_survives_non_unicode_stdout(project_root: Path) -> None:
    env = os.environ.copy()
    env.pop("ORT_DISABLE_TELEMETRY", None)
    env["PYTHONIOENCODING"] = "cp1252"

    result = subprocess.run(
        [sys.executable, "-m", "his_ocr", "--self-check"],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        encoding="cp1252",
        timeout=120,
        check=False,
    )

    combined_output = result.stdout + result.stderr
    assert result.returncode == 0, combined_output
    assert "UnicodeEncodeError" not in combined_output
