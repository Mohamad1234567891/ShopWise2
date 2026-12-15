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

Command-line entry point of ShopWise2. Applies the saved settings and the arguments,
runs the scraping pipeline for the searched product (or shows its cached results),
scores and color-codes the results and hands them to cli_renderer for display, where
products can be opened or bookmarked and the search made a continuous search.
Afterwards it offers an interactive loop to search for another product without
restarting. --bookmarks, --continuous-searches and --settings open the ShopWise2
menus (cli_menus). Running 'python -m src.cli GUI' starts the graphical interface.
"""

import asyncio
import multiprocessing
import time

from src.core import arguments_parser, cli_menus, cli_renderer, settings
from src.core.data_acquisition import async_session
from src.core.data_acquisition.scraping import scraper
from src.core.data_analysis import statistical_analysis
from src.database import caches, user_settings
from src.gui.core import window
from src.services import app_services


# ================================================================ MAIN
async def main():
    args = arguments_parser.parse_arguments()

    # The settings saved from the Settings panel / menu first, then the options given
    # on this command line (they only apply to this run).
    user_settings.apply_saved_settings()
    settings.update_settings(
        args.max_products,
        args.max_search,
        args.get_reviews,
        args.max_pages,
        args.http_per_store,
        args.browser_tabs,
        args.request_timeout,
        args.product_time_limit,
        args.verbose,
        args.cluster,
        args.min_factor,
        args.max_factor,
    )

    if args.product_name.lower() == "gui":
        window.start_gui(apply_saved_settings=False)
        return

    # ShopWise2: expired caches are deleted and the background service is started
    # while continuous searches exist.
    app_services.on_app_start()
    cli_menus.print_alerts_summary()

    if args.settings:
        cli_menus.settings_menu()
    if args.bookmarks:
        cli_menus.bookmarks_menu()
    if args.continuous_searches:
        cli_menus.continuous_searches_menu()
    if not args.product_name:
        return

    # after doing our first run if this remained true then the user have searched for a
    # new product
    new_search = True
    # this will decide from where the query is taken(from the arguments or from the new
    # input) if first run then from arguments.
    first_run = True
    while new_search:
        start_time = time.perf_counter()
        if settings.VERBOSE:
            print("[*] Initializing session")

        if async_session.get_async_session() is None:
            print(
                "[!] curl_cffi is not installed -> every page goes through the browser (slower). pip install curl_cffi"
            )

        query = args.product_name if first_run else input("Enter a product name: ")
        first_run = False
        if not query.strip():
            print("[-] Please enter the product you wish to buy.")
            continue

        # Searched before (and still valid): use the cached results instantly.
        cached = caches.get_cached_results(query)
        if cached:
            print("[*] Showing the cached results of this search.")
            new_search = cli_renderer.display_on_cli(cached, query=query)
            continue

        products, stats = await scraper.start_scraping(query)

        products_analyzed = statistical_analysis.analyze_results(products)
        caches.save_search_results(query, products_analyzed)

        new_search = cli_renderer.display_on_cli(products_analyzed, query=query)

        if settings.VERBOSE:
            print(
                f"\n[*] Crawling session complete: {len(products_analyzed)} products in {time.perf_counter() - start_time:.1f}s "
                f"({stats['http']} fast requests, {stats['browser']} browser pages)."
            )


if __name__ == "__main__":
    # needed only if this script is packaged as an .exe
    multiprocessing.freeze_support()
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("[!] Stopped by user.")
