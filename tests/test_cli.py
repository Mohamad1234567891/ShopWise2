"""The command line: arguments, the ShopWise2 menus and the result actions."""

import io
import os
import subprocess
import sys
import unittest
from unittest import mock

from helpers import PROJECT_ROOT, IsolatedTestCase, product

from rich.console import Console

from src.core import arguments_parser, cli_menus, cli_renderer, settings
from src.database import bookmarks, caches, continuous_searches, user_settings

PRODUCTS = [
    product("Cable A", "100 TL", 5, "https://store.com/a", "gold"),
    product("Cable B", "90 TL", 3, "https://store.com/b", "blue"),
]


def terminal_console():
    """A console that behaves like an interactive terminal, writing to a buffer."""
    return Console(file=io.StringIO(), force_terminal=True, width=150)


def answers(*replies):
    """Feeds the given replies to the interactive prompts."""
    return mock.patch("rich.prompt.Prompt.ask", side_effect=list(replies))


class ArgumentTests(unittest.TestCase):
    def test_product_search(self):
        args = arguments_parser.parse_arguments(["usb", "cable", "--max-products", "3"])
        self.assertEqual(args.product_name, "usb cable")
        self.assertEqual(args.max_products, 3)

    def test_menus_without_product(self):
        args = arguments_parser.parse_arguments(["--bookmarks", "--settings"])
        self.assertTrue(args.bookmarks and args.settings)
        self.assertEqual(args.product_name, "")

    def test_product_or_menu_required(self):
        with mock.patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit):
            arguments_parser.parse_arguments([])


class ResultActionTests(IsolatedTestCase):
    def setUp(self):
        super().setUp()
        caches.save_search_results("usb cable", PRODUCTS)
        patcher = mock.patch("src.services.launcher.ensure_service_running")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.console = terminal_console()
        patcher = mock.patch.object(cli_renderer, "_make_console", lambda: self.console)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_bookmark_and_continuous_search_from_results(self):
        with answers("b 1", "c", "q"):
            new_search = cli_renderer.display_on_cli(PRODUCTS, query="usb cable")
        self.assertFalse(new_search)
        self.assertEqual(len(bookmarks.list_bookmarks()), 1)
        self.assertEqual(len(continuous_searches.list_continuous_searches()), 1)
        output = self.console.file.getvalue()
        self.assertIn("Bookmarked", output)
        self.assertIn("is now a continues search", output)

    def test_unbookmark_and_new_search(self):
        bookmarks.add_bookmark(PRODUCTS[0])
        with answers("b 1", "s"):
            self.assertTrue(cli_renderer.display_on_cli(PRODUCTS, query="usb cable"))
        self.assertEqual(bookmarks.list_bookmarks(), [])

    def test_bookmarks_menu_remove(self):
        bookmarks.add_bookmark(PRODUCTS[0])
        with answers("r 1"):
            cli_menus.bookmarks_menu(self.console)
        self.assertEqual(bookmarks.list_bookmarks(), [])

    def test_continuous_menu_view_and_remove(self):
        search = continuous_searches.add_continuous_search("usb cable")
        with answers("1", "q", "r 1"):
            cli_menus.continuous_searches_menu(self.console)
        self.assertEqual(continuous_searches.list_continuous_searches(), [])
        self.assertIn("Latest results", self.console.file.getvalue())
        self.assertIsNotNone(search)


class SettingsMenuTests(IsolatedTestCase):
    def test_edit_and_save(self):
        console = terminal_console()
        with answers("1 12", "3 no", "x", "1 abc", "s"):
            cli_menus.settings_menu(console)
        settings.restore_defaults()
        user_settings.apply_saved_settings()
        self.assertEqual(settings.MAX_PRODUCTS, 12)
        self.assertIs(settings.GET_REVIEWS, False)
        self.assertIn("expected a whole number", console.file.getvalue())

    def test_cancel(self):
        with answers("1 12", "c"):
            cli_menus.settings_menu(terminal_console())
        self.assertEqual(user_settings.load_saved_settings(), {})
        self.assertEqual(settings.MAX_PRODUCTS, settings.DEFAULTS["MAX_PRODUCTS"])


def run_cli(*arguments):
    return subprocess.run(
        [sys.executable, "-m", "src.cli", *arguments],
        cwd=PROJECT_ROOT,
        env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=300,
    )


class CliProcessTests(IsolatedTestCase):

    def test_menus_run(self):
        bookmarks.add_bookmark(PRODUCTS[0])
        result = run_cli("--bookmarks", "--continuous-searches", "--settings")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Bookmarks (1)", result.stdout)
        self.assertIn("No continues searches yet", result.stdout)
        self.assertIn("Settings", result.stdout)

    def test_cached_search_is_instant(self):
        caches.save_search_results("usb cable", PRODUCTS)
        result = run_cli("usb", "cable")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Showing the cached results", result.stdout)
        self.assertIn("Cable A", result.stdout)


@unittest.skipUnless(
    os.environ.get("SHOPWISE2_LIVE_TESTS") == "1",
    "live store search (set SHOPWISE2_LIVE_TESTS=1 to run it)",
)
class LiveSearchTests(IsolatedTestCase):
    def test_real_search(self):
        result = run_cli("usb", "c", "cable", "--max-products", "3")
        self.assertEqual(result.returncode, 0, result.stderr[-3000:])
        self.assertNotIn("Traceback", result.stderr)
        rows = caches.get_cached_rows("usb c cable")
        print(f"\nlive search found {len(rows)} products")


if __name__ == "__main__":
    unittest.main()
