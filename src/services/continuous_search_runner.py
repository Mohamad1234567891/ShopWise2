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

Re-runs one continuous search: scrapes the stores again, compares the new results
with what the search has already seen, refreshes its cache and decides which
notifications to send.

A product is "new" when its product key (its store page) was never seen by this
search. The user is notified when a new product is
    - cheaper than the current cheapest product, or
    - the new best deal (the product with the most points of the new results).
Products that were already known only have their cached details (price, rating...)
updated, they never trigger a notification.
"""

import asyncio

from src.core.data_acquisition.scraping import scraper
from src.core.data_analysis import statistical_analysis
from src.database import caches, continuous_searches, database


def scrape(query):
    """Runs the same pipeline as the GUI and the CLI and returns the ranked products."""
    result = asyncio.run(scraper.start_scraping(query))
    if not result:
        return []
    products, _stats = result
    return statistical_analysis.analyze_results(products)


def _notification(kind, product, message):
    return {
        "kind": kind,
        "product_key": database.product_key(product),
        "product_name": str(product.get("productName") or ""),
        "store_name": str(product.get("storeName") or ""),
        "price": str(product.get("price") or ""),
        "product_url": str(product.get("productURL") or ""),
        "message": message,
    }


def find_notifications(search, products, known_keys):
    """Compares the new ranked results of a continuous search with its stored state
    and returns the notifications to send (at most one of each kind)."""
    if not known_keys:
        return []  # first run of the search: it only sets the baseline
    new_products = [p for p in products if database.product_key(p) not in known_keys]
    if not new_products:
        return []

    notifications = []
    query = search["query"]

    # 1. A newly discovered product that is cheaper than the current cheapest.
    cheapest_price = search["cheapest_price"]
    cheaper = [
        p
        for p in new_products
        if database.price_value(p.get("price")) is not None
        and cheapest_price is not None
        and database.price_value(p.get("price")) < cheapest_price
    ]
    if cheaper:
        product = min(cheaper, key=lambda p: database.price_value(p.get("price")))
        notifications.append(
            _notification(
                continuous_searches.CHEAPER,
                product,
                f"Cheaper '{query}' found: {product.get('productName')} for "
                f"{product.get('price')} at {product.get('storeName')}.",
            )
        )

    # 2. A newly discovered product that became the best deal.
    _cheapest_key, _cheapest_price, best_key = continuous_searches.baseline_of(products)
    new_keys = {database.product_key(p) for p in new_products}
    if best_key in new_keys and best_key != search["best_deal_product_key"]:
        product = next(p for p in products if database.product_key(p) == best_key)
        notifications.append(
            _notification(
                continuous_searches.BETTER_DEAL,
                product,
                f"Better deal for '{query}': {product.get('productName')} for "
                f"{product.get('price')} at {product.get('storeName')}.",
            )
        )
    return notifications


def run_continuous_search(search, scrape_function=None):
    """Re-runs a continuous search and stores the outcome. Returns the notifications
    that were produced (an empty list when nothing changed or the run failed)."""
    try:
        products = (scrape_function or scrape)(search["query"])
    except Exception as exc:  # a failed run keeps the previous results
        continuous_searches.record_failure(search["id"], repr(exc))
        print(f"[!] Continuous search '{search['query']}' failed: {exc!r}")
        return []

    if not products:
        continuous_searches.record_failure(search["id"], "no products found")
        return []

    known_keys = continuous_searches.known_product_keys(search["id"])
    notifications = find_notifications(search, products, known_keys)

    caches.save_search_results(search["query"], products)
    continuous_searches.record_run(search["id"], products, notifications)
    return notifications
