"""
Command-line entry point of ShopWise. Parses the arguments, applies them to the
settings, runs the scraping pipeline for the searched product, scores and color-codes
the results and hands them to cli_renderer for display. Afterwards it offers an
interactive loop to search for another product without restarting. Running 'python -m
src.cli GUI' starts the graphical interface instead.
"""

import asyncio
import multiprocessing
import time

from src.core import arguments_parser, cli_renderer, settings
from src.core.data_acquisition import async_session
from src.core.data_acquisition.scraping import scraper
from src.core.data_analysis import statistical_analysis
from src.gui.core import window


# ================================================================ MAIN
async def main():
    args = arguments_parser.parse_arguments()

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
        window.start_gui()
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

        products, stats = await scraper.start_scraping(
            args.product_name if first_run else input("Enter a product name: ")
        )
        first_run = False

        products_analyzed = statistical_analysis.analyze_results(products)

        new_search = cli_renderer.display_on_cli(products_analyzed)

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
