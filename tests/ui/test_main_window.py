from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QCloseEvent, QContextMenuEvent, QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog

from his_ocr.modes import InputSource, PostRecognitionAction, RecognitionMode
from his_ocr.report.types import ReportWarning
from his_ocr.ui.main_window import (
    EXPANDED_WINDOW_SIZE,
    HORIZONTAL_TAB_SIZE,
    VERTICAL_TAB_SIZE,
    MainWindow,
    docked_geometry,
    nearest_dock_edge,
)


def _send_mouse_event(
    widget,
    event_type: QEvent.Type,
    global_position: QPoint,
    button: Qt.MouseButton,
    buttons: Qt.MouseButton,
) -> None:
    local = QPointF(widget.rect().center())
    event = QMouseEvent(
        event_type,
        local,
        QPointF(global_position),
        button,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(widget, event)


def _drag(widget, start: QPoint, target: QPoint) -> None:
    _send_mouse_event(
        widget,
        QEvent.Type.MouseButtonPress,
        start,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.LeftButton,
    )
    _send_mouse_event(
        widget,
        QEvent.Type.MouseMove,
        target,
        Qt.MouseButton.NoButton,
        Qt.MouseButton.LeftButton,
    )
    _send_mouse_event(
        widget,
        QEvent.Type.MouseButtonRelease,
        target,
        Qt.MouseButton.LeftButton,
        Qt.MouseButton.NoButton,
    )


def test_docked_geometry_places_panels_on_each_edge() -> None:
    available = QRect(0, 0, 1920, 1080)

    right = docked_geometry(
        available,
        EXPANDED_WINDOW_SIZE,
        edge=Qt.Edge.RightEdge,
        anchor=400,
    )
    left = docked_geometry(
        available,
        VERTICAL_TAB_SIZE,
        edge=Qt.Edge.LeftEdge,
        anchor=400,
    )
    top = docked_geometry(
        available,
        HORIZONTAL_TAB_SIZE,
        edge=Qt.Edge.TopEdge,
        anchor=600,
    )
    bottom = docked_geometry(
        available,
        HORIZONTAL_TAB_SIZE,
        edge=Qt.Edge.BottomEdge,
        anchor=600,
    )

    assert right.x() + right.width() == available.x() + available.width()
    assert abs(right.center().y() - 400) <= 1
    assert left.x() == available.x()
    assert abs(left.center().y() - 400) <= 1
    assert top.y() == available.y()
    assert abs(top.center().x() - 600) <= 1
    assert bottom.y() + bottom.height() == available.y() + available.height()
    assert abs(bottom.center().x() - 600) <= 1


def test_docked_geometry_clamps_to_small_screens() -> None:
    available = QRect(10, 20, 300, 200)

    geometry = docked_geometry(
        available,
        EXPANDED_WINDOW_SIZE,
        edge=Qt.Edge.RightEdge,
        anchor=available.center().y(),
    )
    top = docked_geometry(
        available,
        HORIZONTAL_TAB_SIZE,
        edge=Qt.Edge.TopEdge,
        anchor=-100,
    )

    assert geometry.size().width() == 300
    assert geometry.size().height() == 200
    assert geometry.x() == available.x()
    assert geometry.y() == available.y()
    assert top.x() == available.x()
    assert top.y() == available.y()


def test_nearest_dock_edge_finds_the_closest_screen_edge() -> None:
    available = QRect(0, 0, 800, 600)

    assert nearest_dock_edge(available, QPoint(5, 300)) is Qt.Edge.LeftEdge
    assert nearest_dock_edge(available, QPoint(795, 300)) is Qt.Edge.RightEdge
    assert nearest_dock_edge(available, QPoint(400, 5)) is Qt.Edge.TopEdge
    assert nearest_dock_edge(available, QPoint(400, 595)) is Qt.Edge.BottomEdge


def test_window_is_frameless_topmost_and_defaults_to_an_ocr_tab(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_cursor_position_provider(lambda: QPoint(0, 0))
    window.show()

    assert window.windowFlags() & Qt.WindowType.FramelessWindowHint
    assert window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint
    assert window.windowFlags() & Qt.WindowType.Tool
    assert window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert window.testAttribute(Qt.WidgetAttribute.WA_QuitOnClose)
    assert window.testAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
    assert window.is_collapsed
    assert window.dock_edge is Qt.Edge.RightEdge
    assert window._collapsed_page.isVisible()
    assert not window._expanded_page.isVisible()
    assert window._panel.objectName() == "panel"
    assert window._tab_title.text() == "OCR"
    assert "HIS" not in window._tab_title.text()
    assert window._tab_chevron.text() == "‹"
    assert "右键退出" in window._collapsed_page.toolTip()
    assert window._close_button.toolTip() == "收起"


def test_window_defaults_and_source_selection(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)
    sources: list[InputSource] = []
    window.source_selected.connect(sources.append)

    assert window.source is InputSource.SCREENSHOT
    assert window.mode is RecognitionMode.GENERAL
    assert window._action_button.text() == "截图识别"
    assert window._screenshot_source_button.isChecked()

    window._file_source_button.click()

    assert window.source is InputSource.FILE_UPLOAD
    assert window._action_button.text() == "选择图片"
    assert sources == [InputSource.FILE_UPLOAD]

    window._screenshot_source_button.click()
    assert sources == [InputSource.FILE_UPLOAD, InputSource.SCREENSHOT]
    assert window._action_button.text() == "截图识别"


def test_mode_buttons_emit_selected_mode(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)
    modes: list[RecognitionMode] = []
    window.mode_selected.connect(modes.append)

    window._mode_buttons[RecognitionMode.MEDICAL_RECORD].click()

    assert modes == [RecognitionMode.MEDICAL_RECORD]
    assert window.mode is RecognitionMode.MEDICAL_RECORD
    assert window._mode_buttons[RecognitionMode.MEDICAL_RECORD].isChecked()


def test_post_recognition_action_defaults_to_show_and_toggles(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)

    assert window.post_recognition_action is PostRecognitionAction.SHOW_WINDOW
    assert window._post_action_buttons[PostRecognitionAction.SHOW_WINDOW].isChecked()

    window._post_action_buttons[PostRecognitionAction.AUTO_COPY].click()

    assert window.post_recognition_action is PostRecognitionAction.AUTO_COPY
    assert window._post_action_buttons[PostRecognitionAction.AUTO_COPY].isChecked()
    window.set_busy(True)
    assert not window._post_action_buttons[PostRecognitionAction.AUTO_COPY].isEnabled()


def test_controls_follow_engine_busy_and_result_state(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)

    assert not window._action_button.isEnabled()
    assert window._screenshot_source_button.isEnabled()
    assert not window._editor.isEnabled()
    assert not window._copy_button.isEnabled()

    window.set_engine_ready(True)
    assert window._action_button.isEnabled()
    assert not window._editor.isEnabled()

    window.set_result("一行文本")
    assert window._editor.isEnabled()
    assert not window._editor.isReadOnly()
    assert window._copy_button.isEnabled()

    window.set_busy(True)
    assert not window._action_button.isEnabled()
    assert not window._screenshot_source_button.isEnabled()
    assert not window._mode_buttons[RecognitionMode.GENERAL].isEnabled()
    assert not window._post_action_buttons[
        PostRecognitionAction.SHOW_WINDOW
    ].isEnabled()
    assert window._editor.isReadOnly()
    assert window._copy_button.isEnabled()

    window.set_busy(False)
    assert window._action_button.isEnabled()
    assert not window._editor.isReadOnly()


def test_warning_button_and_clipboard_enablement(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)

    window.set_warnings([ReportWarning("sample", "提示一")])
    assert not window._warning_button.isHidden()
    assert window._warning_button.text() == "识别提示（1）"

    window.set_result("可复制")
    window._editor.setPlainText("")
    assert not window._copy_button.isEnabled()
    window._editor.setPlainText("重新编辑")
    assert window._copy_button.isEnabled()

    window.set_warnings(())
    assert window._warning_button.isHidden()


def test_header_close_collapses_without_closing_the_program(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)
    close_calls: list[bool] = []
    window.set_close_handler(lambda: close_calls.append(True) or False)
    window.set_engine_ready(True)
    window.set_result("原始结果")
    window._editor.setPlainText("保持编辑内容")

    window._close_button.click()

    assert window.is_collapsed
    assert close_calls == []
    window.expand()
    assert window.result_text() == "保持编辑内容"


def test_tab_context_menu_action_requests_exit(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)
    close_calls: list[bool] = []
    window.set_close_handler(lambda: close_calls.append(True) or False)
    menu = window._build_tab_menu()

    actions = menu.actions()
    assert [action.text() for action in actions] == ["退出"]
    actions[0].trigger()

    assert close_calls == [True]


def test_tab_right_click_requests_context_menu(qtbot, monkeypatch) -> None:
    seen: list[QPoint] = []
    monkeypatch.setattr(
        MainWindow,
        "_show_tab_context_menu",
        lambda _window, position: seen.append(position),
    )
    window = MainWindow()
    qtbot.addWidget(window)
    event = QContextMenuEvent(
        QContextMenuEvent.Reason.Mouse,
        QPoint(3, 4),
        QPoint(50, 60),
    )

    QApplication.sendEvent(window._collapsed_page, event)

    assert seen == [QPoint(50, 60)]


def test_close_handler_can_cancel_or_accept_close(qtbot) -> None:
    window = MainWindow(auto_hide=False)
    qtbot.addWidget(window)
    window.set_close_handler(lambda: False)

    denied = QCloseEvent()
    window.closeEvent(denied)
    assert not denied.isAccepted()

    window.set_close_handler(lambda: True)
    accepted = QCloseEvent()
    window.closeEvent(accepted)
    assert accepted.isAccepted()


def test_hover_near_tab_does_not_expand_it(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    cursor = QPoint(0, 0)
    window.set_cursor_position_provider(lambda: cursor)
    window.show()
    cursor = QPoint(window.geometry().left() - 4, window.geometry().center().y())

    qtbot.wait(250)

    assert window.is_collapsed


def test_clicking_collapsed_tab_expands_it(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_cursor_position_provider(lambda: QPoint(0, 0))
    window.show()

    assert window.is_collapsed
    QTest.mouseClick(window._collapsed_page, Qt.MouseButton.LeftButton)

    assert not window.is_collapsed
    assert window._expanded_page.isVisible()
    assert window.size() == EXPANDED_WINDOW_SIZE


def test_mouse_away_after_click_collapses_to_the_edge(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    cursor = QPoint(0, 0)
    window.set_cursor_position_provider(lambda: cursor)
    window.show()
    QTest.mouseClick(window._collapsed_page, Qt.MouseButton.LeftButton)
    assert not window.is_collapsed

    cursor = QPoint(0, 0)
    qtbot.waitUntil(lambda: window.is_collapsed, timeout=2_000)

    assert window.size() == VERTICAL_TAB_SIZE


def test_result_presentation_holds_until_pointer_enters(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    cursor = QPoint(0, 0)
    window.set_cursor_position_provider(lambda: cursor)
    window.show()
    window.collapse()
    assert window.is_collapsed

    window.present_result()
    assert not window.is_collapsed
    qtbot.wait(700)
    assert not window.is_collapsed

    cursor = window.geometry().center()
    qtbot.wait(200)
    cursor = QPoint(0, 0)
    qtbot.waitUntil(lambda: window.is_collapsed, timeout=2_000)


def test_dragging_tab_snaps_to_nearest_edge_and_click_expands(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_cursor_position_provider(lambda: QPoint(0, 0))
    window.show()
    page = window._collapsed_page
    available = window._available_geometry()
    start = page.mapToGlobal(page.rect().center())
    target = QPoint(available.center().x(), available.top() + 8)

    _drag(page, start, target)

    assert window.is_collapsed
    assert window.dock_edge is Qt.Edge.TopEdge
    assert window.geometry().top() == available.top()
    assert window.size() == HORIZONTAL_TAB_SIZE
    assert window._tab_title.text() == "OCR"
    assert window._tab_chevron.text() == "▾"

    QTest.mouseClick(page, Qt.MouseButton.LeftButton)
    assert not window.is_collapsed
    assert window.size() == EXPANDED_WINDOW_SIZE
    assert window.geometry().top() == available.top()


def test_dragging_along_edge_preserves_the_new_position(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_cursor_position_provider(lambda: QPoint(0, 0))
    window.show()
    page = window._collapsed_page
    available = window._available_geometry()
    start = page.mapToGlobal(page.rect().center())
    target = QPoint(start.x(), start.y() + 100)

    _drag(page, start, target)

    assert window.is_collapsed
    assert window.dock_edge is Qt.Edge.RightEdge
    assert abs(window._dock_anchor - window.geometry().center().y()) <= 1
    assert abs(window._dock_anchor - target.y()) <= 2
    QTest.mouseClick(page, Qt.MouseButton.LeftButton)
    assert not window.is_collapsed
    assert window.geometry() == docked_geometry(
        available,
        EXPANDED_WINDOW_SIZE,
        edge=Qt.Edge.RightEdge,
        anchor=window._dock_anchor,
    )


def test_editor_focus_holds_window_open(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_cursor_position_provider(lambda: QPoint(0, 0))
    window.show()
    window.set_engine_ready(True)
    window.set_result("可编辑文本")
    window.expand()
    window.activateWindow()
    window._editor.setFocus(Qt.FocusReason.OtherFocusReason)

    try:
        qtbot.waitUntil(window._editor.hasFocus, timeout=2_000)
        qtbot.wait(700)
        assert not window.is_collapsed

        window._close_button.setFocus(Qt.FocusReason.OtherFocusReason)
        qtbot.waitUntil(lambda: window.is_collapsed, timeout=2_000)
    finally:
        window._editor.clearFocus()


def test_modal_dialog_defers_collapse(qtbot) -> None:
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_cursor_position_provider(lambda: QPoint(0, 0))
    window.show()
    window.expand()
    dialog = QDialog(window)
    dialog.setModal(True)
    dialog.show()

    try:
        qtbot.waitUntil(lambda: QApplication.activeModalWidget() is dialog)
        qtbot.wait(700)
        assert not window.is_collapsed

        dialog.close()
        qtbot.waitUntil(lambda: window.is_collapsed, timeout=2_000)
    finally:
        dialog.close()
