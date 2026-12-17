from __future__ import annotations

from his_ocr.settings import AppSettings, PageTheme
from his_ocr.ui.settings_dialog import SettingsDialog


def test_settings_dialog_reflects_current_settings(qtbot) -> None:
    dialog = SettingsDialog(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=True,
            page_theme=PageTheme.BLUE,
            rounded_corners=False,
            auto_collapse=False,
            completion_sound=True,
            pause_auto_copy_on_warnings=False,
        )
    )
    qtbot.addWidget(dialog)

    assert not dialog._show_window_checkbox.isChecked()
    assert dialog._auto_copy_checkbox.isChecked()
    assert dialog._page_theme_buttons[PageTheme.BLUE].isChecked()
    assert not dialog._rounded_corners_checkbox.isChecked()
    assert not dialog._auto_collapse_checkbox.isChecked()
    assert dialog._completion_sound_checkbox.isChecked()
    assert not dialog._pause_auto_copy_checkbox.isChecked()
    assert dialog.settings() == AppSettings(
        show_window_after_recognition=False,
        auto_copy_after_recognition=True,
        page_theme=PageTheme.BLUE,
        rounded_corners=False,
        auto_collapse=False,
        completion_sound=True,
        pause_auto_copy_on_warnings=False,
    )


def test_settings_dialog_returns_changed_settings(qtbot) -> None:
    dialog = SettingsDialog(AppSettings())
    qtbot.addWidget(dialog)

    dialog._show_window_checkbox.setChecked(False)
    dialog._auto_copy_checkbox.setChecked(True)
    dialog._page_theme_buttons[PageTheme.WARM].click()
    dialog._rounded_corners_checkbox.setChecked(False)
    dialog._auto_collapse_checkbox.setChecked(False)
    dialog._completion_sound_checkbox.setChecked(True)
    dialog._pause_auto_copy_checkbox.setChecked(False)

    assert dialog.settings() == AppSettings(
        show_window_after_recognition=False,
        auto_copy_after_recognition=True,
        page_theme=PageTheme.WARM,
        rounded_corners=False,
        auto_collapse=False,
        completion_sound=True,
        pause_auto_copy_on_warnings=False,
    )


def test_settings_dialog_can_restore_defaults(qtbot) -> None:
    dialog = SettingsDialog(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=True,
            page_theme=PageTheme.WARM,
            rounded_corners=False,
            auto_collapse=False,
            completion_sound=True,
            pause_auto_copy_on_warnings=False,
        )
    )
    qtbot.addWidget(dialog)

    dialog._restore_button.click()

    assert dialog.settings() == AppSettings()
