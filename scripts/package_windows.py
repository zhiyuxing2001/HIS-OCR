"""Build and stage the portable Windows test package.

Run this from a Windows checkout with the build and development dependency
groups installed:

    uv sync --frozen --all-groups
    uv run --frozen --all-groups python scripts/package_windows.py

The resulting folder is ``dist/HIS-OCR/``. Runtime resources live next to the
executable, matching ``AppPaths`` for a frozen application.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from runtime_trim import trim_site_packages

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
OUTPUT = DIST / "HIS-OCR"
WORK = ROOT / "build" / "windows"
APP_NAME = "HIS-OCR"
RUNTIME_DISTRIBUTIONS = (
    "PySide6-Essentials",
    "onnxruntime",
    "numpy",
    "Pillow",
    "pyclipper",
)


def _commit_id() -> str:
    commit = os.environ.get("GITHUB_SHA", "")
    if commit:
        return commit[:12]
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            text=True,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _clean() -> None:
    for path in (WORK, OUTPUT):
        if path.exists():
            shutil.rmtree(path)


def _build() -> None:
    if sys.platform != "win32":
        raise SystemExit("The Windows package must be built on Windows.")
    WORK.mkdir(parents=True, exist_ok=True)
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--windowed",
        "--noupx",
        "--name",
        APP_NAME,
        "--contents-directory",
        "_internal",
        "--paths",
        str(ROOT),
        "--collect-submodules",
        "his_ocr",
        "--distpath",
        str(DIST),
        "--workpath",
        str(WORK),
        "--specpath",
        str(WORK),
    ]
    for distribution in RUNTIME_DISTRIBUTIONS:
        command.extend(["--copy-metadata", distribution])
    command.append(str(ROOT / "scripts" / "package_entry.py"))
    subprocess.run(command, cwd=ROOT, check=True)
    trim_site_packages(OUTPUT / "_internal")


def _write_samples(directory: Path) -> None:
    import numpy as np
    from PIL import Image

    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from tests.support.synthetic import (
        exam_report_image,
        exam_report_inline_image,
        lab_report_grouped_image,
        lab_report_image,
        lab_report_two_column_image,
        medical_record_image,
        medical_record_inline_image,
        simple_text_image,
    )

    samples = {
        "general.png": simple_text_image,
        "exam_report.png": exam_report_image,
        "exam_report_inline.png": exam_report_inline_image,
        "lab_report.png": lab_report_image,
        "lab_report_grouped.png": lab_report_grouped_image,
        "lab_report_two_column.png": lab_report_two_column_image,
        "medical_record.png": medical_record_image,
        "medical_record_inline.png": medical_record_inline_image,
    }
    directory.mkdir(parents=True, exist_ok=True)
    for name, make_image in samples.items():
        bgr = make_image()
        rgb = np.ascontiguousarray(bgr[:, :, ::-1])
        Image.fromarray(rgb).save(directory / name, format="PNG")


def _write_usage(
    path: Path,
    version_text: str,
    commit: str,
    *,
    runtime_layout: str = "_internal、assets、models、config、licenses",
) -> None:
    text = f"""HIS-OCR Windows 测试包

版本：{version_text}
构建提交：{commit}

【使用方法】
1. 把整个文件夹复制到 Windows 电脑的本地目录，不要只复制 HIS-OCR.exe。
2. 双击 HIS-OCR.exe。不需要安装、管理员权限或网络连接；程序不显示 Windows 任务栏按钮。
3. 窗口默认收起在主屏幕右侧的 OCR 标签；单击展开，拖动标签可调整贴边位置和边缘，鼠标移开后自动收起。
4. 展开后右上角 × 只收起回浮窗；右键 OCR 标签并选择“退出”可退出程序。
5. 右键 OCR 标签选择“设置”，可独立勾选识别后“显示窗口”和“自动复制到剪贴板”，并调整“识别质量”中的警告保护和页面颜色、界面圆角、自动收起、完成提示音。取消“显示窗口”后，识别完成时会自动收起窗口；自动复制失败时会打开窗口提示错误。默认在存在识别提示时暂停自动复制并展开窗口供核对。设置保存在 data/settings.ini，重启后继续生效。
6. 使用“上传”选择 samples 目录里的合成图片测试；使用“截图”后点击“开始识别”（或按 Ctrl+Alt+Shift+O）进入截图，鼠标悬停在窗口上会自动吸附整窗，单击确认；也可拖动自由框选，Esc 或右键取消。
7. samples 中的 exam_report_inline.png、medical_record_inline.png、lab_report_grouped.png 可用于检查行内标题拆分和检验分组标题保留；lab_report_two_column.png 可用于检查无框双列检验表。

【测试数据】
samples/ 内只有合成图片，可直接用于测试。
请不要输入真实患者数据；更多样本请使用合成图片或已批准的脱敏样本。

【已知情况】
- 这是测试构建，不是最终 Windows 10 发布版本，尚未完成 Windows 10 人工验收。
- 可执行文件未签名，Windows SmartScreen 可能显示提示。
- 程序不会出现在 Windows 任务栏；截图选择遮罩也不会创建任务栏按钮。
- 设置保存在 data/settings.ini；不保存历史、截图或识别结果，关闭后结果会丢失。
- 窗口吸附只识别普通顶层窗口，不包含桌面、任务栏或本程序自身窗口；没有检测到窗口时仍可拖动框选。
- 检验报告保留已配置的分组标题，不输出表头、参考区间和序号列；支持左右并排的无框检验表和“项目+中文名称”双列。无法可靠解析的行会保留原文并提示。
- 请保留 HIS-OCR.exe、{runtime_layout} 的相对位置。
- 目标平台为 Windows 10 x64；构建环境为 GitHub Actions windows-latest。

【反馈】
记录 Windows 版本、屏幕缩放、操作步骤、实际现象和错误提示；不要附带真实患者数据。
"""
    path.write_text(text, encoding="utf-8-sig")


def _write_build_info(path: Path, version_text: str, commit: str) -> None:
    built_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    try:
        pyinstaller_version = version("pyinstaller")
    except PackageNotFoundError:
        pyinstaller_version = "unknown"
    lines = [
        "HIS-OCR Windows test build",
        f"Version: {version_text}",
        f"Commit: {commit}",
        f"Built at: {built_at}",
        f"Python: {sys.version.split()[0]}",
        f"PyInstaller: {pyinstaller_version}",
        "Runtime: Pillow for image decoding and NumPy image operations (no OpenCV)",
        "Trimmed: unused PySide6 modules/plugins, Pillow optional codecs, onnxruntime extras",
        "Target: Windows 10 x64 test package (manual acceptance pending)",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _stage(version_text: str, commit: str) -> None:
    if not (OUTPUT / f"{APP_NAME}.exe").is_file():
        raise SystemExit(f"PyInstaller did not create {OUTPUT / (APP_NAME + '.exe')}")

    for name in ("assets", "models", "config", "licenses"):
        target = OUTPUT / name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(ROOT / name, target)

    docs_dir = OUTPUT / "docs"
    docs_dir.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "docs" / "windows-smoke.md", docs_dir / "windows-smoke.md")
    _write_samples(OUTPUT / "samples")
    _write_usage(OUTPUT / "使用说明.txt", version_text, commit)
    _write_build_info(OUTPUT / "BUILD-INFO.txt", version_text, commit)


def main() -> int:
    if sys.platform != "win32":
        print("Windows packaging must run on Windows.", file=sys.stderr)
        return 1
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from his_ocr import __version__

    _clean()
    _build()
    _stage(__version__, _commit_id())
    print(f"Windows test package staged at {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
