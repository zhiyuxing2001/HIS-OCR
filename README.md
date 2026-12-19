# HIS-OCR

Offline OCR assistant for hospital HIS laboratory reports, imaging reports, and electronic medical records. The production target is a portable Windows 10 application that runs without network access, administrator rights, registry access, or writes outside its own folder.

> **Status:** M2 and M3 implementation with an early Windows x64 test package built by CI. The PySide6 edge-docked preview, screenshot region capture, local image picker, global screenshot shortcut, mode caching, edit-protection flows, report-layout hardening, and quality warnings are implemented. Final packaging, installers, and Windows 10 acceptance remain for later milestones. The manual Windows 10 smoke checklist is in [`docs/windows-smoke.md`](docs/windows-smoke.md).

## Current capabilities

- Local CPU-only OCR with the bundled PP-OCRv6 small detection and recognition models.
- A trimmed RapidOCR-derived inference core. The application runtime does not import the upstream `rapidocr` package; RapidOCR is a development-only reference dependency for parity tests. See [`licenses/rapidocr/MODIFICATIONS.md`](licenses/rapidocr/MODIFICATIONS.md).
- Plain-text output for four recognition modes:
  - **General** (`general`): all recognized text in visual reading order; same-row OCR fragments are joined and single-character CJK spacing artifacts are cleaned conservatively.
  - **Examination report** (`exam_report`): all text, with a blank line before existing printed section headings and an optional split of an inline `heading: content` line. No headings are invented.
  - **Laboratory report** (`lab_report`): compact indicator/result lines built from the printed table, with original units and printed flags. Reports with both a code column and a Chinese-name column retain both labels on each line. Side-by-side borderless tables (commonly two columns) are parsed as independent blocks. Configured group headings are preserved; table headers, reference ranges, and configured ignored columns are not output. Table lines and header geometry are used as parsing evidence when reliable; unreliable or incomplete rows remain raw with a warning and are never silently dropped.
  - **Medical record** (`medical_record`): all text, with blank lines before existing printed section headings and the same conservative inline-heading handling as examination reports.
- A compact edge-docked floating panel with a white background and blue border:
  - a collapsed tab labeled only `OCR` that can be dragged to any edge of the primary display and expands on click;
  - four prominent recognition-mode buttons first, with screenshot/upload tabs and the recognition button together beneath them;
  - a settings dialog for recognition completion, warning-aware automatic copy, page color, corner rounding, automatic collapse, and completion sound;
  - screenshot recognition as the default source on every launch;
  - screenshot recognition and local file upload as the two selectable sources;
  - mode switch without recapturing or re-running OCR;
  - an editable plain-text result area, copy-to-clipboard, and a separate warning panel;
  - aggregated warnings for unreliable tables, non-standard layouts, and low-confidence OCR lines;
  - a header `×` that returns to the floating tab, plus a right-click tab menu with `设置` and `退出`;
  - no Windows taskbar button for the floating panel or screenshot overlay;
  - a confirmation before discarding edited text.
- Local user preferences in `data/settings.ini`; screenshots, recognized results, and history remain memory-only.
- A global screenshot shortcut, `Ctrl+Alt+Shift+O` (`Ctrl+Option+Shift+O` on macOS). It switches the source to screenshot recognition and is registered after the OCR engine is ready.
- A local-only, non-native image picker. It does not use the Windows common file dialog, Shell icons, or network locations.
- A local image-file loader for PNG, JPEG, BMP, TIFF, and WebP files, currently limited to 50 MiB and 40 million pixels per file with explicit errors above those limits.
- A development-only `--ocr-file` command-line preview for checking the headless pipeline.
- A read-only report profile (`config/report_profiles.ini`) for section headings, laboratory column labels, ignored columns, laboratory group headings, and the low-confidence threshold.

The desktop preview keeps screenshots, images, results, and the current-result cache in memory; they are never written to disk. User preferences are stored separately in `data/settings.ini`. Result text is lost when the application closes unless it has been copied.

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

Launch the desktop preview:

```bash
uv run python -m his_ocr
```

The dock starts as a small `OCR` tab at the right edge of the primary display and stays on top. Click the tab to expand it. Drag the collapsed tab within the primary display to reposition it; on release it snaps to the nearest edge (left, right, top, or bottom). It starts in screenshot mode and general recognition mode. User preferences are loaded from `data/settings.ini`; source, mode, recent files, and the dock edge and position are not persisted between launches.

