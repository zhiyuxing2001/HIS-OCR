# HIS-OCR

Offline OCR assistant for hospital HIS laboratory reports, imaging reports, and electronic medical records. The production target is a portable Windows 10 application that runs without network access, administrator rights, registry access, or writes outside its own folder.

> **Status:** pre-alpha foundation. This repository currently provides the uv environment, startup guards, offline asset baseline, self-check, and automated tests. OCR inference, laboratory-result formatting, screenshot capture, the UI, and Windows packaging are not implemented yet.

## Requirements

- Python 3.13 (the current development baseline is 3.13.13)
- [uv](https://docs.astral.sh/uv/)
- macOS for day-to-day development and preview
- Windows 10 x64 with network disabled for final acceptance

Dependency constraints are declared in [`pyproject.toml`](pyproject.toml) and exact resolved versions are committed in `uv.lock`. Do not update one platform independently of the other.

## Getting started

```bash
uv sync
```

Run the local self-check:

```bash
uv run python -m his_ocr --self-check
```

Run the tests and repository checks:

```bash
uv run python -m pytest
uv run ruff check his_ocr tests scripts
uv run ruff format --check his_ocr tests scripts
```

The self-check validates the local runtime dependencies, bundled resources, model loading, and ONNX Runtime telemetry guard. It does not start a GUI, read the clipboard, or access the network.

## Offline assets

Runtime assets are acquired during development, verified by SHA-256, and stored inside the project so the application folder can be moved as a unit. The application itself has no download or online-fallback path.

| Path | Purpose |
|---|---|
| `models/` | Pinned ONNX detection and recognition models |
| `assets/fonts/` | Bundled UI font |
| `assets/manifest.ini` | Asset metadata, hashes, sources, and license references |
| `licenses/` | Third-party licenses and attribution |
| `scripts/fetch_assets.py` | Development-only helper for verifying or fetching pinned assets |

Assets are currently:

- PP-OCRv6 small detection and recognition models from `rapidocr==3.10.1`
- Noto Sans SC Regular at commit `f8d157532fbfaeda587e826d4cd5b21a49186f7c`
- The corresponding model and font licenses

To re-check or restore the pinned assets during development:

```bash
uv run python scripts/fetch_assets.py
```

The fetch script is not part of the Windows delivery folder.

## Repository layout

```text
his_ocr/              Application package
  bootstrap.py        Process-level startup guard
  assets.py           Read-only manifest loading and verification
  diagnostics.py      Local self-check
  paths.py            Portable application path resolution
models/               Bundled ONNX models
assets/               Bundled fonts and asset manifest
licenses/             Third-party license texts
scripts/              Development-only utilities
tests/                Automated tests
data/                 Future runtime-only writable directory (not tracked)
```

## Development rules

- The Windows application must run as a standard user and write only under its own `data/` directory.
- No registry access, no installation, no background capture, and no runtime network access.
- ONNX Runtime telemetry is disabled before initialization; do not bypass [`his_ocr/bootstrap.py`](his_ocr/bootstrap.py).
- Never commit real patient data, screenshots, identifiers, or logs. Use synthetic or explicitly approved de-identified data.
- Repository documents, commit messages, and pull-request descriptions are written in English. Application text for hospital users is intended to be Simplified Chinese.
- Follow [`CONTRIBUTING.md`](CONTRIBUTING.md) for checks and commit conventions, and [`SECURITY.md`](SECURITY.md) for the handling of security issues and sensitive data.

## Roadmap

1. Trim RapidOCR into a local-only inference core and add a basic OCR pipeline.
2. Convert laboratory-result tables into plain-text indicator/result lines.
3. Build the macOS preview UI.
4. Validate offline behavior, permissions, and packaging on Windows 10 x64.
