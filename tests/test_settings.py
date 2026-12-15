"""The settings part of the database: defaults, saving, loading and validation."""

import unittest

from helpers import IsolatedTestCase

from src.core import settings
from src.database import database, user_settings


class SettingsTests(IsolatedTestCase):
    def test_every_setting_is_described(self):
        for info in settings.SETTINGS_INFO:
            self.assertIn(info["name"], settings.DEFAULTS)
            # Every default value is itself valid.
            settings.validate(info["name"], settings.DEFAULTS[info["name"]])

    def test_never_edited_uses_defaults(self):
        self.assertEqual(user_settings.apply_saved_settings(), {})
        self.assertEqual(settings.current_values(), settings.DEFAULTS)

    def test_saved_values_survive_a_restart(self):
        user_settings.save_settings(
            {"MAX_PRODUCTS": 12, "GET_REVIEWS": False, "KEEP_MIN_FACTOR": 0.3}
        )
        settings.restore_defaults()  # simulates closing the app
        user_settings.apply_saved_settings()  # simulates opening it again
        self.assertEqual(settings.MAX_PRODUCTS, 12)
        self.assertIs(settings.GET_REVIEWS, False)
        self.assertEqual(settings.KEEP_MIN_FACTOR, 0.3)
        self.assertEqual(settings.BROWSER_TABS, settings.DEFAULTS["BROWSER_TABS"])

    def test_default_values_are_not_stored(self):
        user_settings.save_settings({"MAX_PRODUCTS": 12})
        user_settings.save_settings({"MAX_PRODUCTS": settings.DEFAULTS["MAX_PRODUCTS"]})
        with database.connect() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM settings").fetchone()[0], 0)

    def test_no_limit_value(self):
        user_settings.save_settings({"MAX_REVIEW_PAGES": None})
        settings.restore_defaults()
        user_settings.apply_saved_settings()
        self.assertIsNone(settings.MAX_REVIEW_PAGES)

    def test_invalid_values_are_rejected_and_nothing_saved(self):
        with self.assertRaises(ValueError):
            user_settings.save_settings({"MAX_PRODUCTS": 12, "BROWSER_TABS": 0})
        self.assertEqual(user_settings.load_saved_settings(), {})
        for name, value in [
            ("BROWSER_TABS", "abc"),
            ("GET_REVIEWS", "maybe"),
            ("KEEP_MAX_FACTOR", 0.5),
            ("UNKNOWN", 1),
        ]:
            with self.assertRaises(ValueError):
                settings.validate(name, value)

    def test_text_values_from_the_cli(self):
        self.assertIs(settings.validate("VERBOSE", "yes"), True)
        self.assertEqual(settings.validate("REQUEST_TIMEOUT", " 30 "), 30)
        self.assertIsNone(settings.validate("MAX_PRODUCTS", "none"))
        self.assertEqual(settings.validate("CLUSTER_GAP_FACTOR", "2.5"), 2.5)

    def test_reset(self):
        user_settings.save_settings({"MAX_PRODUCTS": 12})
        user_settings.reset_settings()
        self.assertEqual(settings.MAX_PRODUCTS, settings.DEFAULTS["MAX_PRODUCTS"])
        self.assertEqual(user_settings.load_saved_settings(), {})


if __name__ == "__main__":
    unittest.main()