On macOS, screenshot capture requires Screen Recording permission. If the permission is not granted, the application reports the issue instead of opening the selection overlay.

Run the local self-check:

```bash
uv run python -m his_ocr --self-check
```

This validates the local runtime dependencies, report profiles, bundled resources, model loading, and ONNX Runtime telemetry guard. It does not start a GUI, read the clipboard, or access the network.

Development preview of the headless OCR pipeline:

```bash
uv run python -m his_ocr --ocr-file path/to/report.png --mode lab_report
```

The recognized text is written to standard output as plain text. Warnings are written to standard error so they are not copied as part of the result.

Run the tests and repository checks:

```bash
uv lock --check
uv run python -m pytest
uv run ruff check his_ocr tests scripts
uv run ruff format --check his_ocr tests scripts
```

The UI tests use `pytest-qt` in an offscreen Qt platform; the repository test configuration sets this automatically. CI runs the complete suite, including headless UI tests, on macOS and Windows.

The privacy-safe M3 output-quality evaluation protocol and its acceptance targets are in [`docs/m3-evaluation.md`](docs/m3-evaluation.md).

## Desktop preview behavior

- **Dock behavior:** the window is a tool window without a taskbar button and starts collapsed as an `OCR` tab at the right edge of the primary display. Hovering the tab does not expand it; clicking the tab opens the panel from the selected edge at the tab's position. Dragging the collapsed tab within the primary display moves it, and releasing it snaps the tab to the nearest edge. Moving the mouse away collapses the panel after a short delay. It stays expanded while the result editor has keyboard focus and while a modal dialog or popup is open. The expanded header `×` collapses back to the tab without clearing the result or edits. Right-click the collapsed tab to choose `设置` or `退出`; the expanded panel is not draggable or resizable, so repositioning is done by dragging the collapsed tab.
- **Sources:** the `截图` and `上传` tabs sit beside the primary `开始识别` button and select what the next recognition uses; switching tabs does not clear the current result. With `截图`, the button starts region capture. With `上传`, it opens the local-only image picker, and selecting a file starts recognition.
- **Screenshot capture:** one display is captured per request. A full-screen frozen overlay displays the screen. Moving the pointer over a visible application window without clicking previews a selection snapped to the window's bounds; a single click confirms it. Dragging still selects a custom rectangle, and clicking outside a detected window cancels. Escape or a right click also cancels. The application hides its own window before capturing and restores it afterwards; its own windows, the desktop, and the taskbar are not offered as window targets. Window snapping uses ordinary top-level windows on the capture display and falls back to drag-only selection when unavailable.
- **Mode switching:** when an OCR result is cached, changing the recognition mode rebuilds only the plain text and warning list. No new screenshot, file read, or OCR call is made. If the text has been edited, the switch requires confirmation.
- **Settings:** right-click the collapsed `OCR` tab and choose `设置`. The dialog controls two independent recognition-completion checkboxes (`显示窗口` and `自动复制到剪贴板`), warning-aware automatic copy (`有识别提示时暂停自动复制`), page color, interface corner rounding, automatic collapse on mouse leave, and an optional completion sound. Changes apply when saved and persist in `data/settings.ini`.
- **Recognition completion:** with `显示窗口` enabled, a successful OCR expands the panel even if it was collapsed and keeps it open until the pointer enters the window or the panel is collapsed. With `显示窗口` disabled, a successful OCR collapses the panel to its floating tab. With `自动复制到剪贴板` enabled, the latest recognized text is written to the clipboard. Both options can be on; when neither is on, only the in-memory result is updated. If automatic copy fails, the panel opens to show the error even when `显示窗口` is disabled. If warning-aware automatic copy is enabled and the result has warnings, the panel opens instead of writing to the clipboard so the warnings can be reviewed. These options affect new OCR results only, not mode switches.
- **Quality warnings:** low-confidence OCR lines, table fallback/parsing failures, and incomplete rows are reported outside the copied text. The warning panel remains the place to inspect them; warning-aware automatic copy is a safety guard, not a replacement for review.
- **Editing protection:** edited text is confirmed before a new recognition or mode switch can replace it. A failed new request keeps the existing displayed result. Exiting the application with edited text also requires confirmation.
- **Global shortcut:** pressing the shortcut switches to screenshot mode and starts a region capture. It remains available while an OCR request is running; only the newest selected input is applied. It is ignored while an engine load is in progress, a screenshot overlay is open, or a modal dialog is active. If the operating system refuses the global registration, the application reports the failure and falls back to an in-app shortcut.
- **Output:** the result is plain text. Warnings and errors are shown outside the text and are not included by copy actions. There is no JSON schema, report export, or history.
- **Clipboard:** the clipboard is written by the explicit copy button or by the optional automatic-copy setting. The application does not read clipboard images.

