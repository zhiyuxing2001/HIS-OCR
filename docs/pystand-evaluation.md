# PyStand Windows packaging evaluation

Date: 2026-12-19

## Decision

PyStand is technically viable for HIS-OCR, but it does **not** reduce the
Windows package size after applying the same dependency trimming. The official
build remains PyInstaller onedir and keeps the dependency trim documented
below.

The experiment did find a useful independent improvement: applying a small
allowlist to the staged runtime reduces the official package from 316.5 MiB to
250.3 MiB uncompressed (20.9%) and from 145,759,407 to 118,819,059 bytes for
the GitHub artifact (18.5%). All automated checks passed after the trim.

## Measurements

These are the same source tree and Windows runner. Uncompressed sizes are the
sum of file bytes reported by `scripts/package_size_report.py`.

| Build | Uncompressed | Files | GitHub artifact (UI display) |
|---|---:|---:|---:|
| PyInstaller, before trim | 316.5 MiB | 343 | 139.0 MiB (145,759,407 bytes) |
| PyStand, full site-packages | 479.3 MiB | 4,345 | 194.1 MiB (203,521,705 bytes) |
| PyStand, trimmed | 268.8 MiB | 1,570 | 117.9 MiB (123,667,069 bytes) |
| PyInstaller, trimmed | 250.3 MiB | 213 | 113.3 MiB (118,819,059 bytes) |

The trimmed PyStand build is 18.5 MiB larger than the trimmed PyInstaller
build. The proposed migration gate of at least a 25% reduction was not met.

## What was tested

- PyStand 1.1.5 x64 GUI release, pinned by SHA-256
  `7a21b52e60ab29259a6b9e459991c55841c158681ffc7b2fd8f157117b638abc`.
- Python 3.13.13 official embeddable x64 package, pinned by SHA-256
  `8766a8775746235e23cf5aee5027ab1060bb981d93110577adcf3508aa0cbd55`.
- Runtime-only dependencies from `uv.lock` installed into `site-packages`;
  development and packaging dependencies are not shipped.
- An entry script that disables bytecode writes and invokes the normal
  `his_ocr.__main__` CLI. PyStand does not set `sys.frozen`, so
  `resolve_app_root` recognizes `sys.PYSTAND_HOME` and falls back to the
  existing frozen/development logic.
- Automated self-check, the existing OCR smoke images, and GUI startup under
  the offscreen Qt platform all passed. The experimental build script remains
  available in `scripts/` for a future revisit; its temporary CI job was used
  only for this measurement.

The known PyStand constraints did not block this application: it does not use
subprocess or multiprocessing at runtime, and it does not rely on a Python
interpreter path from `sys.executable`.

## Trimming applied to the official build

The same `scripts/runtime_trim.py` allowlist is applied after both launchers
create their runtime directory:

- Keep only the PySide6 QtCore, QtGui, and QtWidgets bindings, their linked Qt
  DLLs, the Windows and offscreen platform plugins, the Windows style plugin,
  Chinese Qt translations, MSVC runtime DLLs, and the `shiboken6` package.
  QML/Quick, Designer, OpenGL software rendering, other Qt modules and tools,
  resources, non-Chinese translations, headers and type stubs are omitted.
- Remove OpenCV's unused FFmpeg video codec DLL and `cv2/data` sample data.
  Core image loading and all OCR use remain.
- Remove optional onnxruntime tools, quantization, transformers, datasets, and
  backend helpers.
- Remove PySide6 distribution SBOM documents while retaining the metadata
  needed by `importlib.metadata.version()` and the self-check.

## Remaining size levers

Further meaningful reduction requires changing what is bundled rather than
the launcher. The largest remaining files are `cv2/cv2.pyd` (71.3 MiB),
onnxruntime's two main binaries (44.0 MiB), the two OCR models (29.7 MiB),
NumPy/OpenBLAS (about 40 MiB) and the Qt DLLs (about 26 MiB). Replacing the
OpenCV-dependent image operations with Pillow/NumPy is the largest potential
win, but it affects OCR detection and is a separate change with fresh
accuracy and regression testing. Model quantization, font subsetting and
UPX-style binary packing were not used because of accuracy, text-coverage,
antivirus, or signability risk.

## Manual acceptance still required

CI runs the trimmed package offscreen and exercises the OCR/CLI paths. A
Windows 10 desktop check of the trimmed package still needs to confirm
interactive display, keyboard/global hotkeys, screenshots, dialogs, and
window snapping. The build is unsigned.
