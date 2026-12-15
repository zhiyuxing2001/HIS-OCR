"""Process-wide startup safeguards.

This module deliberately imports nothing from the GUI or OCR stack. It must be
safe to import before ONNX Runtime initializes.
"""

from __future__ import annotations

import os

# ONNX Runtime's official builds may enable telemetry by default. The
# application is required to run fully offline, so force it off for the whole
# process before onnxruntime is imported or a session is created.
ORT_TELEMETRY_ENV = "ORT_DISABLE_TELEMETRY"


def configure_process_environment() -> None:
    """Apply environment settings that are not configurable by the user."""
    os.environ[ORT_TELEMETRY_ENV] = "1"
