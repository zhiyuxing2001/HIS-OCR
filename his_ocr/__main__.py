"""Command-line entry point for the work-in-progress HIS-OCR application."""

from __future__ import annotations

import argparse
from collections.abc import Sequence

from . import __version__
from .diagnostics import run_self_check


def build_parser() -> argparse.ArgumentParser:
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
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.self_check:
        report = run_self_check()
        print(report.format())
        return 0 if report.ok else 1

    parser.print_help()
    print()
    print("当前阶段只提供 --self-check；界面将在后续阶段加入。")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
