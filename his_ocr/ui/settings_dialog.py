"""Settings dialog for recognition delivery, appearance, and window behavior."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..settings import (
    DEFAULT_PAGE_THEME,
    PAGE_THEME_COLORS,
    PAGE_THEME_DISPLAY_NAMES,
    AppSettings,
    PageTheme,
)

_SETTINGS_STYLE = """
QDialog {
    background-color: #FFFFFF;
}
QGroupBox {
    border: 1px solid #D6E2FA;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 8px;
    color: #1D4ED8;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    left: 10px;
    padding: 0 4px;
}
QLabel {
    color: #1F2937;
}
QLabel#settingsHint {
    color: #7A869A;
    font-size: 9pt;
}
QPushButton#settingsChoice {
    background-color: #FFFFFF;
    border: 1px solid #C9D8F5;
    border-radius: 8px;
    padding: 7px 10px;
    color: #1F2937;
}
QPushButton#settingsChoice:hover {
    background-color: #F7FAFF;
    border-color: #7FA7F7;
}
QPushButton#settingsChoice:checked {
    background-color: #E8F1FF;
    border: 2px solid #2F6FED;
    color: #1D4ED8;
    font-weight: 600;
}
QCheckBox {
    color: #1F2937;
    spacing: 8px;
}
QPushButton#secondaryButton {
    background-color: #FFFFFF;
    border: 1px solid #C9D8F5;
    border-radius: 8px;
    padding: 7px 14px;
    color: #1F2937;
}
QPushButton#secondaryButton:hover {
    background-color: #F7FAFF;
}
QPushButton#primaryButton {
    background-color: #2F6FED;
    border: none;
    border-radius: 8px;
    padding: 8px 18px;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#primaryButton:hover {
    background-color: #245BCC;
}
"""


class SettingsDialog(QDialog):
    def __init__(self, settings: AppSettings, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("设置")
        self.setModal(True)
        self.setMinimumWidth(480)
        self.setSizeGripEnabled(False)

        self._page_theme_buttons: dict[PageTheme, QPushButton] = {}
        self._build_ui()
        self.setStyleSheet(_SETTINGS_STYLE)
        self._load(settings)

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 14, 18, 16)
        layout.setSpacing(12)

        action_group = QGroupBox("识别后", self)
        action_layout = QVBoxLayout(action_group)
        action_layout.setContentsMargins(12, 14, 12, 12)
        action_layout.setSpacing(10)
        self._show_window_checkbox = QCheckBox("显示窗口", action_group)
        self._show_window_checkbox.setToolTip(
            "识别成功后展开窗口；取消后识别完成时会收起窗口"
        )
        self._auto_copy_checkbox = QCheckBox("自动复制到剪贴板", action_group)
        self._auto_copy_checkbox.setToolTip("识别成功后自动复制纯文本结果")
        action_layout.addWidget(self._show_window_checkbox)
        action_layout.addWidget(self._auto_copy_checkbox)
        action_hint = QLabel(
            "两项可同时勾选；取消“显示窗口”后，识别完成时会收起窗口。\n"
            "两项都不勾选时只保留识别结果。",
            action_group,
        )
        action_hint.setObjectName("settingsHint")
        action_hint.setWordWrap(True)
        action_layout.addWidget(action_hint)
        layout.addWidget(action_group)

        quality_group = QGroupBox("识别质量", self)
        quality_layout = QVBoxLayout(quality_group)
        quality_layout.setContentsMargins(12, 14, 12, 12)
        quality_layout.setSpacing(10)
        self._pause_auto_copy_checkbox = QCheckBox(
            "有识别提示时暂停自动复制",
            quality_group,
        )
        self._pause_auto_copy_checkbox.setToolTip(
            "暂停自动复制并展开窗口显示提示，避免不确定结果被静默复制"
        )
        quality_layout.addWidget(self._pause_auto_copy_checkbox)
        quality_hint = QLabel(
            "暂停时会展开窗口显示识别提示，不写入剪贴板。",
            quality_group,
        )
        quality_hint.setObjectName("settingsHint")
        quality_hint.setWordWrap(True)
        quality_layout.addWidget(quality_hint)
        layout.addWidget(quality_group)

        appearance_group = QGroupBox("外观", self)
        appearance_layout = QVBoxLayout(appearance_group)
        appearance_layout.setContentsMargins(12, 14, 12, 12)
        appearance_layout.setSpacing(10)
        page_color_label = QLabel("页面颜色", appearance_group)
        appearance_layout.addWidget(page_color_label)
        page_color_layout = QHBoxLayout()
        page_color_layout.setSpacing(8)
        color_buttons = QButtonGroup(self)
        color_buttons.setExclusive(True)
        for theme in PageTheme:
            button = self._choice_button(
                PAGE_THEME_DISPLAY_NAMES[theme],
                appearance_group,
                icon=self._color_icon(PAGE_THEME_COLORS[theme]),
            )
            color_buttons.addButton(button)
            self._page_theme_buttons[theme] = button
            page_color_layout.addWidget(button, 1)
        appearance_layout.addLayout(page_color_layout)
        self._rounded_corners_checkbox = QCheckBox("界面圆角", appearance_group)
        self._rounded_corners_checkbox.setToolTip("关闭后主窗口和控件使用直角")
        appearance_layout.addWidget(self._rounded_corners_checkbox)
        layout.addWidget(appearance_group)

        behavior_group = QGroupBox("窗口行为", self)
        behavior_layout = QVBoxLayout(behavior_group)
        behavior_layout.setContentsMargins(12, 14, 12, 12)
        behavior_layout.setSpacing(10)
        self._auto_collapse_checkbox = QCheckBox("鼠标移开后自动收起", behavior_group)
        self._auto_collapse_checkbox.setToolTip("关闭后需要点击右上角 × 收起")
        self._completion_sound_checkbox = QCheckBox("识别完成后提示音", behavior_group)
        self._completion_sound_checkbox.setToolTip("识别成功后播放系统提示音")
        behavior_layout.addWidget(self._auto_collapse_checkbox)
        behavior_layout.addWidget(self._completion_sound_checkbox)
        layout.addWidget(behavior_group)

        hint = QLabel("设置保存在应用目录的 data/settings.ini。", self)
        hint.setObjectName("settingsHint")
        layout.addWidget(hint)

        buttons = QHBoxLayout()
        buttons.setSpacing(8)
        self._restore_button = QPushButton("恢复默认", self)
        self._restore_button.setObjectName("secondaryButton")
        self._restore_button.clicked.connect(self._restore_defaults)
        buttons.addWidget(self._restore_button)
        buttons.addStretch(1)
        cancel_button = QPushButton("取消", self)
        cancel_button.setObjectName("secondaryButton")
        cancel_button.clicked.connect(self.reject)
        buttons.addWidget(cancel_button)
        save_button = QPushButton("保存", self)
        save_button.setObjectName("primaryButton")
        save_button.setDefault(True)
        save_button.clicked.connect(self.accept)
        buttons.addWidget(save_button)
        layout.addLayout(buttons)

    @staticmethod
    def _choice_button(
        text: str,
        parent: QWidget,
        *,
        icon: QIcon | None = None,
    ) -> QPushButton:
        button = QPushButton(text, parent)
        button.setObjectName("settingsChoice")
        button.setCheckable(True)
        if icon is not None:
            button.setIcon(icon)
        return button

    @staticmethod
    def _color_icon(color: str) -> QIcon:
        pixmap = QPixmap(18, 18)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor("#C9D8F5"), 1))
        painter.setBrush(QColor(color))
        painter.drawRoundedRect(1, 1, 16, 16, 4, 4)
        painter.end()
        return QIcon(pixmap)

    def _load(self, settings: AppSettings) -> None:
        self._show_window_checkbox.setChecked(settings.show_window_after_recognition)
        self._auto_copy_checkbox.setChecked(settings.auto_copy_after_recognition)
        for theme, button in self._page_theme_buttons.items():
            button.setChecked(theme is settings.page_theme)
        self._rounded_corners_checkbox.setChecked(settings.rounded_corners)
        self._auto_collapse_checkbox.setChecked(settings.auto_collapse)
        self._completion_sound_checkbox.setChecked(settings.completion_sound)
        self._pause_auto_copy_checkbox.setChecked(settings.pause_auto_copy_on_warnings)

    def _restore_defaults(self) -> None:
        self._load(AppSettings())

    def settings(self) -> AppSettings:
        theme = next(
            (
                key
                for key, button in self._page_theme_buttons.items()
                if button.isChecked()
            ),
            DEFAULT_PAGE_THEME,
        )
        return AppSettings(
            show_window_after_recognition=self._show_window_checkbox.isChecked(),
            auto_copy_after_recognition=self._auto_copy_checkbox.isChecked(),
            page_theme=theme,
            rounded_corners=self._rounded_corners_checkbox.isChecked(),
            auto_collapse=self._auto_collapse_checkbox.isChecked(),
            completion_sound=self._completion_sound_checkbox.isChecked(),
            pause_auto_copy_on_warnings=self._pause_auto_copy_checkbox.isChecked(),
        )