The current preview stores user preferences in `data/settings.ini`; it does not persist the dock edge or position, recent files, screenshots, OCR results, or history. It has no tray icon, taskbar button, or background operation. It supports single-screen screenshot selection and one local image file per recognition request.

## Recognition modes

| Mode | Internal value | Behavior |
|---|---|---|
| 通用识别 | `general` | Visual rows of recognized text, with same-row OCR fragments joined. Whitespace cleanup never changes Latin letters, digits, units, or identifiers. |
| 检查报告识别 | `exam_report` | Visual rows segmented only at existing printed headings such as 检查所见 and 诊断意见. An inline heading followed by a colon and content is split into a heading line and content line. No invented headings, summaries, or field extraction. If no configured heading is found, the general layout is used with a warning. |
| 检验报告识别 | `lab_report` | Compact indicator/result lines such as `WBC 12*10^8/L↑`; when both code and name columns are printed, each line keeps both labels (for example `*WBC *白细胞计数 7.77*10^9/L↑`). Side-by-side borderless tables, including two-column layouts with different code/name column sets, are parsed as separate reading blocks. Configured group headings such as 血常规 are preserved. Table headers, reference ranges, and configured ignored columns (for example 序号) are not part of the result. Table-line geometry and header matching are used when reliable; a trailing numeric reference range merged into a unit cell is separated when the pattern is unambiguous. The mode never infers unit values, results, or flags. Unreliable rows are kept as their original text with a warning and are never silently dropped. |
| 病历识别 | `medical_record` | Visual rows segmented only at existing printed headings such as 主诉, 现病史, and 初步诊断, with the same conservative inline-heading handling. No diagnostic text is generated or paraphrased. If no configured heading is found, the general layout is used with a warning. |

Input is local only. There is no PDF, batch, multi-page, or clipboard-image input in this version.

## Offline assets

Runtime assets are acquired during development, verified by SHA-256, and stored inside the project so the application folder can be moved as a unit. The application itself has no download or online-fallback path.

| Path | Purpose |
|---|---|
| `models/` | Pinned ONNX detection and recognition models |
| `assets/fonts/` | Bundled UI font |
| `assets/manifest.ini` | Asset metadata, hashes, sources, and license references |
| `licenses/` | Third-party licenses and attribution |
| `scripts/fetch_assets.py` | Development-only helper for fetching or verifying pinned assets |

Assets are currently:

- PP-OCRv6 small detection and recognition models from `rapidocr==3.10.1`
- Noto Sans SC Regular at commit `f8d157532fbfaeda587e826d4cd5b21a49186f7c`
- The corresponding model and font licenses

To re-check or restore the pinned assets during development:

```bash
uv run python scripts/fetch_assets.py
```

The fetch script is not part of the Windows delivery folder.

## Windows smoke

The first Windows 10 x64 desktop smoke is a manual gate because screenshot capture, global hotkeys, and Windows drive visibility cannot be validated correctly by an offscreen CI runner. Use [`docs/windows-smoke.md`](docs/windows-smoke.md) and record only synthetic test data.

CI on `windows-latest` runs the complete automated suite and self-check. It is useful regression coverage but is not a substitute for Windows 10 acceptance with networking disabled.

## Windows test package

After the test matrix passes, a `Windows x64 test package` job on the main branch builds an unsigned PyInstaller onedir folder and uploads it as the artifact `HIS-OCR-windows-x64-test-<run number>`. Download it from the successful Actions run, extract all files, and run `HIS-OCR.exe`.

