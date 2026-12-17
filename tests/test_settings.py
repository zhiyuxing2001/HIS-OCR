from __future__ import annotations

from pathlib import Path

from his_ocr.settings import AppSettings, PageTheme, SettingsStore


def test_settings_store_defaults_when_file_is_missing(tmp_path: Path) -> None:
    store = SettingsStore(tmp_path / "data" / "settings.ini")

    assert store.load() == AppSettings()


def test_settings_store_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "data" / "settings.ini"
    store = SettingsStore(path)
    settings = AppSettings(
        show_window_after_recognition=False,
        auto_copy_after_recognition=True,
        page_theme=PageTheme.BLUE,
        rounded_corners=False,
        auto_collapse=False,
        completion_sound=True,
        pause_auto_copy_on_warnings=False,
    )

    store.save(settings)

    assert store.load() == settings
    assert not path.with_name(f".{path.name}.tmp").exists()


def test_settings_store_falls_back_for_invalid_values(tmp_path: Path) -> None:
    path = tmp_path / "settings.ini"
    path.write_text(
        "[ui]\n"
        "show_window = invalid\n"
        "auto_copy = true\n"
        "page_theme = neon\n"
        "rounded_corners = maybe\n"
        "auto_collapse = false\n"
        "completion_sound = true\n"
        "pause_auto_copy_on_warnings = maybe\n",
        encoding="utf-8",
    )

    settings = SettingsStore(path).load()

    assert settings.show_window_after_recognition is True
    assert settings.auto_copy_after_recognition is True
    assert settings.page_theme is PageTheme.WHITE
    assert settings.rounded_corners is True
    assert settings.auto_collapse is False
    assert settings.completion_sound is True
    assert settings.pause_auto_copy_on_warnings is True
