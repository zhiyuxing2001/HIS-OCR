"""Offline asset manifest and local integrity verification.

This module only reads files below the application root. It intentionally has
no download capability; all assets are acquired during development.
"""

from __future__ import annotations

import configparser
import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from .paths import AppPaths

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
REQUIRED_FIELDS = (
    "kind",
    "path",
    "sha256",
    "source",
    "version",
    "license",
    "license_file",
)


class AssetManifestError(RuntimeError):
    """Raised when the asset manifest is missing or malformed."""


@dataclass(frozen=True, slots=True)
class AssetSpec:
    section: str
    kind: str
    path: Path
    sha256: str
    source: str
    version: str
    license: str
    license_file: Path
    notes: str = ""


@dataclass(frozen=True, slots=True)
class AssetIssue:
    section: str
    message: str


def sha256_file(path: Path) -> str:
    """Return the SHA-256 digest of *path* as lowercase hexadecimal."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _resolve_under_root(root: Path, raw: str, label: str) -> Path:
    if not raw.strip():
        raise AssetManifestError(f"{label} 不能为空")
    relative = Path(raw)
    if relative.is_absolute():
        raise AssetManifestError(f"{label} 必须是相对路径: {raw}")

    root_resolved = root.resolve()
    target = (root_resolved / relative).resolve()
    try:
        target.relative_to(root_resolved)
    except ValueError as exc:
        raise AssetManifestError(f"{label} 不能指向应用目录之外: {raw}") from exc
    return target


@dataclass(frozen=True, slots=True)
class AssetRepository:
    """The immutable set of assets declared by ``assets/manifest.ini``."""

    root: Path
    assets: tuple[AssetSpec, ...]

    @classmethod
    def load(cls, paths: AppPaths) -> AssetRepository:
        manifest_path = paths.manifest_path
        if not manifest_path.is_file():
            raise AssetManifestError(f"资源清单不存在: {manifest_path}")

        parser = configparser.ConfigParser(interpolation=None)
        try:
            with manifest_path.open("r", encoding="utf-8") as handle:
                parser.read_file(handle)
        except (OSError, UnicodeError, configparser.Error) as exc:
            raise AssetManifestError(f"无法读取资源清单: {exc}") from exc

        specs: list[AssetSpec] = []
        seen_kinds: set[str] = set()

        for section in parser.sections():
            values = {
                field: parser.get(section, field, fallback="").strip()
                for field in (*REQUIRED_FIELDS, "notes")
            }
            missing = [field for field in REQUIRED_FIELDS if not values[field]]
            if missing:
                raise AssetManifestError(
                    f"[{section}] 缺少必要字段: {', '.join(missing)}"
                )

            expected_hash = values["sha256"].lower()
            if not SHA256_RE.fullmatch(expected_hash):
                raise AssetManifestError(f"[{section}] sha256 格式无效")

            kind = values["kind"]
            if kind in seen_kinds:
                raise AssetManifestError(f"[{section}] kind 重复: {kind}")
            seen_kinds.add(kind)

            specs.append(
                AssetSpec(
                    section=section,
                    kind=kind,
                    path=_resolve_under_root(
                        paths.root, values["path"], f"[{section}] path"
                    ),
                    sha256=expected_hash,
                    source=values["source"],
                    version=values["version"],
                    license=values["license"],
                    license_file=_resolve_under_root(
                        paths.root,
                        values["license_file"],
                        f"[{section}] license_file",
                    ),
                    notes=values["notes"],
                )
            )

        if not specs:
            raise AssetManifestError("资源清单没有任何资源条目")

        return cls(root=paths.root.resolve(), assets=tuple(specs))

    def get(self, kind: str) -> AssetSpec | None:
        for spec in self.assets:
            if spec.kind == kind:
                return spec
        return None

    def verify(self) -> tuple[AssetIssue, ...]:
        """Check file presence, hashes, and license files without modifying anything."""
        issues: list[AssetIssue] = []

        for spec in self.assets:
            if not spec.path.is_file():
                issues.append(
                    AssetIssue(spec.section, f"资源文件不存在: {spec.path.name}")
                )
            else:
                try:
                    actual_hash = sha256_file(spec.path)
                except OSError as exc:
                    issues.append(AssetIssue(spec.section, f"资源文件无法读取: {exc}"))
                else:
                    if actual_hash != spec.sha256:
                        issues.append(
                            AssetIssue(
                                spec.section,
                                "SHA-256 不匹配: "
                                f"期望 {spec.sha256}, 实际 {actual_hash}",
                            )
                        )

            if not spec.license_file.is_file():
                issues.append(
                    AssetIssue(
                        spec.section, f"许可文件不存在: {spec.license_file.name}"
                    )
                )

        return tuple(issues)
