from __future__ import annotations

import os
import sys

import pytest

from his_ocr.ui.native.base import ScreenWindow
from his_ocr.ui.native.macos import (
    MacScreenPermission,
    MacScreenWindowProvider,
    _MacWindowRecord,
)
from his_ocr.ui.native.windows import (
    WindowsScreenWindowProvider,
    _WindowRecord,
)


class _FakeWindowsApi:
    def __init__(
        self,
        monitor: tuple[int, int, int, int] | None,
        windows: tuple[_WindowRecord, ...],
    ) -> None:
        self.monitor = monitor
        self.items = windows

    def target_monitor_rect(self) -> tuple[int, int, int, int] | None:
        return self.monitor

    def windows(self) -> tuple[_WindowRecord, ...]:
        return self.items


def _win_record(
    *,
    process_id: int = 123,
    class_name: str = "ExampleApp",
    visible: bool = True,
    minimized: bool = False,
    cloaked: bool = False,
    left: int = 0,
    top: int = 0,
    width: int = 300,
    height: int = 200,
) -> _WindowRecord:
    return _WindowRecord(
        process_id=process_id,
        class_name=class_name,
        visible=visible,
        minimized=minimized,
        cloaked=cloaked,
        left=left,
        top=top,
        width=width,
        height=height,
    )


def test_windows_provider_filters_orders_clips_and_scales_windows() -> None:
    api = _FakeWindowsApi(
        (100, 50, 1200, 800),
        (
            _win_record(process_id=os.getpid(), left=0, top=0, width=1200, height=800),
            _win_record(visible=False, left=0, top=0, width=1200, height=800),
            _win_record(minimized=True, left=0, top=0, width=1200, height=800),
            _win_record(cloaked=True, left=0, top=0, width=1200, height=800),
            _win_record(
                class_name="WorkerW",
                left=0,
                top=0,
                width=1200,
                height=800,
            ),
            _win_record(process_id=124, left=20, top=20, width=2000, height=1000),
            _win_record(process_id=125, left=1000, top=600, width=1000, height=1000),
            _win_record(process_id=126, left=200, top=100, width=100, height=100),
        ),
    )

    windows = WindowsScreenWindowProvider(api).screen_windows(2.0)

    assert windows == (
        ScreenWindow(0, 0, 600, 400),
        ScreenWindow(450, 275, 150, 125),
    )


def test_windows_provider_without_monitor_or_scale_returns_nothing() -> None:
    api = _FakeWindowsApi(None, (_win_record(),))

    assert WindowsScreenWindowProvider(api).screen_windows(2.0) == ()
    assert WindowsScreenWindowProvider(api).screen_windows(0) == ()


class _FakeMacApi:
    def __init__(
        self,
        display: tuple[float, float, float, float] | None,
        windows: tuple[_MacWindowRecord, ...],
    ) -> None:
        self.display = display
        self.items = windows

    def target_display_bounds(self) -> tuple[float, float, float, float] | None:
        return self.display

    def windows(self) -> tuple[_MacWindowRecord, ...]:
        return self.items


def _mac_record(
    *,
    process_id: int = 123,
    owner_name: str = "ExampleApp",
    layer: int = 0,
    alpha: float = 1.0,
    left: float = 0.0,
    top: float = 0.0,
    width: float = 300.0,
    height: float = 200.0,
) -> _MacWindowRecord:
    return _MacWindowRecord(
        process_id=process_id,
        owner_name=owner_name,
        layer=layer,
        alpha=alpha,
        left=left,
        top=top,
        width=width,
        height=height,
    )


def test_mac_provider_filters_orders_and_makes_windows_display_local() -> None:
    api = _FakeMacApi(
        (100.0, 200.0, 1000.0, 800.0),
        (
            _mac_record(process_id=os.getpid()),
            _mac_record(owner_name="WindowManager"),
            _mac_record(layer=1),
            _mac_record(alpha=0.0),
            _mac_record(left=110.0, top=220.0, width=300.0, height=200.0),
            _mac_record(left=50.0, top=170.0, width=200.0, height=150.0),
            _mac_record(left=50.0, top=50.0, width=50.0, height=50.0),
            _mac_record(left=1200.0, top=200.0, width=400.0, height=300.0),
        ),
    )

    windows = MacScreenWindowProvider(api).screen_windows(2.0)

    assert windows == (
        ScreenWindow(10, 20, 300, 200),
        ScreenWindow(0, 0, 150, 120),
    )


def test_mac_provider_without_display_returns_nothing() -> None:
    api = _FakeMacApi(None, (_mac_record(),))

    assert MacScreenWindowProvider(api).screen_windows(2.0) == ()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows-native window listing")
def test_windows_native_window_enumeration_runs() -> None:
    assert isinstance(WindowsScreenWindowProvider().screen_windows(1.0), tuple)


@pytest.mark.skipif(sys.platform != "darwin", reason="macOS-native window listing")
def test_mac_native_window_enumeration_runs() -> None:
    if not MacScreenPermission().is_granted():
        pytest.skip("macOS Screen Recording permission is not granted")
    assert isinstance(MacScreenWindowProvider().screen_windows(2.0), tuple)
