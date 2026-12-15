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

Terminal output layer. Renders the scored results as a Rich table with per-row colors,
the color-legend panel, per-product options (open the offer, show reviews) and the
interactive prompt to search again or quit.
"""

import sys
import webbrowser
from urllib.parse import urlparse

from rich import box
from rich.console import Console
from rich.markup import escape
from rich.panel import Panel
from rich.prompt import Prompt
from rich.table import Table

from src.constants import constants
from src.core import settings
from src.database import bookmarks, continuous_searches, database
from src.services import app_services


def _make_console():
    if sys.stdout.isatty():
        return Console(force_terminal=True, color_system="standard")
    return Console()


def _is_valid_url(url):
    try:
        parsed = urlparse(url)
    except (ValueError, AttributeError):
        return False
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def _open_url(console: Console, url):
    try:
        if not webbrowser.open(url, new=2):
            console.print(
                "[yellow]Could not open a browser. Copy the link manually:[/yellow]"
            )
            console.print(url, markup=False, highlight=False, soft_wrap=True)
    except Exception as exc:
        console.print(f"[red]Failed to open browser:[/red] {exc}")


def _format_price(value):
    if isinstance(value, (int, float)):
        return f"{value:,.2f}"
    return str(value) if value not in (None, "") else "-"


def format_count(value):
    if isinstance(value, bool):
        return "-"
    if isinstance(value, (int, float)):
        return f"{int(value):,}"
    return str(value) if value not in (None, "", "N/A") else "-"


# The color of each row in the terminal table and the legend text both live
# in constants.py, shared with the GUI.


def display_on_cli(products, query=None, in_menu=False, title="ShopWise Results"):
    """Shows the results table and its interactive prompt: a product number opens
    the store page, 'b <number>' bookmarks/unbookmarks a product, 'c' makes the
    search a continuous search, 's' starts a new search and 'q' finishes (or goes back
    to the menu when in_menu is True). Returns True when a new search was requested."""
    console = _make_console()

    products_found = True
    if not products:
        console.print("[yellow][!] No products was found.[/yellow]")
        products_found = False
    else:
        console.print(results_table(products, title))

        if not console.is_terminal:
            return False

        if not in_menu:
            # Printed once, before the interactive loop.
            console.print()
            console.print(
                "[yellow]Our top products are listed first, with the best options usually found "
                "in the top five. We recommend checking prices and reviews, as the fifth item "
                "can sometimes outmatch the first; however, the top five will almost always "
                "give you the best value.[/yellow]"
            )
            console.print(
                Panel(
                    constants.LEGEND_TEXT,
                    title="Color Legend",
                    border_style="dim",
                    padding=(0, 2),
                )
            )
        console.print()

    if not console.is_terminal:
        return False

    continuous_offered = bool(products_found and query and not in_menu)
    if products_found:
        question = (
            "\nEnter a product number to open its store page, 'b <number>' to "
            "bookmark it"
        )
        if continuous_offered:
            question += ", 'c' to keep searching it in the background"
    else:
        question = "\n"
    question += " (q to go back)" if in_menu else " (q to finish, s for a new search)"

    while True:
        choice = Prompt.ask(
            question, default="", show_default=False, console=console
        ).strip()
        command = choice.lower()

        if command == "q":
            return False
        elif command == "s" and not in_menu:
            return True
        elif not products_found:
            console.print("[red]Invalid input.[/red]")
            continue
        elif command == "c" and continuous_offered:
            _add_continuous_search(console, query)
            continue
        elif command.startswith("b"):
            number = command[1:].strip()
            if not number.isdigit() or int(number) not in range(1, len(products) + 1):
                console.print("[red]Use 'b <product number>', e.g. b 2.[/red]")
                continue
            _toggle_bookmark(console, products[int(number) - 1])
            continue

        if not choice.isdigit() or int(choice) not in range(1, len(products) + 1):
            console.print("[red]Invalid input.[/red]")
            continue

        url = str(products[int(choice) - 1].get("productURL", "")).strip()
        if not _is_valid_url(url):
            console.print("[red]That product has no valid URL.[/red]")
            continue

        _open_url(console, url)


def results_table(products, title="ShopWise Results"):
    """The colored results table; bookmarked products are marked with a star."""
    saved_keys = bookmarks.bookmarked_keys()
    table = Table(
        title=title,
        box=box.ROUNDED,
        header_style="bold cyan",
        show_lines=True,
    )
    table.add_column("#", justify="right", style="dim", no_wrap=True)
    table.add_column("★", justify="center", no_wrap=True)
    table.add_column("Product Name", overflow="fold")
    table.add_column("Rating", justify="center", no_wrap=True)
    table.add_column("Rating Count", justify="right", no_wrap=True)
    table.add_column("Store Name", overflow="fold")
    table.add_column("Price", justify="right", no_wrap=True)

    for index, product in enumerate(products, start=1):
        rating = product.get("rating", product.get("reating"))
        table.add_row(
            str(index),
            "★" if database.product_key(product) in saved_keys else "",
            escape(str(product.get("productName", "-"))),
            escape(str(rating)) if rating not in (None, "") else "-",
            escape(format_count(product.get("ratingAmount"))),
            escape(str(product.get("storeName", "-"))),
            escape(_format_price(product.get("price"))),
            style=constants.ROW_COLORS.get(str(product.get("color", "")).lower()),
        )
    return table


def _toggle_bookmark(console, product):
    key = database.product_key(product)
    name = product.get("productName", "-")
    if key in bookmarks.bookmarked_keys():
        bookmarks.remove_bookmark(key)
        console.print(f"[yellow]Removed from bookmarks:[/yellow] {escape(str(name))}")
    else:
        bookmarks.add_bookmark(product)
        console.print(f"[green]Bookmarked:[/green] {escape(str(name))}")


def _add_continuous_search(console, query):
    if continuous_searches.find_continuous_search(query) is not None:
        console.print(
            f"[yellow]'{escape(query)}' is already a continues search.[/yellow]"
        )
        return
    app_services.start_continuous_search(query)
    console.print(
        f"[green]'{escape(query)}' is now a continues search:[/green] it is searched again in "
        "the background every "
        f"{settings.CONTINUOUS_SEARCH_INTERVAL // 60} minutes, and you are notified "
        "when a cheaper product or a better deal appears."
    )
