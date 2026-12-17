"""Local self-check used during development and before field deployment."""

from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .assets import AssetManifestError, AssetRepository, AssetSpec
from .bootstrap import ORT_TELEMETRY_ENV
from .paths import AppPaths
from .report.config import ReportConfigError, load_report_config

REQUIRED_ASSET_KINDS = ("det_model", "rec_model", "ui_font")
RUNTIME_DISTRIBUTIONS = (
    "PySide6-Essentials",
    "onnxruntime",
    "numpy",
    "opencv-python-headless",
    "shapely",
    "pyclipper",
)
RUNTIME_IMPORTS = (
    "PySide6.QtCore",
    "PySide6.QtWidgets",
    "onnxruntime",
    "cv2",
    "numpy",
    "shapely",
    "pyclipper",
)


@dataclass(frozen=True, slots=True)
class Check:
    name: str
    ok: bool
    detail: str = ""


@dataclass(frozen=True, slots=True)
class SelfCheckReport:
    paths: AppPaths
    checks: tuple[Check, ...]

    @property
    def ok(self) -> bool:
        return all(check.ok for check in self.checks)

    @property
    def failures(self) -> tuple[Check, ...]:
        return tuple(check for check in self.checks if not check.ok)

    def format(self) -> str:
        lines = [
            "HIS-OCR 自检",
            f"应用根目录: {self.paths.root}",
            f"数据目录: {self.paths.data_dir}",
            "",
        ]
        for check in self.checks:
            marker = "OK" if check.ok else "FAIL"
            suffix = f": {check.detail}" if check.detail else ""
            lines.append(f"[{marker}] {check.name}{suffix}")
        lines.append("")
        if self.ok:
            lines.append(f"通过 ({len(self.checks)} 项)")
        else:
            lines.append(f"失败 {len(self.failures)} 项 / 共 {len(self.checks)} 项")
        return "\n".join(lines)


def _installed_version(distribution: str) -> str | None:
    try:
        return version(distribution)
    except PackageNotFoundError:
        return None


def _runtime_dependencies_check() -> Check:
    versions: list[str] = []
    problems: list[str] = []

    for distribution in RUNTIME_DISTRIBUTIONS:
        installed = _installed_version(distribution)
        if installed is None:
            problems.append(f"缺少发行包 {distribution}")
        else:
            versions.append(f"{distribution}={installed}")

    for module_name in RUNTIME_IMPORTS:
        try:
            import_module(module_name)
        except Exception as exc:  # noqa: BLE001 - report every broken import
            problems.append(f"导入 {module_name} 失败: {exc}")

    try:
        from PySide6.QtCore import qVersion
    except Exception as exc:  # noqa: BLE001 - diagnostic should not crash
        problems.append(f"读取 Qt 版本失败: {exc}")
    else:
        versions.append(f"Qt={qVersion()}")

    detail = ", ".join(versions)
    if problems:
        detail = f"{detail}; " + "; ".join(problems) if detail else "; ".join(problems)
    return Check("运行时依赖", not problems, detail)


def _report_config_check(paths: AppPaths) -> Check:
    try:
        config = load_report_config(paths.config_dir)
    except ReportConfigError as exc:
        return Check("报告配置", False, str(exc))

    lab_labels = sum(
        len(getattr(config.lab_columns, role))
        for role in (
            "item",
            "name",
            "result",
            "unit",
            "flag",
            "reference",
            "ignore",
        )
    )
    return Check(
        "报告配置",
        True,
        f"检查报告标题 {len(config.exam_headings)} 个，"
        f"病历标题 {len(config.medical_record_headings)} 个，"
        f"检验列名 {lab_labels} 个，"
        f"检验分组标题 {len(config.lab_group_headings)} 个",
    )


def _check_onnx_model(spec: AssetSpec) -> Check:
    try:
        import onnxruntime as ort
    except Exception as exc:  # noqa: BLE001 - native import failures vary
        return Check(f"模型加载 {spec.kind}", False, f"导入 onnxruntime 失败: {exc}")

    try:
        if "CPUExecutionProvider" not in ort.get_available_providers():
            return Check(f"模型加载 {spec.kind}", False, "CPUExecutionProvider 不可用")

        options = ort.SessionOptions()
        options.intra_op_num_threads = 1
        session = ort.InferenceSession(
            str(spec.path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )

        if "CPUExecutionProvider" not in session.get_providers():
            return Check(
                f"模型加载 {spec.kind}", False, "会话未使用 CPUExecutionProvider"
            )

        if spec.kind == "rec_model":
            metadata = session.get_modelmeta()
            character = metadata.custom_metadata_map.get("character", "")
            if not character:
                return Check(
                    f"模型加载 {spec.kind}",
                    False,
                    "识别模型缺少内嵌 character 字符表元数据",
                )
            return Check(
                f"模型加载 {spec.kind}",
                True,
                f"CPUExecutionProvider, character 元数据 {len(character)} 字符",
            )

        return Check(f"模型加载 {spec.kind}", True, "CPUExecutionProvider")
    except Exception as exc:  # noqa: BLE001 - model runtimes raise various errors
        return Check(f"模型加载 {spec.kind}", False, f"{type(exc).__name__}: {exc}")


def run_self_check(root: Path | None = None) -> SelfCheckReport:
    """Check the local environment and all required bundled assets."""
    paths = AppPaths(root) if root is not None else AppPaths.current()
    checks: list[Check] = []

    checks.append(Check("Python", True, sys.version.split()[0]))

    telemetry_value = os.environ.get(ORT_TELEMETRY_ENV)
    checks.append(
        Check(
            "ORT 遥测",
            telemetry_value == "1",
            f"{ORT_TELEMETRY_ENV}={telemetry_value!r}",
        )
    )

    checks.append(_runtime_dependencies_check())
    checks.append(_report_config_check(paths))

    try:
        repository = AssetRepository.load(paths)
    except AssetManifestError as exc:
        checks.append(Check("资源清单", False, str(exc)))
        return SelfCheckReport(paths=paths, checks=tuple(checks))

    checks.append(Check("资源清单", True, f"{len(repository.assets)} 项"))

    missing_kinds = [
        kind for kind in REQUIRED_ASSET_KINDS if repository.get(kind) is None
    ]
    checks.append(
        Check(
            "必需资源项",
            not missing_kinds,
            "齐全" if not missing_kinds else "缺少: " + ", ".join(missing_kinds),
        )
    )

    issues = repository.verify()
    issues_by_section: dict[str, list[str]] = {}
    for issue in issues:
        issues_by_section.setdefault(issue.section, []).append(issue.message)

    for spec in repository.assets:
        problems = issues_by_section.get(spec.section, [])
        checks.append(
            Check(
                f"资源 {spec.kind}",
                not problems,
                "; ".join(problems) if problems else "哈希和许可文件正常",
            )
        )

    for kind in ("det_model", "rec_model"):
        spec = repository.get(kind)
        if spec is None:
            continue
        if issues_by_section.get(spec.section):
            checks.append(
                Check(f"模型加载 {kind}", False, "资源校验未通过，未加载模型")
            )
            continue
        checks.append(_check_onnx_model(spec))

    return SelfCheckReport(paths=paths, checks=tuple(checks))
