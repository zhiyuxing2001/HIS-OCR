from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QApplication, QDialog

from his_ocr.modes import InputSource, RecognitionMode
from his_ocr.report.generic import format_generic
from his_ocr.settings import AppSettings
from tests.support.lines import make_line, make_page
from tests.support.ui_fakes import make_success
from tests.support.ui_pages import lab_page, sample_image, simple_page

LAB_MODE_TEXT = "WBC 12*10^8/L↑\nRBC 4.5*10^12/L"


def _deliver_initial_screenshot(env, page) -> None:
    env.window._action_button.click()
    env.screenshot.succeeded.emit(sample_image())
    job = env.service.jobs[-1]
    env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            path=job.path,
            page=page,
            image=sample_image(),
        )
    )


def _select_mode(env, mode: RecognitionMode) -> None:
    env.window._mode_buttons[mode].click()


def test_startup_waits_for_engine_and_defaults(ui_env) -> None:
    assert ui_env.service.started
    assert ui_env.controller.source is InputSource.SCREENSHOT
    assert ui_env.controller.mode is RecognitionMode.GENERAL
    assert not ui_env.controller.engine_ready
    assert not ui_env.window._action_button.isEnabled()
    assert ui_env.window._screenshot_source_button.isEnabled()
    assert ui_env.window._mode_buttons[RecognitionMode.GENERAL].isEnabled()
    assert ui_env.window._status_label.text() == "正在加载识别引擎…"

    ui_env.hotkey.emit_triggered()
    assert ui_env.screenshot.start_calls == []


def test_engine_ready_enables_actions_and_registers_hotkey(ready_env) -> None:
    assert ready_env.controller.engine_ready
    assert ready_env.window._action_button.isEnabled()
    assert ready_env.hotkey.register_calls == 1
    assert ready_env.window._status_label.text() == "就绪"
    assert "Ctrl+" in ready_env.window._hotkey_label.text()


def test_engine_failure_is_visible_and_keeps_source_controls(ui_env) -> None:
    ui_env.service.emit_engine_failed("模拟引擎错误")

    assert not ui_env.controller.engine_ready
    assert not ui_env.window._action_button.isEnabled()
    assert ui_env.window._screenshot_source_button.isEnabled()
    assert ui_env.window._status_label.text() == "引擎不可用"
    assert "模拟引擎错误" in ui_env.window._message_label.text()
    assert ui_env.window._hotkey_label.text() == "全局快捷键不可用"


def test_screenshot_result_replaces_editor_and_enables_controls(ready_env) -> None:
    ready_env.window._action_button.click()
    assert ready_env.screenshot.start_calls == [False]
    ready_env.screenshot.succeeded.emit(sample_image())
    assert len(ready_env.service.jobs) == 1
    job = ready_env.service.jobs[0]
    assert job.source is InputSource.SCREENSHOT
    assert ready_env.controller.busy
    assert not ready_env.window._action_button.isEnabled()
    assert not ready_env.window._screenshot_source_button.isEnabled()
    assert not ready_env.window._mode_buttons[RecognitionMode.GENERAL].isEnabled()
    assert ready_env.window._editor.isReadOnly()

    page = lab_page()
    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=page,
            image=sample_image(),
        )
    )

    assert ready_env.window.result_text() == format_generic(page.lines)
    assert not ready_env.controller.busy
    assert ready_env.window._status_label.text() == "就绪"
    assert ready_env.window._action_button.isEnabled()
    assert not ready_env.window._editor.isReadOnly()
    assert ready_env.window._copy_button.isEnabled()
    assert ready_env.window._current_result_label.text() == "当前结果：截图"


