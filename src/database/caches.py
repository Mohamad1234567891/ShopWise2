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

Caches part of the database: every search's results, so searching the same query
again shows them instantly instead of scraping the stores again.

A cached search expires CACHE_TTL seconds (24 hours) after it was last updated,
unless it is also a continuous search: those are refreshed by the background service
every CONTINUOUS_SEARCH_INTERVAL, so their cache is kept and stays up to date.
"""

import json

from src.core import settings
from src.database import database

_PRODUCT_COLUMNS = """
    search_id, product_key, position, store_name, product_name, image_url, price, price_value,
    rating, rating_amount, product_url, color, points, product_json, first_seen_at,
    updated_at
"""


def _is_continuous(conn, query_key):
    row = conn.execute(
        "SELECT 1 FROM continuous_searches WHERE query_key = ?", (query_key,)
    ).fetchone()
    return row is not None


def get_cached_search(query):
    """Returns the cached_searches row of a query if it is still valid, else None."""
    key = database.query_key(query)
    with database.connect() as conn:
        row = conn.execute(
            "SELECT * FROM cached_searches WHERE query_key = ?", (key,)
        ).fetchone()
        if row is None:
            return None
        if database.now() - row[
            "updated_at"
        ] > settings.CACHE_TTL and not _is_continuous(conn, key):
            return None
        return row


def get_cached_results(query):
    """Returns the cached products of a query, in their displayed order, or None when
    the query is not cached (or its cache is outdated)."""
    search = get_cached_search(query)
    if search is None:
        return None
    with database.connect() as conn:
        rows = conn.execute(
            "SELECT product_json FROM cached_products WHERE search_id = ? "
            "ORDER BY position",
            (search["id"],),
        ).fetchall()
    return [json.loads(row["product_json"]) for row in rows] or None


def get_cached_rows(query):
    """Returns the cached_products rows of a query (with product keys and parsed
    prices), ignoring the expiry - used to compare a new run with the previous one."""
    key = database.query_key(query)
    with database.connect() as conn:
        return conn.execute(
            "SELECT p.* FROM cached_products p "
            "JOIN cached_searches s ON s.id = p.search_id "
            "WHERE s.query_key = ? ORDER BY p.position",
            (key,),
        ).fetchall()


def save_search_results(query, products):
    """Stores the results of a search. Products already in the cache (same product
    key) are updated in place and keep their first_seen_at; products that are no
    longer found are dropped, so the cache always mirrors the latest search."""
    if not products:
        return None

    key = database.query_key(query)
    timestamp = database.now()
    with database.connect() as conn:
        conn.execute(
            "INSERT INTO cached_searches (query, query_key, created_at, updated_at) "
            "VALUES (?, ?, ?, ?) "
            "ON CONFLICT(query_key) DO UPDATE SET "
            "query = excluded.query, updated_at = excluded.updated_at",
            (query, key, timestamp, timestamp),
        )
        search_id = conn.execute(
            "SELECT id FROM cached_searches WHERE query_key = ?", (key,)
        ).fetchone()["id"]

        seen_keys = []
        for position, product in enumerate(products):
            product_key = database.product_key(product)
            if product_key in seen_keys:
                continue  # the same store page listed twice
            seen_keys.append(product_key)
            conn.execute(
                f"INSERT INTO cached_products ({_PRODUCT_COLUMNS}) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
                "ON CONFLICT(search_id, product_key) DO UPDATE SET "
                "position = excluded.position, store_name = excluded.store_name, "
                "product_name = excluded.product_name, "
                "image_url = excluded.image_url, price = excluded.price, "
                "price_value = excluded.price_value, rating = excluded.rating, "
                "rating_amount = excluded.rating_amount, "
                "product_url = excluded.product_url, color = excluded.color, "
                "points = excluded.points, product_json = excluded.product_json, "
                "updated_at = excluded.updated_at",
                (
                    search_id,
                    product_key,
                    position,
                    database.as_text(product.get("storeName")),
                    database.as_text(product.get("productName")),
                    database.as_text(product.get("imageURL")),
                    database.as_text(product.get("price")),
                    database.price_value(product.get("price")),
                    database.as_text(product.get("rating")),
                    database.as_text(product.get("ratingAmount")),
                    database.as_text(product.get("productURL")),
                    database.as_text(product.get("color")),
                    product.get("points"),
                    database.to_json(product),
                    timestamp,
                    timestamp,
                ),
            )

        placeholders = ", ".join("?" for _ in seen_keys)
        conn.execute(
            "DELETE FROM cached_products WHERE search_id = ? "
            f"AND product_key NOT IN ({placeholders})",
            (search_id, *seen_keys),
        )
    return search_id


def last_updated(query):
    """Returns when a query's cache was last refreshed (epoch seconds), or None."""
    key = database.query_key(query)
    with database.connect() as conn:
        row = conn.execute(
            "SELECT updated_at FROM cached_searches WHERE query_key = ?", (key,)
        ).fetchone()
    return row["updated_at"] if row else None


def purge_expired():
    """Deletes every cached search older than CACHE_TTL that is not a continuous
    search. Returns the number of deleted searches."""
    cutoff = database.now() - settings.CACHE_TTL
    with database.connect() as conn:
        cursor = conn.execute(
            "DELETE FROM cached_searches WHERE updated_at < ? "
            "AND query_key NOT IN (SELECT query_key FROM continuous_searches)",
            (cutoff,),
        )
        return cursor.rowcount
