"""The GUI (run offscreen): sidebars, bookmarks, Continues Search, settings panel and
the regressions that used to print errors."""

import os
import subprocess
import sys
import unittest
from unittest import mock

from helpers import PROJECT_ROOT, IsolatedTestCase, product, qt_app

from PySide6.QtCore import QEvent, QPointF
from PySide6.QtGui import QEnterEvent
from PySide6.QtWidgets import QDialog

from src.core import settings
from src.database import bookmarks, caches, continuous_searches, database
from src.gui.components.saved_card import SidebarProductCard
from src.gui.components.settings_dialog import SettingsDialog
from src.gui.core import window as window_module
from src.services import autostart

PRODUCTS = [
    product("Cable A", "100 TL", 5, "https://store.com/a", "gold"),
    product("Cable B", "90 TL", 3, "https://store.com/b", "blue"),
]
KEY_A = None


class GuiTestCase(IsolatedTestCase):
    def setUp(self):
        super().setUp()
        global KEY_A
        KEY_A = database.product_key(PRODUCTS[0])
        self.app = qt_app()
        # Never start a real background service from the tests.
        patcher = mock.patch("src.services.launcher.ensure_service_running")
        self.launched = patcher.start()
        self.addCleanup(patcher.stop)
        self.windows = []

    def tearDown(self):
        for window in self.windows:
            window.refresh_timer.stop()
            window.close()
            window.deleteLater()
        self.app.processEvents()
        super().tearDown()

    def new_window(self):
        window = window_module.Window()
        window.show()
        self.app.processEvents()
        self.windows.append(window)
        return window

    def show_results(self, window, query="usb cable"):
        window.pending_query = query
        window.on_results([dict(p) for p in PRODUCTS], {})
        self.app.processEvents()


class WindowTests(GuiTestCase):
    def test_start_state(self):
        window = self.new_window()
        self.assertEqual(window.left_sidebar.app_title_label.text(), "ShopWise2")
        self.assertEqual(window.search_bar.continue_search_btn.text(), "Continues Search")
        self.assertFalse(window.search_bar.continue_search_btn.isEnabled())
        self.assertEqual(window.saved_header_label.text(), "SAVED (0)")
        self.assertEqual(window.left_sidebar.title_label.text(), "CONTINUES SEARCHES (0)")

    def test_results_are_cached_and_shown_instantly_again(self):
        window = self.new_window()
        self.show_results(window)
        self.assertTrue(caches.get_cached_results("usb cable"))
        self.assertTrue(window.search_bar.continue_search_btn.isEnabled())
        window.on_search("USB   Cable")
        self.assertIsNone(window.worker)  # no scraping: served from the cache
        self.assertEqual(len(window.result_cards), 2)

    def test_bookmarks(self):
        window = self.new_window()
        self.show_results(window)
        card = window.result_cards[KEY_A]
        card.bookmark_click()
        self.app.processEvents()
        self.assertEqual(window.saved_header_label.text(), "SAVED (1)")
        self.assertEqual(len(bookmarks.list_bookmarks()), 1)
        card.bookmark_click()
        self.app.processEvents()
        self.assertEqual(window.saved_header_label.text(), "SAVED (0)")
        self.assertEqual(bookmarks.list_bookmarks(), [])

    def test_continues_search_and_persistence(self):
        window = self.new_window()
        self.show_results(window)
        window.result_cards[KEY_A].bookmark_click()
        window.search_bar.continue_search_btn.click()
        self.app.processEvents()
        self.assertTrue(self.launched.called)
        self.assertTrue(autostart.is_enabled())
        self.assertEqual(len(window.left_sidebar.history.cards), 1)
        self.assertFalse(window.search_bar.continue_search_btn.isEnabled())

        # Reopening the app brings both sidebars back from the database.
        reopened = self.new_window()
        self.assertEqual(reopened.saved_header_label.text(), "SAVED (1)")
        self.assertEqual(len(reopened.left_sidebar.history.cards), 1)
        reopened.display_results("usb cable", caches.get_cached_results("usb cable"))
        self.assertTrue(reopened.result_cards[KEY_A].is_bookmarked)

        # Removing the bookmark from the sidebar clears the result card too.
        reopened.remove_saved_card(KEY_A)
        self.assertFalse(reopened.result_cards[KEY_A].is_bookmarked)

        # Removing the last continuous search removes the login entry.
        search_id = continuous_searches.list_continuous_searches()[0]["id"]
        reopened.left_sidebar.history._on_remove(search_id)
        self.app.processEvents()
        self.assertEqual(continuous_searches.list_continuous_searches(), [])
        self.assertFalse(autostart.is_enabled())

    def test_alert_dot(self):
        window = self.new_window()
        self.show_results(window)
        window.search_bar.continue_search_btn.click()
        search_id = continuous_searches.list_continuous_searches()[0]["id"]
        alert = {
            "kind": "cheaper",
            "product_key": "k",
            "product_name": "C",
            "store_name": "s",
            "price": "1",
            "product_url": "u",
            "message": "Cheaper found",
        }
        continuous_searches.record_run(search_id, PRODUCTS, [alert])
        window.refresh_from_database()
        card = window.left_sidebar.history.card(search_id)
        self.assertTrue(card.alert_label.isVisibleTo(card))
        window.on_continuous_search_clicked(search_id)
        self.assertFalse(card.alert_label.isVisibleTo(card))
        self.assertEqual(continuous_searches.unseen_notifications(search_id), [])


