# Contributing

Thank you for contributing to HIS-OCR. This project handles hospital reports and has strict offline, portability, and privacy requirements. Please read the constraints below before opening a change.

## Development setup

Requirements:

- Python 3.13
- uv

```bash
uv sync
uv run python -m his_ocr --self-check
```

Before submitting a change, run:

```bash
uv run ruff check his_ocr tests scripts
uv run ruff format --check his_ocr tests scripts
uv run python -m pytest
uv run python -m his_ocr --self-check
```

Windows-specific behavior must be validated on Windows 10 x64 before release; macOS preview is not a substitute.

## Ground rules

- Do not add runtime network access, resource downloads, automatic updates, or telemetry.
- Do not add registry access or use QSettings.
- The application must write only below its own `data/` directory. Do not use AppData, ProgramData, or the system temporary directory.
- Do not commit real patient data. Use synthetic samples or approved de-identified data only.
- Bundle every runtime dependency, model, font, dictionary, and license with the application.
- Runtime assets must be covered by the manifest and pinned by SHA-256. Use `scripts/fetch_assets.py` during development when asset updates are approved.
- Keep OCR resources local. Do not introduce an online service as a fallback.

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
- When adding or replacing an asset, update the pinned hash, source, version, and license fields in `assets/manifest.ini`, and update the asset tests.
- Do not edit verified binaries by hand. Re-fetch them from the recorded source instead.
- Preserve third-party license files and attribution.

## Documentation language

Repository documentation, commit messages, and pull-request descriptions are written in English. Application-facing text for hospital users is intended to be Simplified Chinese, so those strings should remain in Simplified Chinese unless a change explicitly covers localization.
