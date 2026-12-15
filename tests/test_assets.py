from __future__ import annotations

from pathlib import Path

import pytest

from his_ocr.assets import AssetManifestError, AssetRepository
from his_ocr.paths import AppPaths

VALID_SHA256 = "0" * 64


def _write_manifest(root: Path, *, path: str, license_file: str) -> None:
    assets_dir = root / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (assets_dir / "manifest.ini").write_text(
        "\n".join(
            [
                "[det_model]",
                "kind = det_model",
                f"path = {path}",
                f"sha256 = {VALID_SHA256}",
                "source = test",
                "version = test",
                "license = test-license",
                f"license_file = {license_file}",
                "",
            ]
        ),
        encoding="utf-8",
    )


def test_declared_assets_exist_and_match_hashes(project_root: Path) -> None:
    repository = AssetRepository.load(AppPaths(root=project_root))

    assert {asset.kind for asset in repository.assets} == {
        "det_model",
        "rec_model",
        "ui_font",
    }
    assert repository.verify() == ()

    for asset in repository.assets:
        asset.path.relative_to(project_root.resolve())
        asset.license_file.relative_to(project_root.resolve())


def test_missing_asset_is_reported_not_downloaded(tmp_path: Path) -> None:
    _write_manifest(
        tmp_path,
        path="models/missing.onnx",
        license_file="licenses/missing-license.txt",
    )

    repository = AssetRepository.load(AppPaths(root=tmp_path))
    messages = [issue.message for issue in repository.verify()]

    assert any("资源文件不存在" in message for message in messages)
    assert any("许可文件不存在" in message for message in messages)
    assert not (tmp_path / "models").exists()
    assert not (tmp_path / "licenses").exists()


def test_manifest_rejects_paths_outside_root(tmp_path: Path) -> None:
    _write_manifest(
        tmp_path,
        path="../outside.onnx",
        license_file="licenses/LICENSE",
    )

    with pytest.raises(AssetManifestError):
        AssetRepository.load(AppPaths(root=tmp_path))
