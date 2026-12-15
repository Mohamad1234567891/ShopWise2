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

Command-line argument parsing for the CLI. Defines the positive_int and positive_float
argparse types (values must be >= 1 and > 0) and builds the parser for the product name
plus all scraping options, which default to the values in settings.py.
"""

import argparse


def positive_int(value: str) -> int:
    """argparse type: accepts only integers >= 1."""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not a valid integer")
    if number < 1:
        raise argparse.ArgumentTypeError(f"'{value}' must be 1 or greater")
    return number


def positive_float(value: str) -> float:
    """argparse type: accepts only numbers > 0."""
    try:
        number = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not a valid number")
    if number <= 0:
        raise argparse.ArgumentTypeError(f"'{value}' must be greater than 0")
    return number


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments.

    Usage: python -m src.cli <product name> [options]
           python -m src.cli --bookmarks | --continuous-searches | --settings

    A product name is needed unless one of the ShopWise2 menus is opened. Everything
    else is optional and defaults to the values in settings.py (or the values saved
    from the Settings panel / menu).
    """

    parser = argparse.ArgumentParser(
        prog="python -m src.cli",
        description="ShopWise2 - search a product across stores and compare results.",
        epilog=(
            "examples:\n"
            "  python -m src.cli iphone 15\n"
            "  python -m src.cli GUI\n"
            '  python -m src.cli "gaming mouse" --max-products 10 -g\n'
            "  python -m src.cli laptop --max-pages 3 -b 4 -r 20 -v\n"
            "  python -m src.cli --bookmarks\n"
            "  python -m src.cli --continuous-searches\n"
            "  python -m src.cli --settings\n"
            "\n"
            "after a search: type a product number to open it, 'b <number>' to\n"
            "bookmark it, 'c' to make the search a continues search, 's' to search\n"
            "again or 'q' to quit."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "product_name",
        nargs="*",
        metavar="PRODUCT_NAME",
        help="name of the product to search for (quotes are optional for multiple words); use the keyword GUI instead to open the graphical interface",
    )
    parser.add_argument(
        "--max-products",
        type=positive_int,
        metavar="N",
        help="maximum number of products to return",
    )
    parser.add_argument(
        "--max-search",
        type=positive_int,
        metavar="N",
        help="maximum number of search results to consider",
    )
    parser.add_argument(
        "-g", "--get-reviews", action="store_true", help="also fetch product reviews"
    )
    parser.add_argument(
        "--max-pages",
        type=positive_int,
        metavar="N",
        help="maximum number of result pages to scan per store",
    )
    parser.add_argument(
        "--http-per-store",
        type=positive_int,
        metavar="N",
        help="number of concurrent HTTP requests per store",
    )
    parser.add_argument(
        "-b",
        "--browser-tabs",
        type=positive_int,
        metavar="N",
        help="number of browser tabs to use",
    )
    parser.add_argument(
        "-r",
        "--request-timeout",
        type=positive_int,
        metavar="SECONDS",
        help="timeout for each request, in seconds",
    )
    parser.add_argument(
        "-p",
        "--product-time-limit",
        type=positive_int,
        metavar="SECONDS",
        help="time limit for processing a single product, in seconds",
    )
    parser.add_argument(
        "-v", "--verbose", action="store_true", help="enable verbose output"
    )
    parser.add_argument(
        "-c",
        "--cluster",
        type=positive_float,
        metavar="FACTOR",
        help="price gap (x) that starts a new price cluster (default: 1.5)",
    )
    parser.add_argument(
        "--min-factor",
        type=positive_float,
        metavar="FACTOR",
        help="keep clusters priced above this x the main cluster median (default: 0.45)",
    )
    parser.add_argument(
        "--max-factor",
        type=positive_float,
        metavar="FACTOR",
        help="keep clusters priced below this x the main cluster median (default: 2.2)",
    )

    menus = parser.add_argument_group("ShopWise2 menus")
    menus.add_argument(
        "--bookmarks",
        action="store_true",
        help="show the bookmarked products (open or remove them)",
    )
    menus.add_argument(
        "--continuous-searches",
        action="store_true",
        help="show the continues searches and their alerts (view, remove)",
    )
    menus.add_argument(
        "--settings",
        action="store_true",
        help="edit the settings (saved in the database, used by the GUI too)",
    )

    args = parser.parse_intermixed_args(argv)

    args.product_name = " ".join(args.product_name).strip()
    if not args.product_name and not (
        args.bookmarks or args.continuous_searches or args.settings
    ):
        parser.error(
            "PRODUCT_NAME is required (or use --bookmarks, --continuous-searches or "
            "--settings)"
        )

    return args
