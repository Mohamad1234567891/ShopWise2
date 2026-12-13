"""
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

    Mandatory: product name. Everything else is optional and defaults to the
    values in settings.py (or False for flags).
    """

    parser = argparse.ArgumentParser(
        prog="python -m src.cli",
        description="ShopWise - search a product across stores and compare results.",
        epilog=(
            "examples:\n"
            "  python -m src.cli iphone 15\n"
            "  python -m src.cli GUI\n"
            '  python -m src.cli "gaming mouse" --max-products 10 -g\n'
            "  python -m src.cli laptop --max-pages 3 -b 4 -r 20 -v"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )

    parser.add_argument(
        "product_name",
        nargs="+",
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

    args = parser.parse_intermixed_args(argv)

    args.product_name = " ".join(args.product_name).strip()
    if not args.product_name:
        parser.error("PRODUCT_NAME must not be empty")

    return args