The package contains `HIS-OCR.exe`, its `_internal` runtime, `assets/`, `models/`, `config/`, `licenses/`, `samples/` with synthetic report images (including inline-heading, grouped-laboratory, and two-column borderless laboratory samples for M3), `使用说明.txt`, `BUILD-INFO.txt`, and the smoke checklist. Keep the folder structure intact. The executable is windowed; the workflow runs frozen self-check and OCR command paths before uploading. The artifact is retained for 30 days and is a test build, not Windows 10 acceptance.

The OCR image operations use Pillow and NumPy instead of OpenCV. The build also trims unused Qt modules/plugins, unused Pillow codecs, and optional onnxruntime extras after PyInstaller has collected the runtime. The PyStand launcher was evaluated as an alternative and did not beat the trimmed PyInstaller package; measurements and the decision are recorded in [`docs/pystand-evaluation.md`](docs/pystand-evaluation.md).

## Repository layout

```text
his_ocr/                     Application package
  bootstrap.py               Process-level telemetry guard
  assets.py                  Read-only manifest loading and verification
  diagnostics.py             Local self-check
  paths.py                   Portable application path resolution
  modes.py                   Recognition modes, input sources, display labels
  ocr/                       Local OCR engine and trimmed RapidOCR-derived core
  report/                    Plain-text layouts for the four modes
  input/                     Local image-file loader
  ui/                        PySide6 preview, worker, controller, picker, capture
config/
  report_profiles.ini        Read-only section, laboratory-column, group, and quality labels
docs/
  m3-evaluation.md           Privacy-safe M3 quality evaluation protocol
  windows-smoke.md           Manual Windows 10 smoke checklist
models/                      Bundled ONNX models
assets/                      Bundled fonts and asset manifest
licenses/                    Third-party license texts and modification notices
scripts/                     Development-only utilities
tests/                       Automated tests with synthetic report images
data/                        Runtime-only writable directory (not tracked)
```

## Development rules

- The Windows application must run as a standard user and write only under its own `data/` directory.
- No registry access, no installation, no background capture, and no runtime network access.
- ONNX Runtime telemetry is disabled before initialization; do not bypass [`his_ocr/bootstrap.py`](his_ocr/bootstrap.py).
- Use the custom local picker for image selection. Do not add `QFileDialog`, `QFileSystemModel`, `QFileIconProvider`, `QStandardPaths`, `QDesktopServices`, `QSettings`, `QProcess`, or subprocess calls to application code.
- Native OS integration must stay under `his_ocr/ui/native/`; the architecture tests restrict `ctypes` imports to that package.
- Clipboard use is for copying result text only; do not add clipboard-image input.
- Do not import the upstream RapidOCR package from application runtime code. Tests may use it as a development-only reference.
- Never commit real patient data, screenshots, identifiers, or logs. Use synthetic or explicitly approved de-identified data.
- Screenshots and OCR results must remain in memory. Do not add hidden persistence, history, or diagnostics that write them to disk.
- Repository documents, commit messages, and pull-request descriptions are written in English. Application text for hospital users is intended to be Simplified Chinese.
- Follow [`CONTRIBUTING.md`](CONTRIBUTING.md) for checks and commit conventions, and [`SECURITY.md`](SECURITY.md) for the handling of security issues and sensitive data.

## Roadmap

1. **M1 — headless foundation (complete):** local OCR core, four plain-text modes, laboratory table baseline, synthetic tests, CI, and self-check.
2. **M2 — macOS preview UI (complete):** click-to-expand, draggable white-and-blue `OCR` edge dock, four-mode controls, screenshot and file-upload sources (screenshot default), cached mode switching, edit protection, global shortcut, and the first Windows smoke test.
3. **M3 — quality and safety (current):** visual-row and CJK-spacing normalization, inline section headings, laboratory grouping/ignored-column/table-line hardening, aggregated low-confidence and parsing warnings, and warning-aware automatic copy. Windows 10 validation is still in progress; see [`docs/m3-evaluation.md`](docs/m3-evaluation.md) for the privacy-safe evaluation protocol.
4. **M4 — Windows release (planned):** finalize the PyInstaller onedir package, Windows 10 offline and permission acceptance, and final resource/privacy review. An unsigned CI-built test package is available for early testing.
