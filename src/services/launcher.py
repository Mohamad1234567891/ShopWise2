"""
This file is part of ShopWise2, an open-source multi-region, multi-store
price-comparison and product-search engine.

Copyright (c) 2026 Muhammed Bekiroğlu and the ShopWise2 contributors.

Original ShopWise2 repository: https://github.com/Mohamad1234567891/ShopWise2

Muhammed Bekiroğlu (ShopWise2 team leader and top contributor) YouTube channel:
    https://www.youtube.com/@ALShajaraComputerScienceInstit

Licensed under the Mozilla Public License 2.0 with Additional Attribution
Terms — see the LICENSE file.
-------------------------------------------------------------------------------------------------------------------------------

Starts the background service (and the GUI) as separate, detached processes, so the
service keeps running after the GUI or the terminal is closed. Starting the service
when it already runs is harmless: the new process sees the lock of the running one
and exits immediately.
"""

import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SERVICE_SCRIPT = PROJECT_ROOT / "src" / "services" / "background_service.py"


def python_executable(windowless=True):
    """On Windows pythonw.exe runs Python without opening a console window."""
    executable = Path(sys.executable)
    if windowless and sys.platform.startswith("win"):
        pythonw = executable.with_name("pythonw.exe")
        if pythonw.exists():
            return str(pythonw)
    return str(executable)


def service_command():
    """The command that runs the background service. It runs the script by its full
    path, so it works from any working directory (login items do not set one)."""
    return [python_executable(), str(SERVICE_SCRIPT)]


def gui_command():
    return [python_executable(), "-m", "src.cli", "gui"]


def _detached_options():
    options = {
        "cwd": str(PROJECT_ROOT),
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.DEVNULL,
        "stderr": subprocess.DEVNULL,
        "close_fds": True,
    }
    if sys.platform.startswith("win"):
        options["creationflags"] = (
            subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
        )
    else:
        options["start_new_session"] = True
    return options


def _start(command, what):
    try:
        return subprocess.Popen(command, **_detached_options())
    except OSError as exc:
        print(f"[!] Could not start the {what}: {exc!r}")
        return None


def ensure_service_running():
    """Launches the background service in its own session/process group so closing
    the GUI (or its terminal) does not stop it."""
    return _start(service_command(), "background service")


def open_gui():
    return _start(gui_command(), "ShopWise2 window")
