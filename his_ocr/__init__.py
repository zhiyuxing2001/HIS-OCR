"""Offline OCR assistant for hospital HIS reports (work in progress)."""

from __future__ import annotations

from .bootstrap import configure_process_environment

__version__ = "0.1.0"

# This side effect must happen before any submodule imports onnxruntime.
configure_process_environment()

__all__ = ["__version__"]
