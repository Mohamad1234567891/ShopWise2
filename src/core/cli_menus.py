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

The ShopWise2 menus of the command line, matching the GUI features:
    bookmarks_menu()            - the bookmarked products (right sidebar in the GUI)
    continuous_searches_menu()  - the continuous searches and their alerts (left
                                  sidebar in the GUI)
    settings_menu()             - edit, save or cancel the settings (Settings panel)
    print_alerts_summary()      - new alerts found by the background service
"""

import time
import webbrowser

from rich import box
from rich.markup import escape
from rich.prompt import Prompt
from rich.table import Table

from src.core import cli_renderer, settings
from src.database import bookmarks, caches, continuous_searches, user_settings
from src.services import app_services


def _ask(console, question):
    return Prompt.ask(question, default="", show_default=False, console=console).strip()


def _number_in(text, count):
    """Returns the 1-based number typed by the user if it is a valid choice."""
    text = text.strip()
    if text.isdigit() and 1 <= int(text) <= count:
        return int(text)
    return None


def _when(timestamp):
    if not timestamp:
        return "-"
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(timestamp))


# ================================================================ alerts
def print_alerts_summary(console=None):
    """Prints how many new alerts the background service found."""
    console = console or cli_renderer._make_console()
    total = sum(
        len(continuous_searches.unseen_notifications(search["id"]))
        for search in continuous_searches.list_continuous_searches()
    )
    if total:
        console.print(
            f"[bold cyan][*] {total} new continues search alert(s): see them with "
            "python -m src.cli --continuous-searches[/bold cyan]"
        )


# ================================================================ bookmarks
def bookmarks_menu(console=None):
    console = console or cli_renderer._make_console()
    while True:
        saved = bookmarks.list_bookmarks()
        if not saved:
            console.print(
                "[yellow]No bookmarks yet. Bookmark a result with "
                "'b <number>' after a search.[/yellow]"
            )
            return

        table = Table(
            title=f"Bookmarks ({len(saved)})",
            box=box.ROUNDED,
            header_style="bold cyan",
            show_lines=True,
        )
        table.add_column("#", justify="right", style="dim", no_wrap=True)
        table.add_column("Product Name", overflow="fold")
        table.add_column("Store Name", overflow="fold")
        table.add_column("Price", justify="right", no_wrap=True)
        table.add_column("Rating", justify="center", no_wrap=True)
        for index, product in enumerate(saved, start=1):
            table.add_row(
                str(index),
                escape(str(product["productName"] or "-")),
                escape(str(product["storeName"] or "-")),
                escape(str(product["price"] or "-")),
                escape(str(product["rating"])),
            )
        console.print(table)
        if not console.is_terminal:
            return

        choice = _ask(
            console,
            "\nEnter a number to open its store page, 'r <number>' to remove it "
            "(q to go back)",
        )
        command = choice.lower()
        if command == "q":
            return
        if command.startswith("r"):
            number = _number_in(command[1:], len(saved))
            if number is None:
                console.print("[red]Use 'r <number>', e.g. r 1.[/red]")
                continue
            bookmarks.remove_bookmark(saved[number - 1]["productKey"])
            console.print("[yellow]Bookmark removed.[/yellow]")
            continue
        number = _number_in(command, len(saved))
        if number is None:
            console.print("[red]Invalid input.[/red]")
            continue
        url = saved[number - 1]["productURL"]
        if url:
            webbrowser.open(url, new=2)
        else:
            console.print("[red]That product has no valid URL.[/red]")


# ================================================================ continuous searches
def continuous_searches_menu(console=None):
    console = console or cli_renderer._make_console()
    while True:
        searches = continuous_searches.list_continuous_searches()
        if not searches:
            console.print(
                "[yellow]No continues searches yet. After a search, type "
                "'c' to keep searching it in the background.[/yellow]"
            )
            return

        table = Table(
            title=f"Continues Searches ({len(searches)})",
            box=box.ROUNDED,
            header_style="bold cyan",
            show_lines=True,
        )
        table.add_column("#", justify="right", style="dim", no_wrap=True)
        table.add_column("Search", overflow="fold")
        table.add_column("Last searched", no_wrap=True)
        table.add_column("Next search", no_wrap=True)
        table.add_column("Results", justify="right", no_wrap=True)
        table.add_column("New alerts", justify="right", no_wrap=True)
        alerts = {}
        for index, search in enumerate(searches, start=1):
            alerts[search["id"]] = continuous_searches.unseen_notifications(
                search["id"]
            )
            table.add_row(
                str(index),
                escape(search["query"]),
                _when(search["last_run_at"]),
                _when(search["next_run_at"]),
                str(len(caches.get_cached_rows(search["query"]))),
                str(len(alerts[search["id"]])) or "0",
                style="bold" if alerts[search["id"]] else None,
            )
        console.print(table)

        for search in searches:
            for alert in alerts[search["id"]]:
                console.print(
                    f"  [cyan]●[/cyan] {_when(alert['created_at'])}  "
                    f"{escape(alert['message'])}"
                )
        if not console.is_terminal:
            return

        choice = _ask(
            console,
            "\nEnter a number to see its latest results, 'r <number>' to remove it "
            "(q to go back)",
        )
        command = choice.lower()
        if command == "q":
            return
        if command.startswith("r"):
            number = _number_in(command[1:], len(searches))
            if number is None:
                console.print("[red]Use 'r <number>', e.g. r 1.[/red]")
                continue
            app_services.stop_continuous_search(searches[number - 1]["id"])
            console.print("[yellow]Continues search removed.[/yellow]")
            continue
        number = _number_in(command, len(searches))
        if number is None:
            console.print("[red]Invalid input.[/red]")
            continue

        search = searches[number - 1]
        continuous_searches.mark_notifications_seen(search["id"])
        products = caches.get_cached_results(search["query"])
        if not products:
            console.print(
                "[yellow]No results yet: the first background search has "
                "not finished.[/yellow]"
            )
            continue
        cli_renderer.display_on_cli(
            products,
            query=search["query"],
            in_menu=True,
            title=f"Latest results for '{escape(search['query'])}'",
        )


# ================================================================ settings
def _format_setting(value):
    if value is None:
        return "no limit"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def settings_menu(console=None):
    """Edit the settings like the GUI Settings panel: changes are pending until
    's' saves them; 'c' cancels them."""
    console = console or cli_renderer._make_console()
    pending = settings.current_values()
    while True:
        table = Table(
            title="Settings", box=box.ROUNDED, header_style="bold cyan", show_lines=True
        )
        table.add_column("#", justify="right", style="dim", no_wrap=True)
        table.add_column("Setting", overflow="fold")
        table.add_column("Value", justify="right", no_wrap=True)
        table.add_column("Default", justify="right", no_wrap=True, style="dim")
        table.add_column("Description", overflow="fold", style="dim")
        for index, info in enumerate(settings.SETTINGS_INFO, start=1):
            name = info["name"]
            changed = pending[name] != settings.current_values()[name]
            table.add_row(
                str(index),
                info["label"],
                _format_setting(pending[name]) + (" *" if changed else ""),
                _format_setting(settings.DEFAULTS[name]),
                info["description"],
                style="bold yellow" if changed else None,
            )
        console.print(table)
        if not console.is_terminal:
            return

        choice = _ask(
            console,
            "\n'<number> <value>' to change a setting (e.g. 1 20, 3 no, 4 none), "
            "'d' restore defaults, 's' save, 'c' cancel",
        )
        command = choice.lower()
        if command == "c":
            console.print("[yellow]Changes cancelled.[/yellow]")
            return
        if command == "s":
            old_interval = settings.CONTINUOUS_SEARCH_INTERVAL
            user_settings.save_settings(pending)
            if settings.CONTINUOUS_SEARCH_INTERVAL != old_interval:
                continuous_searches.reschedule(settings.CONTINUOUS_SEARCH_INTERVAL)
            console.print("[green]Settings saved.[/green]")
            return
        if command == "d":
            pending = dict(settings.DEFAULTS)
            continue

        parts = choice.split(maxsplit=1)
        number = _number_in(parts[0], len(settings.SETTINGS_INFO)) if parts else None
        if number is None or len(parts) < 2:
            console.print("[red]Invalid input.[/red]")
            continue
        name = settings.SETTINGS_INFO[number - 1]["name"]
        try:
            pending[name] = settings.validate(name, parts[1])
        except ValueError as exc:
            console.print(f"[red]{escape(str(exc))}[/red]")
