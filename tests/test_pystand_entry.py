from __future__ import annotations

import multiprocessing
import sys


def test_pystand_entry_sets_frozen_before_multiprocessing_support(monkeypatch):
    previous_write_bytecode = sys.dont_write_bytecode
    from scripts import pystand_entry

    monkeypatch.setattr(sys, "dont_write_bytecode", previous_write_bytecode)
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    calls: list[bool] = []

    def fake_freeze_support() -> None:
        calls.append(bool(getattr(sys, "frozen", False)))

    monkeypatch.setattr(multiprocessing, "freeze_support", fake_freeze_support)
    pystand_entry._prepare_multiprocessing()

    assert calls == [True]
    assert sys.frozen is True
