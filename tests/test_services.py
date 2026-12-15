"""The background service, notifications, login items and the single-instance lock."""

import os
import subprocess
import sys
import time
import unittest
from unittest import mock

from helpers import PROJECT_ROOT, IsolatedTestCase, product, qt_app

from src.database import caches, continuous_searches, database
from src.services import autostart, background_service, continuous_search_runner
from src.services import launcher, notifier


class AutostartTests(IsolatedTestCase):
    def test_enable_and_disable(self):
        autostart.disable()
        self.assertFalse(autostart.is_enabled())
        try:
            autostart.enable()
            self.assertTrue(autostart.is_enabled())
            autostart.enable()  # enabling twice is harmless
            self.assertTrue(autostart.is_enabled())
        finally:
            autostart.disable()
        self.assertFalse(autostart.is_enabled())
        autostart.disable()  # disabling twice is harmless

    def test_command_runs_the_service_script_by_path(self):
        command = launcher.service_command()
        self.assertTrue(os.path.isfile(command[-1]))
        self.assertTrue(command[-1].endswith("background_service.py"))


class NotifierTests(IsolatedTestCase):
    def test_notify_never_raises(self):
        qt_app()
        from src.gui.components.emoji_icon import emoji_icon

        alerts = notifier.Notifier(emoji_icon("🛒"), on_open_app=lambda: None)
        with mock.patch.object(notifier, "_notify_send", return_value=False):
            result = alerts.notify("ShopWise2 test", "Test notification")
        self.assertIsInstance(result, bool)
        alerts.hide()


class SearchLoopTests(IsolatedTestCase):
    def test_due_search_is_rerun_and_notifies(self):
        old = product("Cable A", "500 TL", 1.0, "https://store.com/a")
        new = product("Cable B", "100 TL", 9.0, "https://store.com/b")
        caches.save_search_results("usb cable", [old])
        search = continuous_searches.add_continuous_search("usb cable")
        with database.connect() as conn:
            conn.execute("UPDATE continuous_searches SET next_run_at = 0")

        sent = []
        loop = None

        def notify(title, message):
            sent.append((title, message))
            loop.stop()  # one round is enough for the test

        loop = background_service.SearchLoop(notify, on_finished=lambda: None)
        with mock.patch.object(
            continuous_search_runner, "scrape", return_value=[new, old]
        ):
            loop.run()

        titles = sorted(title for title, _message in sent)
        self.assertEqual(
            titles, ["ShopWise2: better deal found", "ShopWise2: cheaper product found"]
        )
        state = continuous_searches.get_continuous_search(search["id"])
        self.assertGreater(state["next_run_at"], database.now() + 3000)

    def test_loop_ends_when_no_continuous_search_is_left(self):
        finished = []
        loop = background_service.SearchLoop(print, lambda: finished.append(True))
        loop.run()
        self.assertEqual(finished, [True])


class ServiceProcessTests(IsolatedTestCase):
    def run_service(self, timeout=60):
        return subprocess.run(
            [sys.executable, str(launcher.SERVICE_SCRIPT)],
            cwd=self.temp_dir,  # any folder: login items do not set one
            env=dict(os.environ, QT_QPA_PLATFORM="offscreen"),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
        )

    def test_service_starts_and_exits_when_nothing_to_do(self):
        result = self.run_service()
        self.assertEqual(result.returncode, 0, result.stderr)
        log = (database.data_directory() / background_service.LOG_FILE_NAME).read_text(
            encoding="utf-8"
        )
        self.assertIn("Background service started", log)
        self.assertIn("No continuous searches left - exiting.", log)
        self.assertNotIn("Traceback", log + result.stderr)

    def test_only_one_service_runs(self):
        lock = background_service.SingleInstanceLock(
            database.data_directory() / background_service.LOCK_FILE_NAME
        )
        self.assertTrue(lock.acquire())
        try:
            started = time.perf_counter()
            result = self.run_service(timeout=30)
            self.assertEqual(result.returncode, 0)
            self.assertLess(time.perf_counter() - started, 25)
            log_file = database.data_directory() / background_service.LOG_FILE_NAME
            self.assertFalse(log_file.exists())  # the second service exited at once
        finally:
            lock.file.close()


class ProjectFilesTests(unittest.TestCase):
    def test_project_code_is_python_only(self):
        """Every source file of the project is Python (images are allowed)."""
        allowed = {".py", ".svg"}
        for path in (PROJECT_ROOT / "src").rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                self.assertIn(path.suffix, allowed, f"non-Python file: {path}")


if __name__ == "__main__":
    unittest.main()
