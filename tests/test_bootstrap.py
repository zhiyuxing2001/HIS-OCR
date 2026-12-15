from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

from his_ocr.bootstrap import ORT_TELEMETRY_ENV, configure_process_environment


def test_configure_overrides_existing_value(monkeypatch) -> None:
    monkeypatch.setenv(ORT_TELEMETRY_ENV, "0")

    configure_process_environment()

    assert os.environ[ORT_TELEMETRY_ENV] == "1"


def test_package_import_sets_guard(project_root: Path) -> None:
    env = os.environ.copy()
    env.pop(ORT_TELEMETRY_ENV, None)

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import os; import his_ocr; "
                "print(os.environ.get('ORT_DISABLE_TELEMETRY'))"
            ),
        ],
        cwd=project_root,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == "1"
