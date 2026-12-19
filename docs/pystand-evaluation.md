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

Continuing the size work then replaced the OpenCV runtime operations with
Pillow and NumPy and removed unused Pillow codecs. The final official package
is 178.4 MiB uncompressed (188 files) and about 87.5 MB for the GitHub
artifact: a 43.6% uncompressed and 40.0% artifact reduction from the original
316.5 MiB / 145,759,407 bytes.

## Measurements

These are the same source tree and Windows runner. Uncompressed sizes are the
sum of file bytes reported by `scripts/package_size_report.py`.

| Build | Uncompressed | Files | GitHub artifact |
|---|---:|---:|---:|
| PyInstaller, before trim | 316.5 MiB | 343 | 145,759,407 bytes |
| PyStand, full site-packages | 479.3 MiB | 4,345 | 203,521,705 bytes |
| PyStand, trimmed | 268.8 MiB | 1,570 | 123,667,069 bytes |
| PyInstaller, dependency trim | 250.3 MiB | 213 | 118,819,059 bytes |
| PyInstaller, after OpenCV removal | 188.4 MiB | 192 | 97,306,525 bytes |
| PyInstaller, after Pillow trim (final) | 178.4 MiB | 188 | 87.5 MB (GitHub display) |

At that same dependency set, before OpenCV removal, the trimmed PyStand build
was 18.5 MiB larger than the trimmed PyInstaller build, so the migration gate
of at least a 25% reduction was not met. The later non-PyStand trims met the
reduction target while keeping PyInstaller.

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

## PyStand issue #21 and multiprocessing

PyStand 1.1.5 does not set `sys.frozen`. On Windows, a multiprocessing child
re-executes the entry script; without that marker, `freeze_support` cannot
identify the child and it would start another GUI ([issue
#21](https://github.com/skywind3000/PyStand/issues/21)). The PyStand entry now
sets `sys.frozen` when the launcher has not set it, then calls
`multiprocessing.freeze_support()` before importing `his_ocr`, following the
workaround confirmed in the issue. The application currently does not use
multiprocessing; this keeps the experimental launcher safe if a dependency or
feature starts using it later.

## Trimming applied to the official build

The same `scripts/runtime_trim.py` allowlist is applied after both launchers
create their runtime directory:

- Keep only the PySide6 QtCore, QtGui, and QtWidgets bindings, their linked Qt
  DLLs, the Windows and offscreen platform plugins, the Windows style plugin,
  Chinese Qt translations, MSVC runtime DLLs, and the `shiboken6` package.
  QML/Quick, Designer, OpenGL software rendering, other Qt modules and tools,
  resources, non-Chinese translations, headers and type stubs are omitted.
- Replace OpenCV with Pillow for supported image-file decoding and NumPy for
  bilinear resizing, Otsu thresholding, morphology, connected components,
  minimum-area boxes, polygon scores, and perspective crops. The runtime
  dependency is Pillow instead of `opencv-python-headless`.
- Drop Pillow's unused compiled extras (`_avif`, `_imagingft`, `_imagingcms`,
  `_imagingmath`, `_imagingmorph`, `_imagingtk`). The supported PNG, JPEG, BMP,
  TIFF and WebP image types were smoke-tested without them.
- Remove optional onnxruntime tools, quantization, transformers, datasets, and
  backend helpers.
- Remove PySide6 distribution SBOM documents while retaining the metadata
  needed by `importlib.metadata.version()` and the self-check.

## Remaining size levers

The largest remaining files are the two onnxruntime binaries (44.0 MiB), the
two OCR models (29.7 MiB), NumPy's OpenBLAS library (19.6 MiB), the Qt runtime
DLLs (about 26 MiB), and Python's OpenSSL DLL (6.6 MiB). Model quantization,
font subsetting and UPX-style binary packing were not used because of
accuracy, text-coverage, antivirus, or signability risk.

## Manual acceptance still required

CI runs the final package with both the offscreen and Windows Qt platform
plugins and exercises the OCR/CLI paths. A Windows 10 desktop check of the
trimmed package still needs to confirm keyboard/global hotkeys, screenshots,
dialogs, and window snapping. The build is unsigned.
