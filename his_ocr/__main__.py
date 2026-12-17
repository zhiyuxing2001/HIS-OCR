"""Command-line entry point for the work-in-progress HIS-OCR application."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .diagnostics import run_self_check
from .modes import DEFAULT_MODE, MODE_DISPLAY_NAMES, RecognitionMode


def _make_console_output_unicode_safe() -> None:
    """Avoid crashing when the console encoding cannot represent Chinese text."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(errors="replace")
        except (AttributeError, OSError, ValueError):
            pass


def build_parser() -> argparse.ArgumentParser:
    mode_help = "；".join(
        f"{mode.value}={MODE_DISPLAY_NAMES[mode]}" for mode in RecognitionMode
    )
    parser = argparse.ArgumentParser(
        prog="python -m his_ocr",
        description="HIS-OCR 离线 OCR 助手",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"his-ocr {__version__}",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="检查本地依赖、模型、字体和资源清单，不访问网络",
    )
    parser.add_argument(
        "--ocr-file",
        metavar="IMAGE",
        help="开发预览用：识别一张本地图片并输出纯文本",
    )
    parser.add_argument(
        "--mode",
        choices=[mode.value for mode in RecognitionMode],
        default=DEFAULT_MODE.value,
        help=f"与 --ocr-file 配合使用；可选：{mode_help}",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    _make_console_output_unicode_safe()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.self_check:
        report = run_self_check()
        print(report.format())
        return 0 if report.ok else 1

    if args.ocr_file:
        return _recognize_image_file(Path(args.ocr_file), RecognitionMode(args.mode))

    return _launch_gui()


def _launch_gui() -> int:
    from .ui.app import run_gui

    return run_gui()


def _recognize_image_file(path: Path, mode: RecognitionMode) -> int:
    from .input.image_file import ImageFileError, load_image_file
    from .ocr import OcrEngine, OcrEngineError
    from .paths import AppPaths
    from .report import ReportConfigError, ReportTextBuilder, load_report_config

    paths = AppPaths.current()
    try:
        image = load_image_file(path)
        config = load_report_config(paths.config_dir)
        engine = OcrEngine.from_assets(paths)
        page = engine.recognize(image)
        result = ReportTextBuilder(config).build(page, mode, image=image)
    except (ImageFileError, OcrEngineError, ReportConfigError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 1

    for warning in result.warnings:
        print(f"警告: {warning.message}", file=sys.stderr)
    if result.text:
        print(result.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