def test_mode_switch_reuses_cached_ocr(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, lab_page())
    job_count = len(ready_env.service.jobs)
    assert ready_env.window.result_text() != LAB_MODE_TEXT

    _select_mode(ready_env, RecognitionMode.LAB_REPORT)

    assert ready_env.controller.mode is RecognitionMode.LAB_REPORT
    assert len(ready_env.service.jobs) == job_count
    assert ready_env.window.result_text() == LAB_MODE_TEXT
    assert not ready_env.window._warnings
    assert not ready_env.window._warning_button.isVisible()


def test_mode_switch_with_edit_can_be_cancelled_or_confirmed(
    ready_env,
) -> None:
    _deliver_initial_screenshot(ready_env, lab_page())
    ready_env.window._editor.setPlainText("手工修改")
    ready_env.prompts.answers = [False]

    _select_mode(ready_env, RecognitionMode.LAB_REPORT)

    assert ready_env.window.result_text() == "手工修改"
    assert ready_env.controller.mode is RecognitionMode.GENERAL
    assert ready_env.window.mode is RecognitionMode.GENERAL
    assert ready_env.window._mode_buttons[RecognitionMode.GENERAL].isChecked()
    assert ready_env.prompts.messages

    ready_env.prompts.answers = [True]
    _select_mode(ready_env, RecognitionMode.LAB_REPORT)

    assert ready_env.controller.mode is RecognitionMode.LAB_REPORT
    assert ready_env.window.result_text() == LAB_MODE_TEXT


def test_exam_fallback_warning_is_displayed_but_never_copied(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, simple_page("普通文本"))
    _select_mode(ready_env, RecognitionMode.EXAM_REPORT)

    assert ready_env.window.result_text() == "普通文本"
    assert ready_env.window._warning_button.isVisible()
    assert "1" in ready_env.window._warning_button.text()

    ready_env.window._editor.setPlainText("修改后的文本")
    ready_env.window._copy_button.click()

    assert ready_env.clipboard.texts == ["修改后的文本"]
    assert "未识别到可分段标题" not in ready_env.clipboard.texts[0]


def test_new_input_confirms_before_replacing_edited_text(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, simple_page("旧结果"))
    ready_env.window._editor.setPlainText("修改后的旧结果")
    job_count = len(ready_env.service.jobs)

    ready_env.prompts.answers = [False]
    ready_env.window._action_button.click()
    ready_env.screenshot.succeeded.emit(sample_image())
    assert len(ready_env.service.jobs) == job_count
    assert ready_env.window.result_text() == "修改后的旧结果"

    ready_env.prompts.answers = [True]
    ready_env.window._action_button.click()
    ready_env.screenshot.succeeded.emit(sample_image())
    assert len(ready_env.service.jobs) == job_count + 1

    job = ready_env.service.jobs[-1]
    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=simple_page("新结果"),
            image=sample_image(),
        )
    )
    assert ready_env.window.result_text() == "新结果"


def test_failed_request_keeps_previous_result_and_shows_error(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, simple_page("旧结果"))
    ready_env.window._action_button.click()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]

    ready_env.service.emit_request_failed(job.request_id, "模拟识别失败")

    assert ready_env.window.result_text() == "旧结果"
    assert ready_env.window._message_label.text() == "模拟识别失败"
    assert not ready_env.controller.busy
    assert ready_env.window._action_button.isEnabled()


def test_copy_uses_the_current_editor_text(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, simple_page("原始结果"))
    ready_env.window._editor.setPlainText("编辑后的结果")
    ready_env.window._copy_button.click()

    assert ready_env.clipboard.texts == ["编辑后的结果"]
    assert ready_env.window._message_label.text() == "已复制文本。"


def test_file_source_uses_picker_and_file_label(ready_env) -> None:
    file_path = Path("/tmp/example-report.png")
    ready_env.picker.path = file_path
    ready_env.window._file_source_button.click()
    assert ready_env.controller.source is InputSource.FILE_UPLOAD
    assert ready_env.window._action_button.text() == "开始识别"
    ready_env.window._action_button.click()

    job = ready_env.service.jobs[-1]
    assert job.source is InputSource.FILE_UPLOAD
    assert job.path == file_path
    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            path=job.path,
            page=simple_page("文件结果"),
            image=sample_image(),
        )
    )
    assert (
        ready_env.window._current_result_label.text() == "当前结果：example-report.png"
    )


