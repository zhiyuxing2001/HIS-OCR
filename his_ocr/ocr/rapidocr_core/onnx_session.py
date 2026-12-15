"""Minimal CPU-only ONNX Runtime session wrapper.

Only the CPU execution provider is used. Telemetry is disabled by the package
bootstrap before this module is imported.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import onnxruntime as ort


class OnnxSessionError(RuntimeError):
    """Raised when a local ONNX model cannot be loaded or used."""


class OnnxCpuSession:
    """A single-input ONNX Runtime session restricted to the CPU provider."""

    def __init__(self, model_path: Path, *, intra_op_threads: int = 2) -> None:
        model_path = Path(model_path)
        if not model_path.is_file():
            raise OnnxSessionError(f"ONNX model not found: {model_path}")

        options = ort.SessionOptions()
        options.intra_op_num_threads = max(1, intra_op_threads)
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        options.log_severity_level = 3

        try:
            session = ort.InferenceSession(
                str(model_path),
                sess_options=options,
                providers=["CPUExecutionProvider"],
            )
        except Exception as exc:
            raise OnnxSessionError(
                f"failed to load ONNX model {model_path.name}: {exc}"
            ) from exc

        providers = session.get_providers()
        if providers != ["CPUExecutionProvider"]:
            raise OnnxSessionError(
                f"ONNX model must run on CPU only; loaded providers: {providers}"
            )

        inputs = session.get_inputs()
        if len(inputs) != 1:
            raise OnnxSessionError(
                f"expected one model input, found {len(inputs)}: {model_path.name}"
            )

        self._session = session
        self._input_name = inputs[0].name
        self._output_names = [output.name for output in session.get_outputs()]
        self.metadata: dict[str, str] = dict(
            session.get_modelmeta().custom_metadata_map
        )

    def run(self, input_array: np.ndarray) -> np.ndarray:
        try:
            outputs = self._session.run(
                self._output_names,
                {self._input_name: input_array},
            )
        except Exception as exc:
            raise OnnxSessionError(f"ONNX Runtime inference failed: {exc}") from exc
        return outputs[0]

    def metadata_value(self, key: str) -> Any:
        return self.metadata.get(key)
