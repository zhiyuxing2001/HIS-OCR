"""Fetch and pin the offline assets used by the application.

Run this script only during development. The application itself never
downloads or replaces assets; it only verifies the local manifest.

Usage:
    uv run python scripts/fetch_assets.py
"""

from __future__ import annotations

import configparser
import hashlib
import importlib.metadata
import importlib.util
import io
import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

RAPIDOCR_VERSION = "3.10.1"
FONT_COMMIT = "f8d157532fbfaeda587e826d4cd5b21a49186f7c"
FONT_BASE_URL = (
    f"https://raw.githubusercontent.com/notofonts/noto-cjk/{FONT_COMMIT}/Sans"
)

MODEL_ASSETS = (
    (
        "det_model",
        "PP-OCRv6_det_small.onnx",
        "PP-OCRv6 small",
        "090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f",
        "Detection model; local ONNX Runtime inference only.",
    ),
    (
        "rec_model",
        "PP-OCRv6_rec_small.onnx",
        "PP-OCRv6 small",
        "6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884",
        "Recognition model; ONNX metadata embeds the character table.",
    ),
)

FONT_SHA256 = "faa6c9df652116dde789d351359f3d7e5d2285a2b2a1f04a2d7244df706d5ea9"
FONT_LICENSE_SHA256 = "6a73f9541c2de74158c0e7cf6b0a58ef774f5a780bf191f2d7ec9cc53efe2bf2"
RAPIDOCR_LICENSE_SHA256 = (
    "3e0af25fdd06aa9586ae97adb00ea927ebe5a3805ac77d2d3a81ce5f55693333"
)
MODEL_LICENSES_SHA256 = (
    "7eb62bd5765467f8b6f1b610054b414c0e21cb9e32b1b70fb487b13363e6798a"
)


class AssetFetchError(RuntimeError):
    """Raised when a pinned asset cannot be obtained or verified."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _require_existing_hash(path: Path, expected_sha256: str) -> None:
    if not path.is_file():
        raise AssetFetchError(f"资源文件不存在: {path}")
    actual = _sha256(path)
    if actual != expected_sha256:
        raise AssetFetchError(
            f"已有文件哈希不正确，拒绝覆盖: {path}\n"
            f"期望 {expected_sha256}\n实际 {actual}\n"
            "确认来源后请手动删除该文件再重新执行。"
        )


def _ensure_file(
    target: Path,
    expected_sha256: str,
    fetch: Callable[[Path], None],
) -> None:
    if target.exists():
        _require_existing_hash(target, expected_sha256)
        return

    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f"{target.name}.part")
    try:
        fetch(partial)
        actual = _sha256(partial)
        if actual != expected_sha256:
            raise AssetFetchError(
                f"下载/复制内容哈希不正确: {target}\n"
                f"期望 {expected_sha256}\n实际 {actual}"
            )
        partial.replace(target)
        print(f"已准备 {target.relative_to(ROOT)}")
    finally:
        partial.unlink(missing_ok=True)


def _download(url: str, target: Path) -> None:
    request = urllib.request.Request(
        url,
        headers={"User-Agent": "his-ocr-asset-fetch/0.1"},
    )
    with (
        urllib.request.urlopen(request, timeout=60) as response,
        target.open("wb") as out,
    ):
        shutil.copyfileobj(response, out)


def _rapidocr_package_root() -> Path:
    try:
        installed_version = importlib.metadata.version("rapidocr")
    except importlib.metadata.PackageNotFoundError as exc:
        raise AssetFetchError("rapidocr 未安装，无法获取模型资源") from exc

    if installed_version != RAPIDOCR_VERSION:
        raise AssetFetchError(
            f"需要 rapidocr=={RAPIDOCR_VERSION}，当前为 {installed_version}"
        )

    spec = importlib.util.find_spec("rapidocr")
    if spec is None or spec.origin is None:
        raise AssetFetchError("找不到 rapidocr 包路径")
    return Path(spec.origin).resolve().parent


def _find_distribution_file(filename: str) -> Path:
    distribution = importlib.metadata.distribution("rapidocr")
    for file in distribution.files or ():
        if str(file).endswith(f"licenses/{filename}"):
            located = Path(distribution.locate_file(file))
            if located.is_file():
                return located
    raise AssetFetchError(f"rapidocr 分发包内缺少许可证文件: {filename}")


def _copy_file(source: Path) -> Callable[[Path], None]:
    def copy(target: Path) -> None:
        shutil.copyfile(source, target)

    return copy


def _render_manifest() -> str:
    parser = configparser.ConfigParser(interpolation=None)
    rapidocr_source = f"RapidOCR {RAPIDOCR_VERSION} wheel"

    for kind, filename, version, sha256, notes in MODEL_ASSETS:
        parser[kind] = {
            "kind": kind,
            "path": f"models/{filename}",
            "sha256": sha256,
            "source": rapidocr_source,
            "version": version,
            "license": "Apache-2.0",
            "license_file": "licenses/rapidocr/MODEL_LICENSES.md",
            "notes": notes,
        }

    parser["ui_font"] = {
        "kind": "ui_font",
        "path": "assets/fonts/NotoSansSC-Regular.otf",
        "sha256": FONT_SHA256,
        "source": f"https://github.com/notofonts/noto-cjk/tree/{FONT_COMMIT}",
        "version": FONT_COMMIT,
        "license": "SIL Open Font License 1.1",
        "license_file": "licenses/noto-cjk/OFL.txt",
        "notes": "Bundled UI font; never installed system-wide.",
    }

    buffer = io.StringIO()
    buffer.write("# Generated by scripts/fetch_assets.py during development.\n")
    buffer.write("# Runtime reads this manifest only; it never downloads assets.\n\n")
    parser.write(buffer)
    return buffer.getvalue().rstrip() + "\n"


def main() -> int:
    package_root = _rapidocr_package_root()

    for kind, filename, _version, sha256, _notes in MODEL_ASSETS:
        source = package_root / "models" / filename
        if not source.is_file():
            raise AssetFetchError(f"rapidocr 包内缺少模型: {filename}")
        target = ROOT / "models" / filename
        _ensure_file(target, sha256, _copy_file(source))

    font_target = ROOT / "assets" / "fonts" / "NotoSansSC-Regular.otf"
    _ensure_file(
        font_target,
        FONT_SHA256,
        lambda target: _download(
            f"{FONT_BASE_URL}/SubsetOTF/SC/NotoSansSC-Regular.otf", target
        ),
    )

    _ensure_file(
        ROOT / "licenses" / "noto-cjk" / "OFL.txt",
        FONT_LICENSE_SHA256,
        lambda target: _download(f"{FONT_BASE_URL}/LICENSE", target),
    )

    for filename, sha256 in (
        ("LICENSE", RAPIDOCR_LICENSE_SHA256),
        ("MODEL_LICENSES.md", MODEL_LICENSES_SHA256),
    ):
        source = _find_distribution_file(filename)
        target = ROOT / "licenses" / "rapidocr" / filename
        _ensure_file(target, sha256, _copy_file(source))

    manifest_target = ROOT / "assets" / "manifest.ini"
    manifest_text = _render_manifest()
    if (
        not manifest_target.is_file()
        or manifest_target.read_text(encoding="utf-8") != manifest_text
    ):
        manifest_target.parent.mkdir(parents=True, exist_ok=True)
        manifest_target.write_text(manifest_text, encoding="utf-8")
        print(f"已更新 {manifest_target.relative_to(ROOT)}")

    print("资源准备完成。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except AssetFetchError as error:
        print(f"资源准备失败: {error}")
        raise SystemExit(1) from error
