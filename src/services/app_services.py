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

The ShopWise2 actions shared by the GUI and the CLI, so both behave the same way:
startup housekeeping, starting and stopping continuous searches.
"""

from src.database import caches, continuous_searches
from src.services import autostart, launcher


def on_app_start():
    """Deletes expired caches and makes sure the background service runs (and starts
    at login) while continuous searches exist."""
    caches.purge_expired()
    if continuous_searches.list_continuous_searches():
        autostart.enable()
        launcher.ensure_service_running()


def start_continuous_search(query):
    """Adds a continuous search for a query whose results were just shown (and are
    cached), and starts the background service. Returns the search row."""
    search = continuous_searches.add_continuous_search(query)
    autostart.enable()
    launcher.ensure_service_running()
    return search


def stop_continuous_search(search_id):
    """Removes a continuous search. With none left, the login entry is removed and
    the background service exits by itself."""
    continuous_searches.remove_continuous_search(search_id)
    if not continuous_searches.list_continuous_searches():
        autostart.disable()
