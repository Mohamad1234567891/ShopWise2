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

Bookmarks part of the database: the products the user bookmarked, shown in the right
sidebar. Each bookmark is keyed by the product key of its store page.
"""

from src.database import database


def add_bookmark(product):
    """Bookmarks a product (a scraped product dict). Returns its product key."""
    key = database.product_key(product)
    with database.connect() as conn:
        conn.execute(
            "INSERT INTO bookmarks (product_key, store_name, product_name, image_url, "
            "price, rating, rating_amount, product_url, color, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(product_key) DO UPDATE SET "
            "store_name = excluded.store_name, product_name = excluded.product_name, "
            "image_url = excluded.image_url, price = excluded.price, "
            "rating = excluded.rating, rating_amount = excluded.rating_amount, "
            "product_url = excluded.product_url, color = excluded.color",
            (
                key,
                database.as_text(product.get("storeName")),
                database.as_text(product.get("productName")),
                database.as_text(product.get("imageURL")),
                database.as_text(product.get("price")),
                database.as_text(product.get("rating")),
                database.as_text(product.get("ratingAmount")),
                database.as_text(product.get("productURL")),
                database.as_text(product.get("color")),
                database.now(),
            ),
        )
    return key


def remove_bookmark(product_key):
    with database.connect() as conn:
        conn.execute("DELETE FROM bookmarks WHERE product_key = ?", (product_key,))


def list_bookmarks():
    """Returns every bookmark, oldest first, as product dicts (the same keys the
    scraper produces) plus their 'productKey'."""
    with database.connect() as conn:
        rows = conn.execute("SELECT * FROM bookmarks ORDER BY created_at").fetchall()
    return [
        {
            "productKey": row["product_key"],
            "storeName": row["store_name"] or "",
            "productName": row["product_name"] or "",
            "imageURL": row["image_url"] or "",
            "price": row["price"] or "",
            "rating": row["rating"] if row["rating"] is not None else "N/A",
            "ratingAmount": row["rating_amount"] or "N/A",
            "productURL": row["product_url"] or "",
            "color": row["color"] or "white",
        }
        for row in rows
    ]


def bookmarked_keys():
    with database.connect() as conn:
        rows = conn.execute("SELECT product_key FROM bookmarks").fetchall()
    return {row["product_key"] for row in rows}
