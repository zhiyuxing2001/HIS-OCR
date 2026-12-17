# Contributing

Thank you for contributing to HIS-OCR. This project handles hospital reports and has strict offline, portability, and privacy requirements. Please read the constraints below before opening a change.

## Development setup

Requirements:

- Python 3.13
- uv

```bash
uv sync
uv run python -m his_ocr --self-check
uv run python -m his_ocr
```

Before submitting a change, run:

```bash
uv lock --check
uv run ruff check his_ocr tests scripts
uv run ruff format --check his_ocr tests scripts
uv run python -m pytest
uv run python -m his_ocr --self-check
```

Windows-specific behavior must be validated on Windows 10 x64 before release; macOS preview is not a substitute. Use [`docs/windows-smoke.md`](docs/windows-smoke.md) for the M2/M3 desktop smoke test; a passing `windows-latest` CI job is not a substitute for that gate.

On Windows, the portable test package can be built locally with:

```powershell
uv sync --frozen --all-groups
uv run --frozen --all-groups python scripts/package_windows.py
```

The result is `dist/HIS-OCR/`. The CI `Windows x64 test package` job builds the same folder and uploads it as an Actions artifact. These unsigned artifacts are for testing; final Windows 10 acceptance remains a separate gate.

## Ground rules

- Do not add runtime network access, resource downloads, automatic updates, or telemetry.
- Do not add registry access or use QSettings.
- The application must write only below its own `data/` directory. Do not use AppData, ProgramData, or the system temporary directory.
- Do not write screenshots, OCR results, history, or production logs to disk. The desktop preview keeps its current result in memory only. User preferences may be written only to `data/settings.ini` using the settings store.
- Do not commit real patient data. Use synthetic samples or approved de-identified data only.
- Bundle every runtime dependency, model, font, dictionary, and license with the application.
- Bundled third-party runtime assets must be covered by the manifest and pinned by SHA-256. Use `scripts/fetch_assets.py` during development when asset updates are approved.
- Keep OCR resources local. Do not introduce an online service as a fallback.
- Do not import the upstream `rapidocr` package from application runtime code. The trimmed local core lives under `his_ocr/ocr/rapidocr_core/`; use RapidOCR only as a development reference dependency.
- When changing a RapidOCR-derived source file, keep the prominent modification notice and record the source path and changes in [`licenses/rapidocr/MODIFICATIONS.md`](licenses/rapidocr/MODIFICATIONS.md).
- Do not add native file dialogs, Shell icon providers, QStandardPaths, QDesktopServices, QProcess, or subprocess calls to application code. Use the custom local picker in `his_ocr/ui/file_picker.py`.
- Native OS calls and `ctypes` imports must stay under `his_ocr/ui/native/`. Do not call Win32, Carbon, CoreGraphics, or other platform APIs from UI logic, the OCR core, or the report builders.
- Clipboard use is output-only: do not read clipboard images or add clipboard-image recognition.
- UI tests must run with `QT_QPA_PLATFORM=offscreen`, use synthetic images and fake services, and avoid real screen capture or real global-hotkey registration. Changes to screenshot capture, DPI mapping, the file picker, the global shortcut, the dock's click/drag/edge snapping/collapse behavior, the right-click exit/settings menus, taskbar visibility, theme/rounding, settings persistence, report layout/table parsing, or post-recognition delivery also need manual validation on a real desktop; Windows CI alone is not sufficient.
- Use the privacy-safe protocol in [`docs/m3-evaluation.md`](docs/m3-evaluation.md) when evaluating approved de-identified hospital samples; keep source images, expected outputs, and identifiers out of the repository and CI.

## Branching and pull requests

- Keep `main` in a releasable state.
- Use short-lived branches with names such as `feat/lab-result-lines`, `fix/screenshot-capture`, or `chore/update-dependencies`.
- Keep pull requests focused on one concern and describe both the change and the validation performed.
- Use the pull-request template and complete every relevant checklist item.
- Do not include real patient information in a pull request, issue, log, or screenshot.

## Commit messages

Use the Conventional Commits format:

```text
<type>(optional-scope): <short imperative summary>

<optional body explaining why the change is needed>
```

Allowed types include `feat`, `fix`, `docs`, `test`, `refactor`, `chore`, `build`, and `ci`.

- Write commit messages in English.
- Use the imperative mood in the subject line.
- Keep the subject line at or below 72 characters.
- Keep commits focused; do not mix unrelated changes.
- Reference an issue when one exists.

## Dependencies and assets

- Change dependency constraints only for a concrete reason and keep macOS and Windows on the same resolved versions.
- Commit both `pyproject.toml` and `uv.lock` when dependencies change.
- Runtime dependencies must stay trimmed; development-only packages such as `rapidocr` belong in the dev group and must not be imported by the application runtime.
- When adding or replacing an asset, update the pinned hash, source, version, and license fields in `assets/manifest.ini`, and update the asset tests.
- Do not edit verified binaries by hand. Re-fetch them from the recorded source instead.
- Preserve third-party license files and attribution.

## Documentation language

Repository documentation, commit messages, and pull-request descriptions are written in English. Application-facing text for hospital users is intended to be Simplified Chinese, so those strings should remain in Simplified Chinese unless a change explicitly covers localization.
