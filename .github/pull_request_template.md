## Summary

<!-- What changed and why? -->

## Validation

- [ ] `uv run ruff check his_ocr tests scripts`
- [ ] `uv run ruff format --check his_ocr tests scripts`
- [ ] `uv run python -m pytest`
- [ ] `uv run python -m his_ocr --self-check`
- [ ] Windows behavior verified where applicable (describe the environment below)

## Offline and privacy checklist

- [ ] No runtime network access, downloads, automatic updates, or telemetry added
- [ ] No registry access or writes outside the application `data/` directory added
- [ ] No real patient data, identifiers, or production screenshots included
- [ ] New or changed offline assets are pinned, hashed, licensed, and recorded in `assets/manifest.ini`

## Notes

<!-- Platform-specific validation, follow-up work, or open questions. -->
