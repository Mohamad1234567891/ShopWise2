"""The four parts of the database and the continuous search comparison rules."""

import unittest

from helpers import IsolatedTestCase, product

from src.core import settings
from src.database import bookmarks, caches, continuous_searches, database
from src.services import continuous_search_runner as runner

A = product("Cable A", "1.299,00 TL", 5.0, "https://www.store.com/a?utm_source=x&id=1")
B = product("Cable B", "999,90 TL", 3.0, "https://store.com/b")


def age_cache(seconds):
    with database.connect() as conn:
        conn.execute("UPDATE cached_searches SET updated_at = updated_at - ?", (seconds,))


class ProductLinkingTests(IsolatedTestCase):
    def test_price_values(self):
        self.assertEqual(database.price_value("1.299,00 TL"), 1299.0)
        self.assertEqual(database.price_value("$799.99"), 799.99)
        self.assertEqual(database.price_value("199.00 TRY"), 199.0)
        self.assertIsNone(database.price_value("N/A"))
        self.assertIsNone(database.price_value(None))

    def test_same_store_page_same_key(self):
        same_page = dict(A, productURL="http://store.com/a?id=1&utm_medium=y")
        self.assertEqual(database.product_key(A), database.product_key(same_page))
        self.assertNotEqual(database.product_key(A), database.product_key(B))

    def test_query_key(self):
        self.assertEqual(database.query_key("  USB   Cable "), "usb cable")


class CacheTests(IsolatedTestCase):
    def test_save_and_read(self):
        self.assertIsNone(caches.get_cached_results("usb cable"))
        caches.save_search_results("USB  Cable", [A, B])
        results = caches.get_cached_results("usb cable")
        self.assertEqual([p["productName"] for p in results], ["Cable A", "Cable B"])
        self.assertEqual(results[0]["reviews"], ["good"])

    def test_expires_after_ttl(self):
        caches.save_search_results("usb cable", [A, B])
        age_cache(settings.CACHE_TTL + 5)
        self.assertIsNone(caches.get_cached_results("usb cable"))
        self.assertEqual(caches.purge_expired(), 1)

    def test_empty_results_are_not_cached(self):
        self.assertIsNone(caches.save_search_results("nothing", []))
        self.assertIsNone(caches.get_cached_results("nothing"))

    def test_update_replaces_results(self):
        caches.save_search_results("usb cable", [A, B])
        caches.save_search_results("usb cable", [dict(A, price="1.000 TL")])
        rows = caches.get_cached_rows("usb cable")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["price"], "1.000 TL")


class BookmarkTests(IsolatedTestCase):
    def test_add_list_remove(self):
        key = bookmarks.add_bookmark(A)
        bookmarks.add_bookmark(A)  # bookmarking twice keeps one bookmark
        self.assertEqual(bookmarks.bookmarked_keys(), {key})
        self.assertEqual(bookmarks.list_bookmarks()[0]["productName"], "Cable A")
        bookmarks.remove_bookmark(key)
        self.assertEqual(bookmarks.list_bookmarks(), [])


class ContinuousSearchTests(IsolatedTestCase):
    def setUp(self):
        super().setUp()
        caches.save_search_results("usb cable", [A, B])
        self.search = continuous_searches.add_continuous_search("usb cable")

    def run_with(self, results):
        search = continuous_searches.get_continuous_search(self.search["id"])
        return runner.run_continuous_search(search, lambda query: results)

    def kinds(self, notifications):
        return sorted(n["kind"] for n in notifications)

    def test_seeded_from_cache(self):
        self.assertEqual(self.search["cheapest_price"], 999.9)
        self.assertEqual(self.search["best_deal_product_key"], database.product_key(A))
        self.assertEqual(
            continuous_searches.known_product_keys(self.search["id"]),
            {database.product_key(A), database.product_key(B)},
        )
        self.assertGreater(self.search["next_run_at"], database.now() + 3500)
        again = continuous_searches.add_continuous_search("USB cable")
        self.assertEqual(again["id"], self.search["id"])

    def test_cache_kept_while_continuous(self):
        age_cache(settings.CACHE_TTL + 5)
        self.assertEqual(caches.purge_expired(), 0)
        self.assertTrue(caches.get_cached_results("usb cable"))

    def test_known_product_price_change_updates_cache_without_alert(self):
        self.assertEqual(self.run_with([dict(A, price="1.199,00 TL"), B]), [])
        prices = {r["product_name"]: r["price"] for r in caches.get_cached_rows("usb cable")}
        self.assertEqual(prices["Cable A"], "1.199,00 TL")

    def test_new_cheaper_product(self):
        cheap = product("Cable C", "499 TL", 1.0, "https://store.com/c")
        self.assertEqual(self.kinds(self.run_with([A, B, cheap])), ["cheaper"])
        state = continuous_searches.get_continuous_search(self.search["id"])
        self.assertEqual(state["cheapest_price"], 499.0)
        self.assertEqual(self.run_with([A, B, cheap]), [])  # now known

    def test_new_better_deal(self):
        best = product("Cable D", "1.500 TL", 9.0, "https://store.com/d")
        self.assertEqual(self.kinds(self.run_with([best, A, B])), ["better_deal"])

    def test_new_cheaper_and_better(self):
        both = product("Cable E", "199 TL", 20.0, "https://store.com/e")
        self.assertEqual(
            self.kinds(self.run_with([both, A, B])), ["better_deal", "cheaper"]
        )

    def test_product_that_comes_back_is_not_new(self):
        self.run_with([A])
        self.assertEqual(self.run_with([A, B]), [])

    def test_failed_run_keeps_results(self):
        def broken(query):
            raise RuntimeError("network down")

        search = continuous_searches.get_continuous_search(self.search["id"])
        self.assertEqual(runner.run_continuous_search(search, broken), [])
        self.assertTrue(caches.get_cached_results("usb cable"))
        state = continuous_searches.get_continuous_search(self.search["id"])
        self.assertIn("network down", state["last_error"])

    def test_notifications_seen_and_removal(self):
        self.run_with([product("Cable C", "1 TL", 1.0, "https://store.com/c"), A, B])
        self.assertEqual(len(continuous_searches.unseen_notifications(self.search["id"])), 1)
        continuous_searches.mark_notifications_seen(self.search["id"])
        self.assertEqual(continuous_searches.unseen_notifications(self.search["id"]), [])

        continuous_searches.remove_continuous_search(self.search["id"])
        with database.connect() as conn:
            for table in ("continuous_search_notifications", "continuous_search_known_products"):
                count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
                self.assertEqual(count, 0)

    def test_reschedule(self):
        continuous_searches.reschedule(120)
        state = continuous_searches.get_continuous_search(self.search["id"])
        self.assertAlmostEqual(state["next_run_at"], state["last_run_at"] + 120, delta=1)


class SchemaTests(IsolatedTestCase):
    def test_four_parts(self):
        with database.connect() as conn:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table' "
                    "AND name NOT LIKE 'sqlite_%'"
                )
            }
        self.assertEqual(
            tables,
            {
                "continuous_searches",
                "continuous_search_known_products",
                "continuous_search_notifications",
                "bookmarks",
                "cached_searches",
                "cached_products",
                "settings",
            },
        )


if __name__ == "__main__":
    unittest.main()
