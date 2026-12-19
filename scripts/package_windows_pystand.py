"""Build an experimental PyStand-based Windows package.

Run from a Windows checkout with the build and development groups installed:

    uv sync --frozen --all-groups
    uv run --frozen --all-groups python scripts/package_windows_pystand.py

The resulting folder is ``dist/HIS-OCR-PyStand/``. This build uses the official
PyStand x64 release launcher, the Python 3.13 embeddable distribution, and
site-packages installed from the runtime portion of ``uv.lock``.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from package_windows import _commit_id, _write_samples, _write_usage
from runtime_trim import trim_site_packages

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist"
OUTPUT = DIST / "HIS-OCR-PyStand"
WORK = ROOT / "build" / "pystand"
APP_NAME = "HIS-OCR"

PYTHON_VERSION = "3.13.13"
PYTHON_EMBED_URL = (
    "https://www.python.org/ftp/python/"
    f"{PYTHON_VERSION}/python-{PYTHON_VERSION}-embed-amd64.zip"
)
PYTHON_EMBED_SHA256 = "8766a8775746235e23cf5aee5027ab1060bb981d93110577adcf3508aa0cbd55"

PYSTAND_VERSION = "1.1.5"
PYSTAND_URL = (
    "https://github.com/skywind3000/PyStand/releases/download/"
    f"{PYSTAND_VERSION}/PyStand-v{PYSTAND_VERSION}-exe.zip"
)
PYSTAND_SHA256 = "7a21b52e60ab29259a6b9e459991c55841c158681ffc7b2fd8f157117b638abc"
PYSTAND_MEMBER = "PyStand-x64-GUI/PyStand.exe"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _download(url: str, destination: Path, expected_sha256: str) -> None:
    if destination.is_file() and _sha256(destination) == expected_sha256:
        return
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_name(destination.name + ".part")
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url,
                headers={"User-Agent": "his-ocr-packaging/0.1"},
            )
            with (
                urllib.request.urlopen(request, timeout=180) as response,
                partial.open("wb") as handle,
            ):
                shutil.copyfileobj(response, handle, 1024 * 1024)
            if _sha256(partial) != expected_sha256:
                raise ValueError(f"SHA256 mismatch for {url}")
            partial.replace(destination)
            return
        except Exception:
            partial.unlink(missing_ok=True)
            if attempt == 2:
                raise
            time.sleep(2)


def _extract_zip(archive: Path, destination: Path) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        bundle.extractall(destination)


def _prepare_python() -> None:
    archive = WORK / f"python-{PYTHON_VERSION}-embed-amd64.zip"
    _download(PYTHON_EMBED_URL, archive, PYTHON_EMBED_SHA256)
    _extract_zip(archive, OUTPUT / "runtime")
    if not (OUTPUT / "runtime" / "python3.dll").is_file():
        raise SystemExit("Embedded Python did not contain python3.dll.")


def _install_runtime_dependencies() -> None:
    uv = shutil.which("uv")
    if uv is None:
        raise SystemExit("uv is required to stage the PyStand runtime dependencies.")
    export = subprocess.run(
        [
            uv,
            "export",
            "--frozen",
            "--no-dev",
            "--no-hashes",
            "--no-emit-project",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    requirements = WORK / "requirements-runtime.txt"
    requirements.write_text(export.stdout, encoding="utf-8")
    site_packages = OUTPUT / "site-packages"
    site_packages.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            uv,
            "pip",
            "install",
            "--python",
            sys.executable,
            "--target",
            str(site_packages),
            "--requirements",
            str(requirements),
        ],
        cwd=ROOT,
        check=True,
    )


def _copy_application() -> None:
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc", "*.pyo")
    shutil.copytree(ROOT / "his_ocr", OUTPUT / "his_ocr", ignore=ignore)
    for name in ("assets", "models", "config", "licenses"):
        shutil.copytree(ROOT / name, OUTPUT / name)

    (OUTPUT / "_pystand_static.int").write_text(
        (ROOT / "scripts" / "pystand_entry.py").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    docs_dir = OUTPUT / "docs"
    docs_dir.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "docs" / "windows-smoke.md", docs_dir / "windows-smoke.md")
    _write_samples(OUTPUT / "samples")


def _write_build_info(path: Path, version_text: str, commit: str) -> None:
    built_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    lines = [
        "HIS-OCR Windows experimental PyStand build",
        f"Version: {version_text}",
        f"Commit: {commit}",
        f"Built at: {built_at}",
        f"Python: {PYTHON_VERSION} embeddable x64 (python.org)",
        f"Launcher: PyStand {PYSTAND_VERSION} x64 GUI",
        "Package source: runtime dependencies from the frozen uv lock",
        "Runtime: Pillow for image decoding and NumPy image operations (no OpenCV)",
        "Trimmed: PySide6 allowlist, Pillow optional codecs, onnxruntime extras",
        "Target: Windows 10 x64 test package (manual acceptance pending)",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _clean() -> None:
    for path in (WORK, OUTPUT):
        if path.exists():
            shutil.rmtree(path)


def _stage(version_text: str, commit: str) -> None:
    _prepare_python()
    pyinstaller = WORK / "pystand-release.zip"
    _download(PYSTAND_URL, pyinstaller, PYSTAND_SHA256)
    with zipfile.ZipFile(pyinstaller) as bundle:
        (OUTPUT / f"{APP_NAME}.exe").write_bytes(bundle.read(PYSTAND_MEMBER))

    _install_runtime_dependencies()
    trim_site_packages(OUTPUT / "site-packages")
    _copy_application()
    _write_usage(
        OUTPUT / "使用说明.txt",
        version_text,
        commit,
        runtime_layout=(
            "runtime、site-packages、his_ocr、_pystand_static.int、"
            "assets、models、config、licenses"
        ),
    )
    _write_build_info(OUTPUT / "BUILD-INFO.txt", version_text, commit)


def main() -> int:
    if sys.platform != "win32":
        print("The PyStand Windows package must be built on Windows.", file=sys.stderr)
        return 1
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    from his_ocr import __version__

    _clean()
    _stage(__version__, _commit_id())
    print(f"Experimental PyStand package staged at {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
