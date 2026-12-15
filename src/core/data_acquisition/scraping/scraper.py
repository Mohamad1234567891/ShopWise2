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

The scraping pipeline shared by the CLI and the GUI. Runs every regional store search
concurrently (HTTP first, browser fallback), filters irrelevant results by query
relevance, pre-scores the survivors for value, then fetches reviews only for the
products that will actually be displayed. Returns the final product list and session
statistics.
"""

import asyncio

from src.core import settings
from src.core.data_acquisition.processing_and_extracting import (
    data_processing,
    product_page,
    product_review_extractor,
)
from src.core.data_acquisition.processing_and_extracting.fetcher import Fetcher
from src.core.data_acquisition.scraping import find_region
from src.core.data_analysis import relevance_analysis, statistical_analysis
from src.operations import thread_operations, url_operations


async def scrape_one_store(fetcher, url, store, progress):
    """Orchestrates the scraping workflow for a single store URL, handling raw HTTP
    fetches,
    automatic browser escalation for JavaScript-heavy pages, listing extraction,
    direct product page fallbacks, and concurrent task dispatching.

    Args:
        fetcher: The network/browser fetching utility instance.
        url (str): The target URL to scrape (listing or product page).
        store (dict): Metadata dictionary containing store configuration (e.g.,
            'domain').
        progress (dict): Shared dictionary tracking overall scraping metrics and totals.
    """

    if settings.VERBOSE:
        print(f"[*] Navigating to listing page: {url}")

    # Scroll enabled to force loading of lazy-loaded elements before extraction
    listing = await fetcher.get(url, render_options={"navigate": True})

    if not listing["html"] or listing["blocked"] or listing["status"] >= 400:
        if settings.VERBOSE:
            print(
                f"[!] Error fetching listing page {url}: {listing.get('error') or 'HTTP ' + str(listing['status'])}"
            )
        return

    pdp_links = await thread_operations.parallel_dispatch(
        data_processing.extract_listing_links,
        listing["html"],
        listing["url"],
        listing["json"],
    )

    # If the fetched page is itself a product page (not a search listing),
    # include it as a candidate too - the discovery often lands directly on
    # the product page, and its own product data is the most relevant offer.
    single = None
    if not url_operations.looks_like_search_url(listing["url"]):
        single = await thread_operations.parallel_dispatch(
            product_page.extract_product_page,
            listing["html"],
            listing["url"],
            listing["json"],
        )
        if (single["productName"] or single["pageTitle"]) and single["price"]:
            known_links = {url_operations.clean_sort_url(link) for link in pdp_links}
            if url_operations.clean_sort_url(listing["url"]) not in known_links:
                pdp_links.insert(0, listing["url"])

    # Fallback: If no catalog links are found, the target URL might be a standalone
    # product page
    if (
        not pdp_links
        and single is not None
        and (single["productName"] or single["pageTitle"])
        and single["price"]
    ):
        pdp_links = [listing["url"]]

    # Fallback: If raw HTTP missed content due to client-side JS rendering, escalate to
    # a headless browser
    if not pdp_links and listing["via"] == "http" and not fetcher.browser_failed:
        if settings.VERBOSE:
            print(
                f"[*] No products in the raw HTML of {store['domain']} (rendered via JS) -> switching to browser..."
            )

        rendered = await fetcher.fetch_data_through_browser(url, navigate=True)
        if rendered["html"] and not rendered["blocked"]:
            listing = rendered
            pdp_links = await thread_operations.parallel_dispatch(
                data_processing.extract_listing_links,
                listing["html"],
                listing["url"],
                listing["json"],
            )
            if not pdp_links:
                single = await thread_operations.parallel_dispatch(
                    product_page.extract_product_page,
                    listing["html"],
                    listing["url"],
                    listing["json"],
                )
                if (single["productName"] or single["pageTitle"]) and single["price"]:
                    pdp_links = [listing["url"]]

    if settings.MAX_PRODUCTS:
        pdp_links = pdp_links[: settings.MAX_PRODUCTS]

    if settings.VERBOSE:
        print(
            f"[+] {store['domain']}: detected {len(pdp_links)} product pages. Scraping..."
        )

    if not pdp_links and settings.VERBOSE:
        print(f"[!] No product links found on {url}")
        return

    progress["total"] += len(pdp_links)

    # Process all extracted product pages concurrently in parallel tasks
    await asyncio.gather(
        *(
            data_processing.process_product(
                fetcher, store, i, link, listing["url"], progress
            )
            for i, link in enumerate(pdp_links, start=1)
        )
    )


async def scrape_store(fetcher, url, store, progress):
    """Safely executes the scraping routine for a single store, catching unhandled
    exceptions to ensure that a failure in one store does not halt the execution
    of other stores in a multi-store pipeline.

    Args:
        fetcher: The network/browser fetching utility instance.
        url (str): The target store URL to scrape.
        store (dict): Metadata dictionary containing store configuration (e.g.,
            'domain').
        progress (dict): Shared dictionary tracking overall scraping metrics and totals.

    Examples:
        # If scrape_one_store raises a timeout or parsing error, it is caught
        gracefully:
        # output -> [!] example.com: stopped by an error: TimeoutError: ...
    """
    try:
        await scrape_one_store(fetcher, url, store, progress)
    except Exception as e:
        # Isolate store failures to prevent a single broken site from crashing the
        # entire batch
        print(f"[!] {store['domain']}: stopped by an error: {type(e).__name__}: {e}")


def get_results_of_stores(stores):
    """Takes in the stores, and returns a list of dictionaries for all products of all
    stores combined"""
    products = []
    for store in stores:
        for _, product in store["results"]:
            product["storeName"] = url_operations.get_domain_from_url(
                product["productURL"]
            )
            products.append(product)

    return products


async def start_scraping(query):
    """Scrapes all regional stores for the query. Returns (products, stats)."""

    if not query or query.strip() == "":
        print("[-] Please Enter the product you wish to buy")
        return

    urls, effective_query = find_region.get_regional_store_urls(query)

    thread_operations.start_helpers()
    stores = [
        {
            "url": u,
            "domain": url_operations.get_domain_from_url(u),
            "results": [],
            "reviewApi": product_review_extractor.ProductReviewExtractor(),
            "query": effective_query,
        }
        for u in urls
    ]
    progress = {"done": 0, "total": 0}
    stats = {"http": 0, "browser": 0}
    products = []

    print("[*] Scraping the network, hold on this might take about 30 seconds...")

    try:
        async with Fetcher() as fetcher:
            # Phase 1 - the watchdog: the whole scraping session must finish
            # within SCRAPE_TIME_LIMIT. If anything gets stuck (a store, a
            # browser call, a network request...), we stop waiting, print the
            # stacks of the stuck tasks for diagnosis, and continue with the
            # results collected so far - the app can never "load forever".
            gather_task = asyncio.ensure_future(
                asyncio.gather(
                    *(
                        scrape_store(fetcher, store["url"], store, progress)
                        for store in stores
                    )
                )
            )
            done_tasks, pending_tasks = await asyncio.wait(
                {gather_task}, timeout=settings.SCRAPE_TIME_LIMIT
            )

            if pending_tasks:
                gather_task.cancel()
                print(
                    f"[!] Scraping exceeded {settings.SCRAPE_TIME_LIMIT}s - showing the results collected so far."
                )
                print(
                    "[!] Diagnostic - tasks that were still running when the time limit hit:"
                )
                for task in asyncio.all_tasks():
                    if task is not asyncio.current_task() and not task.done():
                        print("  ---")
                        task.print_stack()

            stats = fetcher.stats
            products = get_results_of_stores(stores)

            # Drop products that clearly do not match the searched query
            # (other models, unrelated listings). Accessories are still kept
            # when the user actually searches for one - they only lose
            # against the real product later, in the price-cluster logic of
            # statistical_analysis. Both the original and the translated query
            # are used, so local product names match even when the user typed
            # the query in another language.
            products = relevance_analysis.filter_products(
                products, query, (effective_query,)
            )

            # Phase 2 - review crawling ONLY for the products that will
            # actually be displayed. A pre-scoring pass (reviews still empty)
            # applies the same price-cluster selection the final scoring uses,
            # so irrelevant products never pay the expensive review cost.
            displayed = statistical_analysis.assign_points(products)
            for item in displayed:
                item.pop("points", None)  # the final scoring starts fresh, with reviews

            store_by_domain = {store["domain"]: store for store in stores}
            review_tasks = []
            for product in displayed:
                store = store_by_domain.get(product.get("storeName"))
                if store:
                    review_tasks.append(
                        data_processing.collect_reviews_for_product(
                            fetcher, store, product
                        )
                    )
            if review_tasks:
                try:
                    await asyncio.wait_for(
                        asyncio.gather(*review_tasks),
                        timeout=max(30, settings.PRODUCT_TIME_LIMIT),
                    )
                except asyncio.TimeoutError:
                    pass  # partial reviews are better than none
    except (asyncio.CancelledError, KeyboardInterrupt):
        print("[!] Stopped by user (results collected so far were saved).")
    finally:
        thread_operations.stop_helpers()

    return products, stats