class RegressionTests(GuiTestCase):
    def test_saved_card_hover_does_not_touch_deleted_shadow(self):
        """Used to print 'Internal C++ object (QGraphicsDropShadowEffect) already
        deleted' when hovering a bookmarked card in the right sidebar."""
        card = SidebarProductCard("store.com", "Cable", "N/A", "1 TL", 4.0)
        card.show()
        self.app.processEvents()
        point = QPointF(5, 5)
        card.enterEvent(QEnterEvent(point, point, point))
        card.leaveEvent(QEvent(QEvent.Leave))
        card.close()

    def test_bookmark_button_hover(self):
        window = self.new_window()
        self.show_results(window)
        card = window.result_cards[KEY_A]
        card.eventFilter(card.bookmark_btn, QEvent(QEvent.Enter))
        card.eventFilter(card.bookmark_btn, QEvent(QEvent.Leave))


class SettingsPanelTests(GuiTestCase):
    def test_dialog_round_trip(self):
        dialog = SettingsDialog(settings.DEFAULTS)
        self.assertEqual(dialog.values(), settings.DEFAULTS)
        dialog.fields["MAX_PRODUCTS"].setValue(dialog.fields["MAX_PRODUCTS"].minimum())
        dialog.fields["GET_REVIEWS"].setChecked(False)
        values = dialog.values()
        self.assertIsNone(values["MAX_PRODUCTS"])  # "No limit"
        self.assertIs(values["GET_REVIEWS"], False)
        dialog.fields["MAX_PRODUCTS"].setValue(50)
        dialog.defaults_button.click()
        self.assertEqual(dialog.values(), settings.DEFAULTS)
        dialog.close()

    def _fake_dialog(self, result, values):
        class FakeDialog:
            def __init__(self, *args, **kwargs):
                pass

            def exec(self):
                return result

            def values(self):
                return values

        return FakeDialog

    def test_save_applies_and_survives_restart(self):
        window = self.new_window()
        edited = dict(settings.DEFAULTS, MAX_PRODUCTS=7, GUI_REFRESH_INTERVAL=45)
        fake = self._fake_dialog(QDialog.Accepted, edited)
        with mock.patch.object(window_module, "SettingsDialog", fake):
            window.open_settings()
        self.assertEqual(settings.MAX_PRODUCTS, 7)
        self.assertEqual(window.refresh_timer.interval(), 45000)

        from src.database import user_settings

        settings.restore_defaults()
        user_settings.apply_saved_settings()
        self.assertEqual(settings.MAX_PRODUCTS, 7)

    def test_cancel_changes_nothing(self):
        window = self.new_window()
        edited = dict(settings.DEFAULTS, MAX_PRODUCTS=7)
        fake = self._fake_dialog(QDialog.Rejected, edited)
        with mock.patch.object(window_module, "SettingsDialog", fake):
            window.open_settings()
        self.assertEqual(settings.MAX_PRODUCTS, settings.DEFAULTS["MAX_PRODUCTS"])


class EntryPointTests(IsolatedTestCase):
    def test_gui_starts_without_errors(self):
        """Starts the real 'python -m src.cli gui' for a few seconds and checks that
        nothing was printed to stderr (no tracebacks, no Qt errors)."""
        environment = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        process = subprocess.Popen(
            [sys.executable, "-m", "src.cli", "gui"],
            cwd=PROJECT_ROOT,
            env=environment,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            process.wait(timeout=8)
            self.fail("the GUI exited by itself: " + process.stderr.read())
        except subprocess.TimeoutExpired:
            pass  # still running: it started fine
        process.kill()
        _out, errors = process.communicate()
        errors = "\n".join(
            line
            for line in errors.splitlines()
            # Harmless Qt notes some platforms print for the offscreen backend.
            if "propagateSizeHints" not in line and "QFont::" not in line
        )
        self.assertNotIn("Traceback", errors)
        self.assertNotIn("Error", errors)


if __name__ == "__main__":
    unittest.main()
