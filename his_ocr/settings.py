"""User preferences persisted under the portable data directory."""

from __future__ import annotations

import configparser
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

SETTINGS_SECTION = "ui"


class PageTheme(StrEnum):
    WHITE = "white"
    WARM = "warm"
    GRAY = "gray"
    BLUE = "blue"


PAGE_THEME_DISPLAY_NAMES: dict[PageTheme, str] = {
    PageTheme.WHITE: "白色",
    PageTheme.WARM: "暖白",
    PageTheme.GRAY: "浅灰",
    PageTheme.BLUE: "浅蓝",
}

PAGE_THEME_COLORS: dict[PageTheme, str] = {
    PageTheme.WHITE: "#FFFFFF",
    PageTheme.WARM: "#FBF7EC",
    PageTheme.GRAY: "#F2F4F7",
    PageTheme.BLUE: "#EEF5FF",
}

DEFAULT_PAGE_THEME = PageTheme.WHITE


@dataclass(frozen=True, slots=True)
class AppSettings:
    show_window_after_recognition: bool = True
    auto_copy_after_recognition: bool = False
    page_theme: PageTheme = DEFAULT_PAGE_THEME
    rounded_corners: bool = True
    auto_collapse: bool = True
    completion_sound: bool = False
    pause_auto_copy_on_warnings: bool = True


class SettingsError(RuntimeError):
    """Raised when preferences cannot be written."""


def _parse_bool(value: str, fallback: bool) -> bool:
    normalized = value.strip().casefold()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return fallback


class SettingsStore:
    """Read and write the application's small INI preference file."""

    def __init__(self, path: Path) -> None:
        self.path = Path(path)

    def load(self) -> AppSettings:
        defaults = AppSettings()
        if not self.path.is_file():
            return defaults

        parser = configparser.ConfigParser(interpolation=None)
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                parser.read_file(handle)
        except (OSError, UnicodeError, configparser.Error):
            return defaults

        def get(key: str, fallback: str) -> str:
            return parser.get(SETTINGS_SECTION, key, fallback=fallback)

        try:
            page_theme = PageTheme(get("page_theme", defaults.page_theme.value))
        except ValueError:
            page_theme = defaults.page_theme

        return AppSettings(
            show_window_after_recognition=_parse_bool(
                get(
                    "show_window",
                    str(defaults.show_window_after_recognition).lower(),
                ),
                defaults.show_window_after_recognition,
            ),
            auto_copy_after_recognition=_parse_bool(
                get(
                    "auto_copy",
                    str(defaults.auto_copy_after_recognition).lower(),
                ),
                defaults.auto_copy_after_recognition,
            ),
            page_theme=page_theme,
            rounded_corners=_parse_bool(
                get("rounded_corners", str(defaults.rounded_corners).lower()),
                defaults.rounded_corners,
            ),
            auto_collapse=_parse_bool(
                get("auto_collapse", str(defaults.auto_collapse).lower()),
                defaults.auto_collapse,
            ),
            completion_sound=_parse_bool(
                get("completion_sound", str(defaults.completion_sound).lower()),
                defaults.completion_sound,
            ),
            pause_auto_copy_on_warnings=_parse_bool(
                get(
                    "pause_auto_copy_on_warnings",
                    str(defaults.pause_auto_copy_on_warnings).lower(),
                ),
                defaults.pause_auto_copy_on_warnings,
            ),
        )

    def save(self, settings: AppSettings) -> None:
        text = (
            f"[{SETTINGS_SECTION}]\n"
            f"show_window = {str(settings.show_window_after_recognition).lower()}\n"
            f"auto_copy = {str(settings.auto_copy_after_recognition).lower()}\n"
            f"page_theme = {settings.page_theme.value}\n"
            f"rounded_corners = {str(settings.rounded_corners).lower()}\n"
            f"auto_collapse = {str(settings.auto_collapse).lower()}\n"
            f"completion_sound = {str(settings.completion_sound).lower()}\n"
            "pause_auto_copy_on_warnings = "
            f"{str(settings.pause_auto_copy_on_warnings).lower()}\n"
        )
        temp_path = self.path.with_name(f".{self.path.name}.tmp")
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp_path.write_text(text, encoding="utf-8")
            temp_path.replace(self.path)
        except OSError as exc:
            try:
                temp_path.unlink()
            except OSError:
                pass
            raise SettingsError(f"无法保存设置：{exc}") from exc
