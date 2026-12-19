"""Static entry script for the experimental PyStand Windows launcher."""

from __future__ import annotations

import sys

# The launcher uses the embedded Python in isolated mode. Prevent imports from
# writing bytecode next to the application files; runtime data belongs in data/.
sys.dont_write_bytecode = True


def _prepare_multiprocessing() -> None:
    """Make multiprocessing behave as it does under a frozen launcher.

    PyStand does not set ``sys.frozen`` itself, so ``freeze_support`` cannot
    recognize child processes and each one would execute the GUI entry again.
    This is the workaround documented in PyStand issue #21.
    """

    if not getattr(sys, "frozen", False):
        sys.frozen = True
    import multiprocessing

    multiprocessing.freeze_support()


def _write_startup_error() -> None:
    """Leave a readable traceback instead of a blocking message box."""

    import os
    import traceback
    from pathlib import Path

    home = os.environ.get("PYSTAND_HOME")
    if not home:
        return
    try:
        target = Path(home) / "data" / "startup-error.txt"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(traceback.format_exc(), encoding="utf-8")
    except Exception:  # noqa: BLE001, S110 - best-effort diagnostic file
        pass


if __name__ == "__main__":
    _prepare_multiprocessing()
    try:
        from his_ocr.__main__ import main

        raise SystemExit(main())
    except Exception:  # noqa: BLE001 - show a diagnostic file instead of hanging
        _write_startup_error()
        raise SystemExit(1)
