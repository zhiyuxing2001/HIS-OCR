"""User-facing recognition modes and input sources."""

from __future__ import annotations

from enum import StrEnum


class RecognitionMode(StrEnum):
    GENERAL = "general"
    EXAM_REPORT = "exam_report"
    LAB_REPORT = "lab_report"
    MEDICAL_RECORD = "medical_record"


class InputSource(StrEnum):
    SCREENSHOT = "screenshot"
    FILE_UPLOAD = "file_upload"


class PostRecognitionAction(StrEnum):
    SHOW_WINDOW = "show_window"
    AUTO_COPY = "auto_copy"


MODE_DISPLAY_NAMES: dict[RecognitionMode, str] = {
    RecognitionMode.GENERAL: "通用识别",
    RecognitionMode.EXAM_REPORT: "检查报告识别",
    RecognitionMode.LAB_REPORT: "检验报告识别",
    RecognitionMode.MEDICAL_RECORD: "病历识别",
}

INPUT_SOURCE_DISPLAY_NAMES: dict[InputSource, str] = {
    InputSource.SCREENSHOT: "截图识别",
    InputSource.FILE_UPLOAD: "文件上传",
}

POST_RECOGNITION_ACTION_DISPLAY_NAMES: dict[PostRecognitionAction, str] = {
    PostRecognitionAction.SHOW_WINDOW: "显示窗口",
    PostRecognitionAction.AUTO_COPY: "自动复制到剪贴板",
}

DEFAULT_MODE = RecognitionMode.GENERAL
DEFAULT_INPUT_SOURCE = InputSource.SCREENSHOT
DEFAULT_POST_RECOGNITION_ACTION = PostRecognitionAction.SHOW_WINDOW
