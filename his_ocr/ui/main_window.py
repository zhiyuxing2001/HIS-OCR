"""Auto-hiding edge dock containing the floating HIS-OCR controls."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from string import Template

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QCloseEvent, QCursor, QGuiApplication
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from ..modes import (
    DEFAULT_INPUT_SOURCE,
    DEFAULT_MODE,
    INPUT_SOURCE_DISPLAY_NAMES,
    MODE_DISPLAY_NAMES,
    InputSource,
    RecognitionMode,
)
from ..report.types import ReportWarning
from ..settings import (
    PAGE_THEME_COLORS,
    AppSettings,
    SettingsError,
    SettingsStore,
)
from .settings_dialog import SettingsDialog

EXPANDED_WINDOW_SIZE = QSize(380, 560)
VERTICAL_TAB_SIZE = QSize(44, 128)
HORIZONTAL_TAB_SIZE = QSize(128, 44)
EXPANDED_POINTER_MARGIN = 4
VISIBILITY_POLL_INTERVAL_MS = 80
COLLAPSE_DELAY_MS = 500

_STYLE_TEMPLATE = Template("""
QWidget#panel {
    background-color: $page_color;
    border: 2px solid #2F6FED;
    border-radius: $window_radius;
}
QWidget#collapsedPage, QWidget#expandedPage {
    background-color: transparent;
}
QLabel {
    color: #1F2937;
    background-color: transparent;
}
QLabel#titleLabel {
    color: #1D4ED8;
    font-weight: 700;
}
QLabel#statusLabel {
    color: #6B7280;
}
QLabel#tabTitle {
    color: #1D4ED8;
    font-weight: 700;
}
QLabel#tabChevron {
    color: #2F6FED;
    font-weight: 700;
    font-size: 18px;
}
QLabel#currentSourceLabel {
    color: #6B7280;
}
QLabel#hotkeyLabel {
    color: #7A869A;
    font-size: 9pt;
}
QPushButton#modeButton {
    background-color: #FFFFFF;
    border: 2px solid #D6E2FA;
    border-radius: $control_radius;
    padding: 9px 8px;
    color: #1F2937;
    min-height: 22px;
    font-weight: 600;
}
QPushButton#modeButton:hover {
    background-color: #F7FAFF;
    border-color: #7FA7F7;
}
QPushButton#modeButton:checked {
    background-color: #E8F1FF;
    border-color: #2F6FED;
    color: #1D4ED8;
}
QPushButton#modeButton:disabled {
    background-color: #F8FAFC;
    border-color: #E5E7EB;
    color: #9CA3AF;
}
QPushButton#sourceTab {
    background-color: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    padding: 6px 10px;
    color: #6B7280;
    min-height: 20px;
}
QPushButton#sourceTab:hover {
    color: #1D4ED8;
}
QPushButton#sourceTab:checked {
    color: #1D4ED8;
    border-bottom: 2px solid #2F6FED;
    font-weight: 600;
}
QPushButton#sourceTab:disabled {
    color: #9CA3AF;
    border-bottom-color: #E5E7EB;
}
QPushButton#actionButton {
    background-color: #2F6FED;
    border: none;
    border-radius: $control_radius;
    padding: 9px 12px;
    color: #FFFFFF;
    font-weight: 600;
}
QPushButton#actionButton:hover {
    background-color: #245BCC;
}
QPushButton#actionButton:pressed {
    background-color: #1C4AA8;
}
QPushButton#actionButton:disabled {
    background-color: #BFD4FF;
    color: #F8FAFC;
}
QPushButton#copyButton {
    background-color: #FFFFFF;
    border: 1px solid #2F6FED;
    border-radius: $control_radius;
    padding: 6px 12px;
    color: #1D4ED8;
}
QPushButton#copyButton:hover {
    background-color: #EFF5FF;
}
QPushButton#copyButton:disabled {
    border-color: #D1D5DB;
    color: #9CA3AF;
}
QPushButton#closeButton {
    background-color: transparent;
    border: none;
    color: #6B7280;
    font-size: 18px;
    padding: 0px;
}
QPushButton#closeButton:hover {
    color: #1D4ED8;
    background-color: #EFF5FF;
    border-radius: $small_radius;
}
QPushButton#warningButton {
    background-color: transparent;
    border: none;
    color: #B45309;
    padding: 2px 0px;
}
QPushButton#warningButton:hover {
    color: #78350F;
}
QPlainTextEdit#resultEditor {
    background-color: #FFFFFF;
    border: 1px solid #D6E2FA;
    border-radius: $control_radius;
    padding: 6px;
    color: #111827;
    selection-background-color: #BFD4FF;
}
QPlainTextEdit#resultEditor:disabled {
    background-color: #F8FAFC;
    color: #9CA3AF;
    border-color: #E5E7EB;
}
""")

_CONTEXT_MENU_TEMPLATE = Template("""
QMenu {
    background-color: #FFFFFF;
    border: 1px solid #C9D8F5;
    border-radius: $menu_radius;
    padding: 4px;
}
QMenu::item {
    padding: 6px 22px;
    color: #1F2937;
}
QMenu::item:selected {
    background-color: #E8F1FF;
    color: #1D4ED8;
}
""")


def _style_sheet(settings: AppSettings) -> str:
    radius = settings.rounded_corners
    return _STYLE_TEMPLATE.substitute(
        page_color=PAGE_THEME_COLORS[settings.page_theme],
        window_radius="16px" if radius else "0px",
        control_radius="8px" if radius else "0px",
        small_radius="7px" if radius else "0px",
    )


def _context_menu_style(rounded_corners: bool) -> str:
    return _CONTEXT_MENU_TEMPLATE.substitute(
        menu_radius="6px" if rounded_corners else "0px"
    )


def is_vertical_edge(edge: Qt.Edge) -> bool:
    return edge in (Qt.Edge.LeftEdge, Qt.Edge.RightEdge)


def tab_size_for_edge(edge: Qt.Edge) -> QSize:
    return VERTICAL_TAB_SIZE if is_vertical_edge(edge) else HORIZONTAL_TAB_SIZE


def nearest_dock_edge(available: QRect, point: QPoint) -> Qt.Edge:
    distances = (
        (abs(point.x() - available.x()), Qt.Edge.LeftEdge),
        (
            abs(point.x() - (available.x() + available.width() - 1)),
            Qt.Edge.RightEdge,
        ),
        (abs(point.y() - available.y()), Qt.Edge.TopEdge),
        (
            abs(point.y() - (available.y() + available.height() - 1)),
            Qt.Edge.BottomEdge,
        ),
    )
    return min(distances, key=lambda item: item[0])[1]


def docked_geometry(
    available: QRect,
    size: QSize,
    *,
    edge: Qt.Edge = Qt.Edge.RightEdge,
    anchor: int | None = None,
) -> QRect:
    """Place a panel flush against an edge and centered on the anchor."""
    width = max(1, min(size.width(), available.width()))
    height = max(1, min(size.height(), available.height()))
    if is_vertical_edge(edge):
        if anchor is None:
            anchor = available.y() + available.height() // 2
        top = min(
            max(anchor - height // 2, available.y()),
            available.y() + available.height() - height,
        )
        x = (
            available.x()
            if edge == Qt.Edge.LeftEdge
            else available.x() + available.width() - width
        )
        return QRect(x, top, width, height)
    if anchor is None:
        anchor = available.x() + available.width() // 2
    left = min(
        max(anchor - width // 2, available.x()),
        available.x() + available.width() - width,
    )
    y = (
        available.y()
        if edge == Qt.Edge.TopEdge
        else available.y() + available.height() - height
    )
    return QRect(left, y, width, height)


def clamped_dock_anchor(available: QRect, edge: Qt.Edge, anchor: int) -> int:
    if is_vertical_edge(edge):
        extent = min(tab_size_for_edge(edge).height(), available.height())
        lower = available.y() + extent // 2
        upper = available.y() + available.height() - extent + extent // 2
        return min(max(anchor, lower), upper)
    extent = min(tab_size_for_edge(edge).width(), available.width())
    lower = available.x() + extent // 2
    upper = available.x() + available.width() - extent + extent // 2
    return min(max(anchor, lower), upper)


class _CollapsedTab(QWidget):
    clicked = Signal()
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal()
    context_menu_requested = Signal(QPoint)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._press_position: QPoint | None = None
        self._dragging = False

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_position = event.globalPosition().toPoint()
            self._dragging = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if self._press_position is None:
            super().mouseMoveEvent(event)
            return
        current = event.globalPosition().toPoint()
        if (
            not self._dragging
            and (current - self._press_position).manhattanLength()
            >= QApplication.startDragDistance()
        ):
            self._dragging = True
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit(self._press_position)
        if self._dragging:
            self.drag_moved.emit(current)
        event.accept()

    def mouseReleaseEvent(self, event) -> None:
        if (
            event.button() == Qt.MouseButton.LeftButton
            and self._press_position is not None
        ):
            was_dragging = self._dragging
            self._press_position = None
            self._dragging = False
            self.setCursor(Qt.CursorShape.PointingHandCursor)
            if was_dragging:
                self.drag_finished.emit()
            else:
                self.clicked.emit()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event) -> None:
        self.context_menu_requested.emit(event.globalPos())
        event.accept()


class MainWindow(QWidget):
    source_selected = Signal(object)
    mode_selected = Signal(object)
    action_requested = Signal()
    copy_requested = Signal()

    def __init__(
        self,
        *,
        auto_hide: bool = True,
        settings: AppSettings | None = None,
        settings_store: SettingsStore | None = None,
    ) -> None:
        super().__init__()
        self._settings = settings or AppSettings()
        self._settings_store = settings_store
        self._source = DEFAULT_INPUT_SOURCE
        self._mode = DEFAULT_MODE
        self._engine_ready = False
        self._busy = False
        self._has_result = False
        self._warnings: tuple[ReportWarning, ...] = ()
        self._close_handler: Callable[[], bool] | None = None

        self._auto_hide = auto_hide
        self._collapsed = auto_hide
        self._closing = False
        self._cursor_position_provider: Callable[[], QPoint] | None = None
        self._dock_edge = Qt.Edge.RightEdge
        self._dock_anchor = self._available_geometry().center().y()
        self._drag_start_cursor: QPoint | None = None
        self._drag_start_geometry: QRect | None = None
        self._hold_for_result = False

        self.setWindowTitle("HIS-OCR")
        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_QuitOnClose, True)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow, True)

        self._message_timer = QTimer(self)
        self._message_timer.setSingleShot(True)
        self._message_timer.timeout.connect(self.clear_message)

        self._visibility_timer = QTimer(self)
        self._visibility_timer.setInterval(VISIBILITY_POLL_INTERVAL_MS)
        self._visibility_timer.timeout.connect(self._poll_auto_hide)
        self._collapse_timer = QTimer(self)
        self._collapse_timer.setSingleShot(True)
        self._collapse_timer.timeout.connect(self._collapse_if_allowed)

        self._build_ui()
        self._apply_style()
        self._apply_dock_state()
        self._update_controls()
        self.set_status("正在加载识别引擎…")

    @property
    def source(self) -> InputSource:
        return self._source

    @property
    def mode(self) -> RecognitionMode:
        return self._mode

    @property
    def show_window_after_recognition(self) -> bool:
        return self._settings.show_window_after_recognition

    @property
    def auto_copy_after_recognition(self) -> bool:
        return self._settings.auto_copy_after_recognition

    @property
    def completion_sound(self) -> bool:
        return self._settings.completion_sound

    @property
    def pause_auto_copy_on_warnings(self) -> bool:
        return self._settings.pause_auto_copy_on_warnings

    @property
    def _auto_collapse_enabled(self) -> bool:
        return self._auto_hide and self._settings.auto_collapse

    @property
    def is_collapsed(self) -> bool:
        return self._collapsed

    @property
    def dock_edge(self) -> Qt.Edge:
        return self._dock_edge

    def _build_ui(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)

        self._panel = QWidget(self)
        self._panel.setObjectName("panel")
        self._panel.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        outer.addWidget(self._panel)

        panel_layout = QVBoxLayout(self._panel)
        panel_layout.setContentsMargins(0, 0, 0, 0)
        panel_layout.setSpacing(0)
        panel_layout.setSizeConstraint(QLayout.SizeConstraint.SetNoConstraint)

        self._collapsed_page = _CollapsedTab(self._panel)
        self._collapsed_page.setObjectName("collapsedPage")
        self._collapsed_page.setToolTip("单击展开，拖动可调整贴边位置，右键退出")
        self._collapsed_page.setCursor(Qt.CursorShape.PointingHandCursor)
        self._tab_layout = QGridLayout(self._collapsed_page)
        self._tab_layout.setSpacing(2)
        self._tab_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tab_chevron = QLabel(self._collapsed_page)
        self._tab_chevron.setObjectName("tabChevron")
        self._tab_chevron.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tab_chevron.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        self._tab_title = QLabel("OCR", self._collapsed_page)
        self._tab_title.setObjectName("tabTitle")
        self._tab_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tab_title.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents, True
        )
        self._configure_collapsed_content()
        self._collapsed_page.clicked.connect(self.expand)
        self._collapsed_page.drag_started.connect(self._start_tab_drag)
        self._collapsed_page.drag_moved.connect(self._move_tab_drag)
        self._collapsed_page.drag_finished.connect(self._finish_tab_drag)
        self._collapsed_page.context_menu_requested.connect(self._show_tab_context_menu)

        self._expanded_page = QWidget(self._panel)
        self._expanded_page.setObjectName("expandedPage")
        expanded_layout = QVBoxLayout(self._expanded_page)
        expanded_layout.setContentsMargins(14, 12, 14, 12)
        expanded_layout.setSpacing(8)

        header = QHBoxLayout()
        self._title_label = QLabel("HIS-OCR", self._expanded_page)
        self._title_label.setObjectName("titleLabel")
        title_font = self.font()
        title_font.setBold(True)
        title_font.setPointSizeF(12.0)
        self._title_label.setFont(title_font)
        self._status_label = QLabel(self._expanded_page)
        self._status_label.setObjectName("statusLabel")
        self._status_label.setAlignment(
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
        self._close_button = QPushButton("×", self._expanded_page)
        self._close_button.setObjectName("closeButton")
        self._close_button.setFixedSize(26, 26)
        self._close_button.setToolTip("收起")
        self._close_button.clicked.connect(self.collapse)
        header.addWidget(self._title_label)
        header.addStretch(1)
        header.addWidget(self._status_label)
        header.addWidget(self._close_button)
        expanded_layout.addLayout(header)

        self._mode_buttons: dict[RecognitionMode, QPushButton] = {}
        self._mode_by_id: dict[int, RecognitionMode] = {}
        self._mode_group = QButtonGroup(self)
        self._mode_group.setExclusive(True)
        mode_grid = QGridLayout()
        mode_grid.setContentsMargins(0, 0, 0, 0)
        mode_grid.setHorizontalSpacing(8)
        mode_grid.setVerticalSpacing(8)
        mode_grid.setColumnStretch(0, 1)
        mode_grid.setColumnStretch(1, 1)
        for button_id, mode in enumerate(RecognitionMode):
            button = QPushButton(MODE_DISPLAY_NAMES[mode], self._expanded_page)
            self._configure_mode_button(button)
            self._mode_group.addButton(button, button_id)
            self._mode_buttons[mode] = button
            self._mode_by_id[button_id] = mode
            mode_grid.addWidget(button, button_id // 2, button_id % 2)
        self._mode_group.idClicked.connect(self._on_mode_clicked)
        expanded_layout.addLayout(mode_grid)

        action_row = QHBoxLayout()
        action_row.setSpacing(8)
        self._source_group = QButtonGroup(self)
        self._source_group.setExclusive(True)
        self._source_buttons: dict[InputSource, QPushButton] = {}
        self._source_by_id: dict[int, InputSource] = {}
        for button_id, source in enumerate(
            (InputSource.SCREENSHOT, InputSource.FILE_UPLOAD)
        ):
            button = QPushButton(
                INPUT_SOURCE_DISPLAY_NAMES[source],
                self._expanded_page,
            )
            self._configure_source_tab(button)
            self._source_group.addButton(button, button_id)
            self._source_buttons[source] = button
            self._source_by_id[button_id] = source
            action_row.addWidget(button)
        self._source_group.idClicked.connect(self._on_source_clicked)
        self._screenshot_source_button = self._source_buttons[InputSource.SCREENSHOT]
        self._file_source_button = self._source_buttons[InputSource.FILE_UPLOAD]

        self._action_button = QPushButton("开始识别", self._expanded_page)
        self._action_button.setObjectName("actionButton")
        self._action_button.setFixedHeight(38)
        self._action_button.clicked.connect(self.action_requested)
        action_row.addWidget(self._action_button, 1)
        expanded_layout.addLayout(action_row)

        self._current_result_label = QLabel(self._expanded_page)
        self._current_result_label.setObjectName("currentSourceLabel")
        self._current_result_label.setSizePolicy(
            QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred
        )
        self._current_result_label.setVisible(False)
        self._warning_button = QPushButton(self._expanded_page)
        self._warning_button.setObjectName("warningButton")
        self._warning_button.setVisible(False)
        self._warning_button.clicked.connect(self._show_warnings)
        meta_row = QHBoxLayout()
        meta_row.addWidget(self._current_result_label, 1)
        meta_row.addWidget(self._warning_button)
        expanded_layout.addLayout(meta_row)

        self._message_label = QLabel(self._expanded_page)
        self._message_label.setObjectName("messageLabel")
        self._message_label.setWordWrap(True)
        self._message_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        self._message_label.setVisible(False)
        expanded_layout.addWidget(self._message_label)

        self._editor = QPlainTextEdit(self._expanded_page)
        self._editor.setObjectName("resultEditor")
        self._editor.setPlaceholderText("识别结果将在这里显示")
        self._editor.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self._editor.setMinimumHeight(170)
        self._editor.textChanged.connect(self._on_editor_text_changed)
        expanded_layout.addWidget(self._editor, 1)

        bottom_row = QHBoxLayout()
        self._hotkey_label = QLabel(self._expanded_page)
        self._hotkey_label.setObjectName("hotkeyLabel")
        self._hotkey_label.setTextInteractionFlags(
            Qt.TextInteractionFlag.TextSelectableByMouse
        )
        bottom_row.addWidget(self._hotkey_label, 1)
        self._copy_button = QPushButton("复制文本", self._expanded_page)
        self._copy_button.setObjectName("copyButton")
        self._copy_button.clicked.connect(self.copy_requested)
        bottom_row.addWidget(self._copy_button)
        expanded_layout.addLayout(bottom_row)

        panel_layout.addWidget(self._collapsed_page)
        panel_layout.addWidget(self._expanded_page)

        self.setTabOrder(
            self._mode_buttons[RecognitionMode.GENERAL],
            self._screenshot_source_button,
        )
        self.setTabOrder(self._screenshot_source_button, self._file_source_button)
        self.setTabOrder(self._file_source_button, self._action_button)
        self.setTabOrder(self._action_button, self._editor)
        self.setTabOrder(self._editor, self._copy_button)

        self._screenshot_source_button.setChecked(True)
        self._mode_buttons[self._mode].setChecked(True)

    @staticmethod
    def _configure_mode_button(button: QPushButton) -> None:
        button.setObjectName("modeButton")
        button.setCheckable(True)
        button.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        button.setMinimumHeight(40)

    @staticmethod
    def _configure_source_tab(button: QPushButton) -> None:
        button.setObjectName("sourceTab")
        button.setCheckable(True)
        button.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )
        button.setFixedWidth(64)
        button.setFixedHeight(38)

    def _apply_style(self) -> None:
        self.setStyleSheet(_style_sheet(self._settings))

    def _available_geometry(self) -> QRect:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return QRect(
                0,
                0,
                EXPANDED_WINDOW_SIZE.width(),
                EXPANDED_WINDOW_SIZE.height(),
            )
        return screen.availableGeometry()

    def _configure_collapsed_content(self) -> None:
        layout = self._tab_layout
        layout.removeWidget(self._tab_chevron)
        layout.removeWidget(self._tab_title)
        if is_vertical_edge(self._dock_edge):
            text = "‹" if self._dock_edge == Qt.Edge.RightEdge else "›"
            self._tab_chevron.setText(text)
            layout.setContentsMargins(2, 6, 2, 6)
            layout.setSpacing(4)
            layout.addWidget(
                self._tab_chevron,
                0,
                0,
                alignment=Qt.AlignmentFlag.AlignCenter,
            )
            layout.addWidget(
                self._tab_title,
                1,
                0,
                alignment=Qt.AlignmentFlag.AlignCenter,
            )
        else:
            text = "▾" if self._dock_edge == Qt.Edge.TopEdge else "▴"
            self._tab_chevron.setText(text)
            layout.setContentsMargins(6, 2, 6, 2)
            layout.setSpacing(4)
            layout.addWidget(
                self._tab_title,
                0,
                0,
                alignment=Qt.AlignmentFlag.AlignCenter,
            )
            layout.addWidget(
                self._tab_chevron,
                0,
                1,
                alignment=Qt.AlignmentFlag.AlignCenter,
            )
        layout.invalidate()

    def _apply_dock_state(self) -> None:
        if self._collapsed:
            self._configure_collapsed_content()
        self._collapsed_page.setVisible(self._collapsed)
        self._expanded_page.setVisible(not self._collapsed)
        size = (
            tab_size_for_edge(self._dock_edge)
            if self._collapsed
            else EXPANDED_WINDOW_SIZE
        )
        self.setGeometry(
            docked_geometry(
                self._available_geometry(),
                size,
                edge=self._dock_edge,
                anchor=self._dock_anchor,
            )
        )
        self._collapse_timer.stop()
        if not self._auto_collapse_enabled or self._collapsed:
            self._visibility_timer.stop()
        elif not self._visibility_timer.isActive():
            self._visibility_timer.start()

    def expand(self) -> None:
        if not self._collapsed:
            return
        self._collapsed = False
        self._apply_dock_state()

    def collapse(self) -> None:
        if self._collapsed:
            return
        self._collapsed = True
        self._hold_for_result = False
        self._apply_dock_state()

    def present_result(self) -> None:
        """Open and keep the panel visible until the pointer enters it."""
        self._collapse_timer.stop()
        if self._auto_collapse_enabled:
            self._hold_for_result = True
        if self._collapsed:
            self.expand()
        self.raise_()

    def apply_settings(self, settings: AppSettings) -> None:
        previous = self._settings
        self._settings = settings
        if (
            previous.page_theme is not settings.page_theme
            or previous.rounded_corners != settings.rounded_corners
        ):
            self._apply_style()
        if previous.auto_collapse != settings.auto_collapse:
            self._sync_auto_collapse()

    def _sync_auto_collapse(self) -> None:
        if not self._auto_collapse_enabled:
            self._visibility_timer.stop()
            self._collapse_timer.stop()
            self._hold_for_result = False
        elif not self._collapsed and not self._visibility_timer.isActive():
            self._visibility_timer.start()

    def _edit_settings(self) -> None:
        dialog = SettingsDialog(self._settings, self)
        self._center_dialog(dialog)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        self.apply_settings(dialog.settings())
        if self._settings_store is not None:
            try:
                self._settings_store.save(self._settings)
            except SettingsError as exc:
                QMessageBox.warning(self, "设置", str(exc))

    def _center_dialog(self, dialog: QDialog) -> None:
        screen = self.screen() or QGuiApplication.primaryScreen()
        if screen is None:
            return
        dialog.adjustSize()
        available = screen.availableGeometry()
        frame = dialog.frameGeometry()
        frame.moveCenter(available.center())
        dialog.move(frame.topLeft())

    def _start_tab_drag(self, press_position: QPoint) -> None:
        if not self._collapsed:
            return
        self._drag_start_cursor = press_position
        self._drag_start_geometry = self.geometry()
        self._visibility_timer.stop()
        self._collapse_timer.stop()

    def _move_tab_drag(self, current_position: QPoint) -> None:
        if self._drag_start_cursor is None or self._drag_start_geometry is None:
            return
        delta = current_position - self._drag_start_cursor
        available = self._available_geometry()
        width = self.width()
        height = self.height()
        left = min(
            max(self._drag_start_geometry.x() + delta.x(), available.x()),
            available.x() + available.width() - width,
        )
        top = min(
            max(self._drag_start_geometry.y() + delta.y(), available.y()),
            available.y() + available.height() - height,
        )
        self.move(left, top)

    def _finish_tab_drag(self) -> None:
        if self._drag_start_cursor is None:
            return
        available = self._available_geometry()
        center = self.geometry().center()
        self._dock_edge = nearest_dock_edge(available, center)
        anchor = center.y() if is_vertical_edge(self._dock_edge) else center.x()
        self._dock_anchor = clamped_dock_anchor(
            available,
            self._dock_edge,
            anchor,
        )
        self._drag_start_cursor = None
        self._drag_start_geometry = None
        self._apply_dock_state()

    def set_cursor_position_provider(
        self,
        provider: Callable[[], QPoint] | None,
    ) -> None:
        self._cursor_position_provider = provider

    def _cursor_position(self) -> QPoint:
        if self._cursor_position_provider is not None:
            return self._cursor_position_provider()
        return QCursor.pos()

    def _pointer_in_expanded_window(self, position: QPoint) -> bool:
        return (
            self.geometry()
            .adjusted(
                -EXPANDED_POINTER_MARGIN,
                -EXPANDED_POINTER_MARGIN,
                0,
                EXPANDED_POINTER_MARGIN,
            )
            .contains(position)
        )

    def _poll_auto_hide(self) -> None:
        if (
            not self._auto_collapse_enabled
            or self._collapsed
            or self._closing
            or not self.isVisible()
        ):
            return
        if self._modal_blocking_collapse():
            self._collapse_timer.stop()
            return

        position = self._cursor_position()
        if self._hold_for_result:
            if self._pointer_in_expanded_window(position):
                self._hold_for_result = False
            else:
                self._collapse_timer.stop()
                return
        if self._pointer_in_expanded_window(position) or self._editor.hasFocus():
            self._collapse_timer.stop()
        elif not self._collapse_timer.isActive():
            self._collapse_timer.start(COLLAPSE_DELAY_MS)

    def _collapse_if_allowed(self) -> None:
        if (
            self._closing
            or not self.isVisible()
            or self._modal_blocking_collapse()
            or self._editor.hasFocus()
            or self._pointer_in_expanded_window(self._cursor_position())
            or self._hold_for_result
        ):
            return
        self.collapse()

    @staticmethod
    def _modal_blocking_collapse() -> bool:
        return (
            QApplication.activeModalWidget() is not None
            or QApplication.activePopupWidget() is not None
        )

    def _update_controls(self) -> None:
        selectors_enabled = not self._busy
        for button in self._source_buttons.values():
            button.setEnabled(selectors_enabled)
        for button in self._mode_buttons.values():
            button.setEnabled(selectors_enabled)
        self._action_button.setEnabled(self._engine_ready and not self._busy)

        editable = self._engine_ready and not self._busy and self._has_result
        self._editor.setEnabled(self._has_result)
        self._editor.setReadOnly(not editable)
        self._copy_button.setEnabled(bool(self._editor.toPlainText()))
        self._warning_button.setVisible(bool(self._warnings))

    def _on_source_clicked(self, button_id: int) -> None:
        source = self._source_by_id.get(button_id)
        if source is None or source is self._source:
            return
        self._source = source
        self.source_selected.emit(source)

    def _on_mode_clicked(self, button_id: int) -> None:
        mode = self._mode_by_id.get(button_id)
        if mode is None or mode is self._mode:
            return
        self._mode = mode
        self.mode_selected.emit(mode)

    def _on_editor_text_changed(self) -> None:
        self._copy_button.setEnabled(bool(self._editor.toPlainText()))

    def set_engine_ready(self, ready: bool) -> None:
        self._engine_ready = ready
        self._update_controls()

    def set_busy(self, busy: bool) -> None:
        self._busy = busy
        self._update_controls()

    def set_status(self, text: str) -> None:
        self._status_label.setText(text)

    def set_source(self, source: InputSource) -> None:
        self._source = source
        self._source_buttons[source].setChecked(True)

    def set_mode(self, mode: RecognitionMode) -> None:
        self._mode = mode
        self._mode_buttons[mode].setChecked(True)

    def set_result(self, text: str, *, available: bool = True) -> None:
        self._has_result = available
        self._editor.setPlainText(text if available else "")
        self._update_controls()

    def result_text(self) -> str:
        return self._editor.toPlainText()

    def set_warnings(self, warnings: Sequence[ReportWarning]) -> None:
        self._warnings = tuple(warnings)
        self._warning_button.setText(f"识别提示（{len(self._warnings)}）")
        self._warning_button.setToolTip("查看本次识别产生的提示")
        self._update_controls()

    def set_current_source_label(self, text: str | None) -> None:
        if not text:
            self._current_result_label.clear()
            self._current_result_label.setVisible(False)
            self._current_result_label.setToolTip("")
            return
        self._current_result_label.setText(text)
        self._current_result_label.setToolTip(text)
        self._current_result_label.setVisible(True)

    def set_hotkey_hint(
        self,
        text: str,
        *,
        warning: bool = False,
        tooltip: str = "",
    ) -> None:
        self._hotkey_label.setText(text)
        self._hotkey_label.setToolTip(tooltip)
        self._hotkey_label.setStyleSheet(
            "color: #b26a00;" if warning else "color: #7A869A;"
        )

    def show_message(
        self,
        text: str,
        *,
        tone: str = "error",
        timeout_ms: int = 0,
    ) -> None:
        self._message_timer.stop()
        if not text:
            self.clear_message()
            return
        self._message_label.setText(text)
        self._message_label.setStyleSheet(
            "color: #C62828;" if tone == "error" else "color: #6B7280;"
        )
        self._message_label.setVisible(True)
        if timeout_ms > 0:
            self._message_timer.start(timeout_ms)

    def clear_message(self) -> None:
        self._message_timer.stop()
        self._message_label.clear()
        self._message_label.setVisible(False)

    def set_close_handler(self, handler: Callable[[], bool] | None) -> None:
        self._close_handler = handler

    def _build_tab_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setStyleSheet(_context_menu_style(self._settings.rounded_corners))
        settings_action = menu.addAction("设置")
        settings_action.triggered.connect(self._edit_settings)
        menu.addSeparator()
        exit_action = menu.addAction("退出")
        exit_action.triggered.connect(self.close)
        return menu

    def _show_tab_context_menu(self, global_position: QPoint) -> None:
        menu = self._build_tab_menu()
        menu.exec(global_position)

    def closeEvent(self, event: QCloseEvent) -> None:
        if self._close_handler is not None and not self._close_handler():
            event.ignore()
            return
        self._closing = True
        self._hold_for_result = False
        self._visibility_timer.stop()
        self._collapse_timer.stop()
        event.accept()

    def _show_warnings(self) -> None:
        if not self._warnings:
            return
        dialog = QDialog(self)
        dialog.setWindowTitle("识别提示")
        dialog.setStyleSheet("QDialog { background-color: #FFFFFF; }")
        dialog.resize(440, 280)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit(dialog)
        text.setReadOnly(True)
        text.setPlainText("\n".join(f"· {w.message}" for w in self._warnings))
        layout.addWidget(text, 1)
        close_button = QPushButton("关闭", dialog)
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button, alignment=Qt.AlignmentFlag.AlignRight)
        dialog.exec()
