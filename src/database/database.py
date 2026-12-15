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

The ShopWise2 SQLite database: where it lives, how to connect to it and its schema.

The database is a single SQLite file divided into four parts, each one a group of
tables with its own module:

    Continuous Searches (continuous_searches.py)
        continuous_searches               - the searches in the left sidebar
        continuous_search_known_products  - every product a search has already seen
        continuous_search_notifications   - "cheaper product" / "better deal" alerts

    Bookmarks (bookmarks.py)
        bookmarks                         - the products in the right sidebar

    Caches (caches.py)
        cached_searches                   - one row per searched query
        cached_products                   - the results of each cached search

    Settings (user_settings.py)
        settings                          - the edited values of src/core/settings.py

Products are linked to their original store page through a product key: the product
URL normalized with url_operations.clean_sort_url (no scheme, no 'www.', no tracking
parameters, sorted query). The same store page always gives the same key, so a
re-search can tell an already known product from a newly discovered one.
"""

import json
import os
import re
import sqlite3
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from src.operations import string_operations, url_operations

APP_NAME = "ShopWise2"
DATABASE_FILE_NAME = "shopwise2.db"

SCHEMA = """
-- ============================================================ CONTINUOUS SEARCHES
CREATE TABLE IF NOT EXISTS continuous_searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    query_key TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL,
    last_run_at REAL,
    next_run_at REAL NOT NULL,
    last_error TEXT,
    cheapest_product_key TEXT,
    cheapest_price REAL,
    best_deal_product_key TEXT
);

CREATE TABLE IF NOT EXISTS continuous_search_known_products (
    search_id INTEGER NOT NULL
        REFERENCES continuous_searches(id) ON DELETE CASCADE,
    product_key TEXT NOT NULL,
    first_seen_at REAL NOT NULL,
    PRIMARY KEY (search_id, product_key)
);

CREATE TABLE IF NOT EXISTS continuous_search_notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    search_id INTEGER NOT NULL
        REFERENCES continuous_searches(id) ON DELETE CASCADE,
    kind TEXT NOT NULL,
    product_key TEXT NOT NULL,
    product_name TEXT,
    store_name TEXT,
    price TEXT,
    product_url TEXT,
    message TEXT NOT NULL,
    created_at REAL NOT NULL,
    seen INTEGER NOT NULL DEFAULT 0
);

-- ============================================================ BOOKMARKS
CREATE TABLE IF NOT EXISTS bookmarks (
    product_key TEXT PRIMARY KEY,
    store_name TEXT,
    product_name TEXT,
    image_url TEXT,
    price TEXT,
    rating TEXT,
    rating_amount TEXT,
    product_url TEXT,
    color TEXT,
    created_at REAL NOT NULL
);

-- ============================================================ CACHES
CREATE TABLE IF NOT EXISTS cached_searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    query TEXT NOT NULL,
    query_key TEXT NOT NULL UNIQUE,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS cached_products (
    search_id INTEGER NOT NULL
        REFERENCES cached_searches(id) ON DELETE CASCADE,
    product_key TEXT NOT NULL,
    position INTEGER NOT NULL,
    store_name TEXT,
    product_name TEXT,
    image_url TEXT,
    price TEXT,
    price_value REAL,
    rating TEXT,
    rating_amount TEXT,
    product_url TEXT,
    color TEXT,
    points REAL,
    product_json TEXT NOT NULL,
    first_seen_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    PRIMARY KEY (search_id, product_key)
);

-- ============================================================ SETTINGS
CREATE TABLE IF NOT EXISTS settings (
    name TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at REAL NOT NULL
);
"""


def data_directory():
    """Returns the per-user folder that holds the database and the background service
    files, creating it if needed. SHOPWISE2_DATA_DIR overrides the location."""
    override = os.environ.get("SHOPWISE2_DATA_DIR")
    if override:
        folder = Path(override)
    elif sys.platform.startswith("win"):
        folder = Path(os.environ.get("APPDATA") or Path.home()) / APP_NAME
    elif sys.platform == "darwin":
        folder = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        base = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share"
        folder = Path(base) / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def database_path():
    return data_directory() / DATABASE_FILE_NAME


_initialized_paths = set()


@contextmanager
def connect():
    """Opens a connection, commits on success, rolls back on error and always closes.
    The GUI and the background service use the database at the same time, so the
    database runs in WAL mode and waits for locks instead of failing."""
    path = database_path()
    conn = sqlite3.connect(path, timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        if path not in _initialized_paths:
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(SCHEMA)
            _initialized_paths.add(path)
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def now():
    return time.time()


def query_key(query):
    """Normalizes a search query so 'iPhone  15' and 'iphone 15' are the same search."""
    return " ".join(str(query or "").casefold().split())


def product_key(product):
    """Links a product to its original store page (see the module docstring)."""
    url = str(product.get("productURL") or "").strip()
    if url and url != "N/A":
        return url_operations.clean_sort_url(url)
    # No URL: fall back to the store and the product name.
    return "{}|{}".format(
        query_key(product.get("storeName")), query_key(product.get("productName"))
    )


_PRICE_NUMBER_RE = re.compile(r"\d[\d.,'’ ]*")


def price_value(price):
    """Converts a price string such as '1.299,00 TL' or '$799.99' to a float, or
    returns None when there is no usable price."""
    if price is None:
        return None
    if isinstance(price, (int, float)):
        return float(price) if price > 0 else None
    match = _PRICE_NUMBER_RE.search(str(price))
    if not match:
        return None
    try:
        value = string_operations.to_number(match.group().strip().rstrip(".,'’ "))
    except (ValueError, TypeError):
        return None
    return value if value and value > 0 else None


def to_json(value):
    return json.dumps(value, ensure_ascii=False, default=str)


def as_text(value):
    """Stores numbers and strings alike as text (ratings can be 4.5 or 'N/A')."""
    return None if value is None else str(value)