def test_hotkey_switches_source_and_starts_screenshot(ready_env) -> None:
    ready_env.window._file_source_button.click()
    assert ready_env.controller.source is InputSource.FILE_UPLOAD

    ready_env.hotkey.emit_triggered()

    assert ready_env.controller.source is InputSource.SCREENSHOT
    assert ready_env.window._screenshot_source_button.isChecked()
    assert ready_env.screenshot.start_calls == [True]


def test_hotkey_is_ignored_while_capture_is_active(ready_env) -> None:
    ready_env.window._action_button.click()
    assert len(ready_env.screenshot.start_calls) == 1

    ready_env.hotkey.emit_triggered()

    assert len(ready_env.screenshot.start_calls) == 1


def test_hotkey_is_ignored_while_a_modal_dialog_is_open(
    ready_env,
    qtbot,
) -> None:
    ready_env.window._file_source_button.click()
    dialog = QDialog(ready_env.window)
    dialog.setModal(True)
    dialog.show()
    try:
        qtbot.waitUntil(lambda: QApplication.activeModalWidget() is dialog)
        ready_env.hotkey.emit_triggered()
        assert ready_env.controller.source is InputSource.FILE_UPLOAD
        assert ready_env.screenshot.start_calls == []
    finally:
        dialog.close()


def test_latest_screenshot_wins_while_ocr_is_busy(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, simple_page("初始结果"))

    ready_env.window._action_button.click()
    ready_env.screenshot.succeeded.emit(sample_image())
    job_a = ready_env.service.jobs[-1]

    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job_count = len(ready_env.service.jobs)

    ready_env.service.emit_result(
        make_success(
            job_a.request_id,
            source=job_a.source,
            page=simple_page("A 的结果"),
            image=sample_image(),
        )
    )
    assert len(ready_env.service.jobs) == job_count + 1
    assert ready_env.window.result_text() == "初始结果"

    job_b = ready_env.service.jobs[-1]
    ready_env.service.emit_result(
        make_success(
            job_b.request_id,
            source=job_b.source,
            page=simple_page("B 的结果"),
            image=sample_image(),
        )
    )
    assert ready_env.window.result_text() == "B 的结果"


def test_show_window_action_expands_after_success(ready_env) -> None:
    ready_env.window.collapse()
    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]

    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=simple_page("显示结果"),
            image=sample_image(),
        )
    )

    assert not ready_env.window.is_collapsed
    assert ready_env.window.result_text() == "显示结果"


def test_auto_copy_action_copies_and_keeps_the_dock_collapsed(ready_env) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=True,
        )
    )
    ready_env.window.collapse()
    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]

    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=simple_page("自动复制结果"),
            image=sample_image(),
        )
    )

    assert ready_env.clipboard.texts == ["自动复制结果"]
    assert ready_env.window.is_collapsed
    assert "自动复制" in ready_env.window._message_label.text()


def test_show_and_auto_copy_can_both_be_enabled(ready_env) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=True,
            auto_copy_after_recognition=True,
        )
    )
    ready_env.window.collapse()
    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]

    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=simple_page("同时显示并复制"),
            image=sample_image(),
        )
    )

    assert ready_env.clipboard.texts == ["同时显示并复制"]
    assert not ready_env.window.is_collapsed


def test_unchecked_show_window_collapses_an_open_panel(ready_env) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=True,
        )
    )
    assert not ready_env.window.is_collapsed

    _deliver_initial_screenshot(ready_env, simple_page("只复制不显示"))

    assert ready_env.clipboard.texts == ["只复制不显示"]
    assert ready_env.window.is_collapsed


