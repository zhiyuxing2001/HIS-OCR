from __future__ import annotations

import os
from pathlib import Path

import pytest

# Keep the test process safe even if a test imports onnxruntime directly before
# importing the application package.
os.environ["ORT_DISABLE_TELEMETRY"] = "1"
# UI tests must run headless on both macOS and Windows CI runners.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

PROJECT_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def project_root() -> Path:
    return PROJECT_ROOT
