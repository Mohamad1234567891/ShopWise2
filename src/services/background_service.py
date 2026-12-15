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

The ShopWise2 background service: re-runs every continuous search once per
CONTINUOUS_SEARCH_INTERVAL, keeps their cache up to date, sends a desktop
notification when a cheaper product or a better deal is found, and deletes expired
caches. It runs as its own process (started by the GUI, the CLI and at login), so it
keeps working while the app is closed, and it exits by itself when no continuous
search is left.

It is a small Qt application: the searches run in a worker thread while the main
thread owns the tray icon ("Open ShopWise2" / "Stop background search") and shows
the notifications.

Run it manually with:  python src/services/background_service.py
                  or:  python -m src.services.background_service
"""

import os
import sys
import threading
import time
from pathlib import Path

if __package__ in (None, ""):
    # Started as a script (login items run it by path): make 'src' importable.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from src.database import database  # noqa: E402

LOCK_FILE_NAME = "background_service.lock"
LOG_FILE_NAME = "background_service.log"
MAX_LOG_BYTES = 1_000_000
# Upper bound of one sleep, so removed/added searches are noticed quickly.
MAX_SLEEP_SECONDS = 60


class SingleInstanceLock:
    """An OS-level file lock: only one background service runs at a time. The OS
    releases it automatically when the process ends, even if it crashes."""

    def __init__(self, path):
        self.path = path
        self.file = None

    def acquire(self):
        self.file = open(self.path, "a+")
        try:
            if sys.platform.startswith("win"):
                import msvcrt

                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(self.file.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            self.file = None
            return False
        return True


def _redirect_output(folder):
    """The detached service has no terminal: its output goes to a log file."""
    log_path = folder / LOG_FILE_NAME
    if log_path.exists() and log_path.stat().st_size > MAX_LOG_BYTES:
        log_path.unlink()
    log = open(log_path, "a", buffering=1, encoding="utf-8", errors="replace")
    sys.stdout = sys.stderr = log


def log(message):
    print(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}", flush=True)


def _hide_macos_dock_icon():
    """A background service should not show a Dock icon on macOS. Python has no
    Info.plist to say so, so the app switches itself to an 'accessory' app through
    the Objective-C runtime, called with ctypes."""
    if sys.platform != "darwin":
        return
    try:
        import ctypes
        import ctypes.util

        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        objc.objc_getClass.restype = ctypes.c_void_p
        objc.objc_getClass.argtypes = [ctypes.c_char_p]
        objc.sel_registerName.restype = ctypes.c_void_p
        objc.sel_registerName.argtypes = [ctypes.c_char_p]

        send = objc.objc_msgSend
        send.restype = ctypes.c_void_p
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        application = send(
            objc.objc_getClass(b"NSApplication"),
            objc.sel_registerName(b"sharedApplication"),
        )
        send.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long]
        accessory = 1  # NSApplicationActivationPolicyAccessory
        send(application, objc.sel_registerName(b"setActivationPolicy:"), accessory)
    except Exception as exc:  # cosmetic only
        log(f"Could not hide the Dock icon: {exc!r}")


class SearchLoop:
    """The scheduling loop. Runs in a worker thread; calls notify(title, message)
    for every alert and on_finished() when it stops."""

    def __init__(self, notify, on_finished):
        self.notify = notify
        self.on_finished = on_finished
        self.stop_event = threading.Event()

    def stop(self):
        self.stop_event.set()

    def run(self):
        try:
            self._run()
        except Exception as exc:
            log(f"Background search loop crashed: {exc!r}")
        finally:
            self.on_finished()

    def _run(self):
        # Imported here so a second instance exits before loading the scraping stack.
        from src.database import caches, continuous_searches, user_settings
        from src.services import autostart, continuous_search_runner

        while not self.stop_event.is_set():
            user_settings.apply_saved_settings()  # pick up edits made in the app
            removed = caches.purge_expired()
            if removed:
                log(f"Deleted {removed} expired cached search(es).")

            if not continuous_searches.list_continuous_searches():
                autostart.disable()
                log("No continuous searches left - exiting.")
                return

            for search in continuous_searches.due_continuous_searches():
                if self.stop_event.is_set():
                    return
                # The user may have removed it while another search was running.
                if continuous_searches.get_continuous_search(search["id"]) is None:
                    continue
                log(f"Re-searching '{search['query']}'.")
                found = continuous_search_runner.run_continuous_search(search)
                for notification in found:
                    log(notification["message"])
                    title = (
                        "ShopWise2: cheaper product found"
                        if notification["kind"] == continuous_searches.CHEAPER
                        else "ShopWise2: better deal found"
                    )
                    self.notify(title, notification["message"])

            next_run = continuous_searches.next_run_time()
            wait = MAX_SLEEP_SECONDS if next_run is None else next_run - database.now()
            self.stop_event.wait(min(max(wait, 1), MAX_SLEEP_SECONDS))


def run_service():
    """Starts the Qt application, the tray icon and the search loop."""
    if sys.platform.startswith("linux") and not (
        os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")
    ):
        # No graphical session (e.g. a server): run without windows; notifications
        # still go through D-Bus when available.
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

    from PySide6.QtCore import QObject, Signal, Slot
    from PySide6.QtWidgets import QApplication

    from src.gui.components.emoji_icon import emoji_icon
    from src.services import launcher, notifier

    class Bridge(QObject):
        """Carries calls from the worker thread to the Qt main thread: the bridge
        lives in the main thread, so Qt queues its slots there."""

        notify = Signal(str, str)
        finished = Signal()

        def __init__(self):
            super().__init__()
            self.alerts = None

        @Slot(str, str)
        def show_notification(self, title, message):
            if self.alerts is None or not self.alerts.notify(title, message):
                log("No desktop notification system available.")

    app = QApplication.instance() or QApplication(sys.argv[:1])
    app.setApplicationName("ShopWise2")
    app.setQuitOnLastWindowClosed(False)
    _hide_macos_dock_icon()

    bridge = Bridge()
    loop = SearchLoop(bridge.notify.emit, bridge.finished.emit)

    def stop():
        log("Stopped from the tray icon.")
        loop.stop()
        app.quit()

    alerts = notifier.Notifier(
        emoji_icon("🛒"), on_open_app=launcher.open_gui, on_stop=stop
    )
    bridge.alerts = alerts
    bridge.notify.connect(bridge.show_notification)
    bridge.finished.connect(app.quit)

    worker = threading.Thread(target=loop.run, name="continuous-searches", daemon=True)
    worker.start()
    app.exec()
    loop.stop()
    alerts.hide()
    worker.join(timeout=5)
    return not worker.is_alive()


def main():
    folder = database.data_directory()
    lock = SingleInstanceLock(folder / LOCK_FILE_NAME)
    if not lock.acquire():
        return  # another background service is already running
    if not sys.stdout or not sys.stdout.isatty():
        _redirect_output(folder)
    log(f"Background service started (pid {os.getpid()}).")
    try:
        finished_cleanly = run_service()
    except KeyboardInterrupt:
        log("Stopped by user.")
        finished_cleanly = True
    except Exception as exc:
        log(f"Background service crashed: {exc!r}")
        raise
    if not finished_cleanly:
        # A search was still running in the worker thread: leave without waiting.
        os._exit(0)


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    main()