def test_unchecked_show_window_collapses_an_open_panel_without_copy(ready_env) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=False,
        )
    )
    assert not ready_env.window.is_collapsed

    _deliver_initial_screenshot(ready_env, simple_page("只保留结果"))

    assert ready_env.clipboard.texts == []
    assert ready_env.window.is_collapsed


def test_auto_copy_failure_is_shown_even_when_show_window_is_unchecked(
    ready_env,
    monkeypatch,
) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=True,
        )
    )
    ready_env.window.collapse()

    def fail_copy(text: str) -> None:
        del text
        raise RuntimeError("clipboard busy")

    monkeypatch.setattr(ready_env.clipboard, "set_text", fail_copy)
    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]

    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=simple_page("复制失败"),
            image=sample_image(),
        )
    )

    assert not ready_env.window.is_collapsed
    assert "自动复制失败" in ready_env.window._message_label.text()


def test_warning_guard_pauses_auto_copy_and_shows_the_panel(ready_env) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=True,
        )
    )
    ready_env.window.collapse()
    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]
    page = make_page([make_line("低置信度结果", 20, 20, confidence=0.4)])

    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=page,
            image=sample_image(),
        )
    )

    assert ready_env.clipboard.texts == []
    assert not ready_env.window.is_collapsed
    assert "暂停自动复制" in ready_env.window._message_label.text()


def test_warning_guard_can_be_disabled_for_automatic_copy(ready_env) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=True,
            pause_auto_copy_on_warnings=False,
        )
    )
    ready_env.window.collapse()
    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]
    page = make_page([make_line("低置信度结果", 20, 20, confidence=0.4)])

    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=page,
            image=sample_image(),
        )
    )

    assert ready_env.clipboard.texts == ["低置信度结果"]
    assert ready_env.window.is_collapsed


def test_no_completion_action_keeps_the_dock_collapsed(ready_env) -> None:
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=False,
            auto_copy_after_recognition=False,
        )
    )
    ready_env.window.collapse()
    ready_env.hotkey.emit_triggered()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]

    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=simple_page("只保留结果"),
            image=sample_image(),
        )
    )

    assert ready_env.clipboard.texts == []
    assert ready_env.window.is_collapsed
    assert ready_env.window.result_text() == "只保留结果"


def test_mode_switch_does_not_trigger_auto_copy(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, simple_page("初始结果"))
    ready_env.window.apply_settings(
        AppSettings(
            show_window_after_recognition=True,
            auto_copy_after_recognition=True,
        )
    )
    assert ready_env.clipboard.texts == []

    _select_mode(ready_env, RecognitionMode.EXAM_REPORT)

    assert ready_env.clipboard.texts == []


def test_completion_sound_plays_only_when_enabled(ready_env, monkeypatch) -> None:
    beeps: list[bool] = []
    monkeypatch.setattr(
        "his_ocr.ui.controller._beep",
        lambda: beeps.append(True),
    )
    _deliver_initial_screenshot(ready_env, simple_page("第一次结果"))
    assert beeps == []

    ready_env.window.apply_settings(AppSettings(completion_sound=True))
    ready_env.window._action_button.click()
    ready_env.screenshot.succeeded.emit(sample_image())
    job = ready_env.service.jobs[-1]
    ready_env.service.emit_result(
        make_success(
            job.request_id,
            source=job.source,
            page=simple_page("第二次结果"),
            image=sample_image(),
        )
    )

    assert beeps == [True]


def test_close_confirmation_protects_edits(ready_env) -> None:
    _deliver_initial_screenshot(ready_env, simple_page("结果"))
    ready_env.window._editor.setPlainText("编辑后的结果")
    ready_env.prompts.answers = [False]

    assert not ready_env.controller.handle_close()
    assert not ready_env.service.shutdown_called

    ready_env.prompts.answers = [True]
    assert ready_env.controller.handle_close()
    assert ready_env.service.shutdown_called
    assert ready_env.hotkey.unregister_calls == 1
