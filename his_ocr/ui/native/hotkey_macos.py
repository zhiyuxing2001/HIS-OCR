"""macOS global hotkey via the Carbon hot-key event API."""

from __future__ import annotations

import ctypes

from PySide6.QtCore import QMetaObject, Qt, Slot

from ..hotkey_base import NativeHotkey

_NO_ERR = 0
_EVENT_CLASS_KEYBOARD = 0x6B657962  # 'keyb'
_EVENT_HOTKEY_PRESSED = 5
_EVENT_PARAM_DIRECT_OBJECT = 0x2D2D2D2D  # '----'
_EVENT_HOTKEY_ID_TYPE = 0x686B6964  # 'hkid'
_SIGNATURE = 0x484F4352  # 'HOCR'
_HOTKEY_ID = 1
_KEY_CODE_O = 0x1F
_MODIFIERS = (1 << 9) | (1 << 11) | (1 << 12)  # shift + option + control


class _EventTypeSpec(ctypes.Structure):
    _fields_ = [
        ("eventClass", ctypes.c_uint32),
        ("eventKind", ctypes.c_uint32),
    ]


class _EventHotKeyID(ctypes.Structure):
    _fields_ = [
        ("signature", ctypes.c_uint32),
        ("id", ctypes.c_uint32),
    ]


_EVENT_HANDLER = ctypes.CFUNCTYPE(
    ctypes.c_int32,
    ctypes.c_void_p,
    ctypes.c_void_p,
    ctypes.c_void_p,
)


class MacHotkey(NativeHotkey):
    def __init__(self) -> None:
        super().__init__()
        self._carbon = ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
        self._install_signatures()
        self._handler_ref = ctypes.c_void_p()
        self._hotkey_ref = ctypes.c_void_p()
        self._callback: _EVENT_HANDLER | None = None
        self._registered = False

    def _install_signatures(self) -> None:
        carbon = self._carbon
        carbon.GetApplicationEventTarget.restype = ctypes.c_void_p
        carbon.InstallEventHandler.argtypes = [
            ctypes.c_void_p,
            _EVENT_HANDLER,
            ctypes.c_ulong,
            ctypes.POINTER(_EventTypeSpec),
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        carbon.InstallEventHandler.restype = ctypes.c_int32
        carbon.RemoveEventHandler.argtypes = [ctypes.c_void_p]
        carbon.RemoveEventHandler.restype = ctypes.c_int32
        carbon.RegisterEventHotKey.argtypes = [
            ctypes.c_uint32,
            ctypes.c_uint32,
            _EventHotKeyID,
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.POINTER(ctypes.c_void_p),
        ]
        carbon.RegisterEventHotKey.restype = ctypes.c_int32
        carbon.UnregisterEventHotKey.argtypes = [ctypes.c_void_p]
        carbon.UnregisterEventHotKey.restype = ctypes.c_int32
        carbon.GetEventParameter.argtypes = [
            ctypes.c_void_p,
            ctypes.c_uint32,
            ctypes.c_uint32,
            ctypes.c_void_p,
            ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_ulong),
            ctypes.c_void_p,
        ]
        carbon.GetEventParameter.restype = ctypes.c_int32

    def register(self) -> str | None:
        if self._registered:
            return None

        target = self._carbon.GetApplicationEventTarget()
        event_type = _EventTypeSpec(
            _EVENT_CLASS_KEYBOARD,
            _EVENT_HOTKEY_PRESSED,
        )
        callback = _EVENT_HANDLER(self._handle_event)
        status = self._carbon.InstallEventHandler(
            target,
            callback,
            1,
            ctypes.byref(event_type),
            None,
            ctypes.byref(self._handler_ref),
        )
        if status != _NO_ERR:
            return f"全局快捷键监听器注册失败（系统错误 {status}）。"

        hotkey_id = _EventHotKeyID(_SIGNATURE, _HOTKEY_ID)
        status = self._carbon.RegisterEventHotKey(
            _KEY_CODE_O,
            _MODIFIERS,
            hotkey_id,
            target,
            0,
            ctypes.byref(self._hotkey_ref),
        )
        if status != _NO_ERR:
            self._carbon.RemoveEventHandler(self._handler_ref)
            self._handler_ref = ctypes.c_void_p()
            return f"全局快捷键注册失败（系统错误 {status}），可能已被其他程序占用。"

        self._callback = callback
        self._registered = True
        return None

    def unregister(self) -> None:
        if not self._registered:
            return
        self._carbon.UnregisterEventHotKey(self._hotkey_ref)
        self._carbon.RemoveEventHandler(self._handler_ref)
        self._hotkey_ref = ctypes.c_void_p()
        self._handler_ref = ctypes.c_void_p()
        self._callback = None
        self._registered = False

    def _handle_event(self, _call_ref, event, _user_data) -> int:
        hotkey_id = _EventHotKeyID()
        status = self._carbon.GetEventParameter(
            event,
            _EVENT_PARAM_DIRECT_OBJECT,
            _EVENT_HOTKEY_ID_TYPE,
            None,
            ctypes.sizeof(hotkey_id),
            None,
            ctypes.byref(hotkey_id),
        )
        if (
            status == _NO_ERR
            and hotkey_id.signature == _SIGNATURE
            and hotkey_id.id == _HOTKEY_ID
        ):
            QMetaObject.invokeMethod(
                self,
                "_emit_triggered",
                Qt.ConnectionType.QueuedConnection,
            )
        return 0

    @Slot()
    def _emit_triggered(self) -> None:
        self.triggered.emit()
