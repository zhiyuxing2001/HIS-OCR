## Summary

<!-- What changed and why? -->

## Validation

- [ ] `uv lock --check`
- [ ] `uv run ruff check his_ocr tests scripts`
- [ ] `uv run ruff format --check his_ocr tests scripts`
- [ ] `uv run python -m pytest`
- [ ] `uv run python -m his_ocr --self-check`
- [ ] Windows behavior verified where applicable (describe the environment below)

## Offline and privacy checklist

- [ ] No runtime network access, downloads, automatic updates, or telemetry added
- [ ] No registry access or writes outside the application `data/` directory added
- [ ] No real patient data, identifiers, or production screenshots included
- [ ] New or changed third-party offline assets are pinned, hashed, licensed, and recorded in `assets/manifest.ini`
- [ ] Application runtime code does not import the upstream `rapidocr` package; vendor modifications are recorded in `licenses/rapidocr/MODIFICATIONS.md`
- [ ] UI code does not use native file dialogs, Shell providers, QStandardPaths, QDesktopServices, QProcess, subprocess calls, or QSettings
- [ ] Screenshots, OCR results, and history remain in memory; no hidden disk persistence was added
- [ ] Any new user preference is confined to `data/settings.ini` and contains no report content
- [ ] Report-layout changes preserve content, emit warnings for ambiguous rows, and do not infer clinical values, units, or flags
- [ ] Native OS calls and `ctypes` remain under `his_ocr/ui/native/`

## UI validation

- [ ] Offscreen `pytest-qt` UI tests cover the changed behavior
- [ ] No real screen capture or global-hotkey registration is required by automated tests
- [ ] Manual desktop validation was performed for screenshot capture, DPI behavior, the local picker, the global hotkey, the click/drag/collapse dock, taskbar visibility, settings, report layout/table parsing, warning guard, or post-recognition delivery when those paths changed
- [ ] Windows 10 smoke checklist in `docs/windows-smoke.md` was run or explicitly marked pending

## Notes

<!-- Platform-specific validation, follow-up work, or open questions. -->
