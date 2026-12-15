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

Continuous Searches part of the database: the searches in the left sidebar that the
background service re-runs every CONTINUOUS_SEARCH_INTERVAL, the products each of them
has already seen, and the notifications they produced.

For every continuous search the database remembers the current cheapest product and
the current best deal (the gold product). A re-run only notifies the user about a
product it has never seen before (by product key) that is cheaper than the current
cheapest or that became the new best deal.
"""

from src.core import settings
from src.database import caches, database

CHEAPER = "cheaper"
BETTER_DEAL = "better_deal"


def baseline_of(products):
    """Returns (cheapest_key, cheapest_price, best_deal_key) of a ranked product list.
    The best deal is the product with the most points; the results are ordered best
    first, so it is the first product."""
    cheapest_key, cheapest_price = None, None
    for product in products:
        value = database.price_value(product.get("price"))
        if value is not None and (cheapest_price is None or value < cheapest_price):
            cheapest_key, cheapest_price = database.product_key(product), value
    best_key = None
    if products:
        best = max(products, key=lambda item: item.get("points") or 0)
        best_key = database.product_key(best)
    return cheapest_key, cheapest_price, best_key


def add_continuous_search(query):
    """Adds a continuous search (or returns the existing one) and seeds it with the
    results already cached for the query, so the products the user has just seen are
    never reported as new. Returns the search row."""
    key = database.query_key(query)
    cached = caches.get_cached_results(query) or []
    cheapest_key, cheapest_price, best_key = baseline_of(cached)
    timestamp = database.now()
    # The query was just searched when its results are cached, so wait one interval.
    next_run_at = (
        timestamp + settings.CONTINUOUS_SEARCH_INTERVAL if cached else timestamp
    )

    with database.connect() as conn:
        existing = conn.execute(
            "SELECT * FROM continuous_searches WHERE query_key = ?", (key,)
        ).fetchone()
        if existing is not None:
            return existing

        cursor = conn.execute(
            "INSERT INTO continuous_searches (query, query_key, created_at, "
            "last_run_at, next_run_at, cheapest_product_key, cheapest_price, "
            "best_deal_product_key) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                query.strip(),
                key,
                timestamp,
                timestamp if cached else None,
                next_run_at,
                cheapest_key,
                cheapest_price,
                best_key,
            ),
        )
        search_id = cursor.lastrowid
        conn.executemany(
            "INSERT OR IGNORE INTO continuous_search_known_products "
            "(search_id, product_key, first_seen_at) VALUES (?, ?, ?)",
            [(search_id, database.product_key(p), timestamp) for p in cached],
        )
        return conn.execute(
            "SELECT * FROM continuous_searches WHERE id = ?", (search_id,)
        ).fetchone()


def remove_continuous_search(search_id):
    """Removes a continuous search with its known products and notifications. Its
    cached results are kept, and expire like any other cached search."""
    with database.connect() as conn:
        conn.execute("DELETE FROM continuous_searches WHERE id = ?", (search_id,))


def get_continuous_search(search_id):
    with database.connect() as conn:
        return conn.execute(
            "SELECT * FROM continuous_searches WHERE id = ?", (search_id,)
        ).fetchone()


def find_continuous_search(query):
    with database.connect() as conn:
        return conn.execute(
            "SELECT * FROM continuous_searches WHERE query_key = ?",
            (database.query_key(query),),
        ).fetchone()


def list_continuous_searches():
    with database.connect() as conn:
        return conn.execute(
            "SELECT * FROM continuous_searches ORDER BY created_at"
        ).fetchall()


def due_continuous_searches():
    with database.connect() as conn:
        return conn.execute(
            "SELECT * FROM continuous_searches WHERE next_run_at <= ? "
            "ORDER BY next_run_at",
            (database.now(),),
        ).fetchall()


def next_run_time():
    """Returns the earliest next_run_at of all continuous searches, or None."""
    with database.connect() as conn:
        row = conn.execute(
            "SELECT MIN(next_run_at) AS next_run_at FROM continuous_searches"
        ).fetchone()
    return row["next_run_at"]


def known_product_keys(search_id):
    with database.connect() as conn:
        rows = conn.execute(
            "SELECT product_key FROM continuous_search_known_products "
            "WHERE search_id = ?",
            (search_id,),
        ).fetchall()
    return {row["product_key"] for row in rows}


def record_run(search_id, products, notifications):
    """Saves a successful re-run: remembers the new products, moves the cheapest and
    best-deal baseline to the latest results, stores the notifications and schedules
    the next run. Does nothing if the search was removed meanwhile."""
    cheapest_key, cheapest_price, best_key = baseline_of(products)
    timestamp = database.now()
    with database.connect() as conn:
        if (
            conn.execute(
                "SELECT 1 FROM continuous_searches WHERE id = ?", (search_id,)
            ).fetchone()
            is None
        ):
            return
        conn.executemany(
            "INSERT OR IGNORE INTO continuous_search_known_products "
            "(search_id, product_key, first_seen_at) VALUES (?, ?, ?)",
            [(search_id, database.product_key(p), timestamp) for p in products],
        )
        conn.execute(
            "UPDATE continuous_searches SET last_run_at = ?, next_run_at = ?, "
            "last_error = NULL, cheapest_product_key = ?, cheapest_price = ?, "
            "best_deal_product_key = ? WHERE id = ?",
            (
                timestamp,
                timestamp + settings.CONTINUOUS_SEARCH_INTERVAL,
                cheapest_key,
                cheapest_price,
                best_key,
                search_id,
            ),
        )
        for notification in notifications:
            conn.execute(
                "INSERT INTO continuous_search_notifications (search_id, kind, "
                "product_key, product_name, store_name, price, product_url, message, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    search_id,
                    notification["kind"],
                    notification["product_key"],
                    notification["product_name"],
                    notification["store_name"],
                    notification["price"],
                    notification["product_url"],
                    notification["message"],
                    timestamp,
                ),
            )


def record_failure(search_id, error):
    """Keeps the previous results and tries again at the next interval."""
    timestamp = database.now()
    with database.connect() as conn:
        conn.execute(
            "UPDATE continuous_searches SET last_run_at = ?, next_run_at = ?, "
            "last_error = ? WHERE id = ?",
            (
                timestamp,
                timestamp + settings.CONTINUOUS_SEARCH_INTERVAL,
                str(error)[:500],
                search_id,
            ),
        )


def unseen_notifications(search_id):
    with database.connect() as conn:
        return conn.execute(
            "SELECT * FROM continuous_search_notifications "
            "WHERE search_id = ? AND seen = 0 ORDER BY created_at",
            (search_id,),
        ).fetchall()


def mark_notifications_seen(search_id):
    with database.connect() as conn:
        conn.execute(
            "UPDATE continuous_search_notifications SET seen = 1 WHERE search_id = ?",
            (search_id,),
        )


def reschedule(interval):
    """Applies a new CONTINUOUS_SEARCH_INTERVAL to the already scheduled runs."""
    with database.connect() as conn:
        conn.execute(
            "UPDATE continuous_searches "
            "SET next_run_at = COALESCE(last_run_at, created_at) + ?",
            (interval,),
        )
