"""
Shared test setup. Every test gets its own empty data folder (database, logs) and its
own login-items folder, so the tests never touch the real ShopWise2 data of the user.
Qt runs "offscreen" (no window is shown), so the tests also run on CI machines.
"""

import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def product(name, price, points, url, color="white"):
    """A product dict like the ones the scraper produces."""
    return {
        "storeName": "store.com",
        "productName": name,
        "price": price,
        "rating": 4.5,
        "ratingAmount": "10",
        "imageURL": "N/A",
        "productURL": url,
        "points": points,
        "color": color,
        "reviews": ["good"],
    }


class IsolatedTestCase(unittest.TestCase):
    """Points ShopWise2 at a fresh temporary data folder for every test."""

    def setUp(self):
        self.temp_dir = Path(tempfile.mkdtemp(prefix="shopwise2-test-"))
        self.saved_environment = {
            name: os.environ.get(name)
            for name in (
                "SHOPWISE2_DATA_DIR",
                "SHOPWISE2_AUTOSTART_NAME",
                "XDG_CONFIG_HOME",
            )
        }
        os.environ["SHOPWISE2_DATA_DIR"] = str(self.temp_dir / "data")
        # A login entry of its own (macOS LaunchAgent / Windows registry value),
        # never the real one; Linux also gets its own config folder.
        os.environ["SHOPWISE2_AUTOSTART_NAME"] = f"shopwise2-test-{os.getpid()}"
        os.environ["XDG_CONFIG_HOME"] = str(self.temp_dir / "config")

        from src.core import settings

        settings.restore_defaults()

    def tearDown(self):
        from src.core import settings
        from src.services import autostart

        autostart.disable()  # never leave a test login entry behind
        settings.restore_defaults()
        for name, value in self.saved_environment.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value
        shutil.rmtree(self.temp_dir, ignore_errors=True)


_qt_app = None


def qt_app():
    """The single QApplication shared by all GUI tests."""
    global _qt_app
    from PySide6.QtWidgets import QApplication

    _qt_app = QApplication.instance() or QApplication([])
    return _qt_app
