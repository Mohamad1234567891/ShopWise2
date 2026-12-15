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

Runtime tunables and their defaults for the whole pipeline: products per store,
    review-page limits, per-store HTTP concurrency, browser tabs, timeouts, the
    session-wide watchdog and the price-cluster keep factors. update_settings(...)
    applies CLI overrides without touching the defaults.
"""

# ================================================================ SETTINGS
MAX_PRODUCTS = 30  # products per store (None = every product found on the listing page)
MAX_SEARCH_RESULTS = 7  # Maximum Results From querying DuckDuckGo
GET_REVIEWS = True  # False = skip reviews entirely (fastest: product data only)
MAX_REVIEW_PAGES = (
    3  # review pages read per product (None = all of them; slower on big products)
)
HTTP_PER_STORE = 6  # downloads at the same time on one store (6 = what Chrome does)
BROWSER_TABS = 4  # browser tabs running at the same time
REQUEST_TIMEOUT = 20  # seconds per download
PRODUCT_TIME_LIMIT = 20  # seconds for one product's reviews
# seconds allowed for the whole scraping session before showing the results collected so
# far
SCRAPE_TIME_LIMIT = 240
VERBOSE = False  # print every product as JSON while running
CLUSTER_GAP_FACTOR = 1.5  # a jump larger than 50% starts a new price cluster
KEEP_MIN_FACTOR = (
    0.45  # clusters closer than this (x the main cluster median) stay in the results
)
KEEP_MAX_FACTOR = (
    2.2  # clusters farther than this (x the main cluster median) are removed
)

# ================================================================ PERSISTENCE
# How often (seconds) the background service re-runs every continuous search.
CONTINUOUS_SEARCH_INTERVAL = 60 * 60
# How long (seconds) a cached search stays valid when it is NOT a continuous search.
# Continuous searches keep their cache forever because they refresh it every interval.
CACHE_TTL = 24 * 60 * 60
# How often (seconds) the open GUI re-reads the database to pick up the results and
# notifications produced by the background service.
GUI_REFRESH_INTERVAL = 30

NOT_GIVEN = object()


def update_settings(
    max_products=NOT_GIVEN,
    max_search_results=NOT_GIVEN,
    get_reviews=NOT_GIVEN,
    max_review_pages=NOT_GIVEN,
    http_per_store=NOT_GIVEN,
    browser_tabs=NOT_GIVEN,
    request_timeout=NOT_GIVEN,
    product_time_limit=NOT_GIVEN,
    verbose=NOT_GIVEN,
    cluster_gap_factor=NOT_GIVEN,
    min_factor=NOT_GIVEN,
    max_factor=NOT_GIVEN,
):
    global \
        MAX_PRODUCTS, \
        MAX_SEARCH_RESULTS, \
        GET_REVIEWS, \
        MAX_REVIEW_PAGES, \
        HTTP_PER_STORE, \
        BROWSER_TABS, \
        REQUEST_TIMEOUT, \
        PRODUCT_TIME_LIMIT, \
        VERBOSE, \
        CLUSTER_GAP_FACTOR, \
        KEEP_MIN_FACTOR, \
        KEEP_MAX_FACTOR

    if max_products is not NOT_GIVEN and max_products:
        MAX_PRODUCTS = max_products
    if max_search_results is not NOT_GIVEN and max_search_results:
        MAX_SEARCH_RESULTS = max_search_results
    if get_reviews is not NOT_GIVEN and get_reviews:
        GET_REVIEWS = get_reviews
    if max_review_pages is not NOT_GIVEN and max_review_pages:
        MAX_REVIEW_PAGES = max_review_pages
    if http_per_store is not NOT_GIVEN and http_per_store:
        HTTP_PER_STORE = http_per_store
    if browser_tabs is not NOT_GIVEN and browser_tabs:
        BROWSER_TABS = browser_tabs
    if request_timeout is not NOT_GIVEN and request_timeout:
        REQUEST_TIMEOUT = request_timeout
    if product_time_limit is not NOT_GIVEN and product_time_limit:
        PRODUCT_TIME_LIMIT = product_time_limit
    if verbose is not NOT_GIVEN and verbose:
        VERBOSE = verbose
    if cluster_gap_factor is not NOT_GIVEN and cluster_gap_factor:
        CLUSTER_GAP_FACTOR = cluster_gap_factor
    if min_factor is not NOT_GIVEN and min_factor:
        KEEP_MIN_FACTOR = min_factor
    if max_factor is not NOT_GIVEN and max_factor:
        KEEP_MAX_FACTOR = max_factor


# ================================================================ EDITABLE SETTINGS
# Every setting above, described once so the GUI Settings panel and the CLI settings
# menu can both edit it. kind: "int", "optional_int" (None = no limit), "float",
# "bool". Edited values are saved in the settings part of the database and applied at
# startup by src.database.user_settings; never-edited settings keep the defaults.
SETTINGS_INFO = [
    {
        "name": "MAX_PRODUCTS",
        "label": "Products per store",
        "kind": "optional_int",
        "min": 1,
        "max": 500,
        "description": "Maximum products read from each store (no limit = every "
        "product found on the listing page).",
    },
    {
        "name": "MAX_SEARCH_RESULTS",
        "label": "Search results",
        "kind": "int",
        "min": 1,
        "max": 100,
        "description": "Maximum results taken from a search engine query.",
    },
    {
        "name": "GET_REVIEWS",
        "label": "Read reviews",
        "kind": "bool",
        "description": "Read customer reviews (turn off for the fastest searches).",
    },
    {
        "name": "MAX_REVIEW_PAGES",
        "label": "Review pages per product",
        "kind": "optional_int",
        "min": 1,
        "max": 100,
        "description": "Review pages read per product (no limit = all of them; "
        "slower on big products).",
    },
    {
        "name": "HTTP_PER_STORE",
        "label": "Downloads per store",
        "kind": "int",
        "min": 1,
        "max": 32,
        "description": "Downloads at the same time on one store (6 = what Chrome "
        "does).",
    },
    {
        "name": "BROWSER_TABS",
        "label": "Browser tabs",
        "kind": "int",
        "min": 1,
        "max": 16,
        "description": "Browser tabs running at the same time.",
    },
    {
        "name": "REQUEST_TIMEOUT",
        "label": "Request timeout (seconds)",
        "kind": "int",
        "min": 1,
        "max": 300,
        "description": "Seconds allowed for one download.",
    },
    {
        "name": "PRODUCT_TIME_LIMIT",
        "label": "Review time per product (seconds)",
        "kind": "int",
        "min": 1,
        "max": 600,
        "description": "Seconds allowed for reading one product's reviews.",
    },
    {
        "name": "SCRAPE_TIME_LIMIT",
        "label": "Search time limit (seconds)",
        "kind": "int",
        "min": 10,
        "max": 3600,
        "description": "Seconds allowed for a whole search before the results "
        "collected so far are shown.",
    },
    {
        "name": "VERBOSE",
        "label": "Verbose output",
        "kind": "bool",
        "description": "Print every product and step while searching.",
    },
    {
        "name": "CLUSTER_GAP_FACTOR",
        "label": "Price cluster gap",
        "kind": "float",
        "min": 1.01,
        "max": 10.0,
        "description": "A price jump larger than this factor starts a new price "
        "cluster (1.5 = 50%).",
    },
    {
        "name": "KEEP_MIN_FACTOR",
        "label": "Keep clusters above (x median)",
        "kind": "float",
        "min": 0.01,
        "max": 1.0,
        "description": "Price clusters cheaper than this x the main cluster median "
        "are removed (accessories).",
    },
    {
        "name": "KEEP_MAX_FACTOR",
        "label": "Keep clusters below (x median)",
        "kind": "float",
        "min": 1.0,
        "max": 20.0,
        "description": "Price clusters pricier than this x the main cluster median "
        "are removed.",
    },
    {
        "name": "CONTINUOUS_SEARCH_INTERVAL",
        "label": "Continues search interval (seconds)",
        "kind": "int",
        "min": 60,
        "max": 7 * 24 * 60 * 60,
        "description": "How often the background service re-runs every continuous "
        "search (3600 = every hour).",
    },
    {
        "name": "CACHE_TTL",
        "label": "Cache lifetime (seconds)",
        "kind": "int",
        "min": 60,
        "max": 365 * 24 * 60 * 60,
        "description": "How long a search that is not a continuous search stays "
        "cached (86400 = 24 hours).",
    },
    {
        "name": "GUI_REFRESH_INTERVAL",
        "label": "GUI refresh interval (seconds)",
        "kind": "int",
        "min": 5,
        "max": 3600,
        "description": "How often the open app picks up the results and alerts of "
        "the background service.",
    },
]

SETTINGS_BY_NAME = {info["name"]: info for info in SETTINGS_INFO}

# The values written in this file, kept untouched so they can always be restored.
DEFAULTS = {info["name"]: globals()[info["name"]] for info in SETTINGS_INFO}


def validate(name, value):
    """Converts a value (from the database, the GUI or typed in the CLI) to the type of
    the setting and checks its range. Raises ValueError when it is not valid."""
    info = SETTINGS_BY_NAME.get(name)
    if info is None:
        raise ValueError(f"Unknown setting: {name}")

    kind = info["kind"]
    if kind == "bool":
        if isinstance(value, bool):
            return value
        text = str(value).strip().lower()
        if text in ("1", "true", "yes", "on", "y"):
            return True
        if text in ("0", "false", "no", "off", "n"):
            return False
        raise ValueError(f"{info['label']}: expected yes or no")

    if kind == "optional_int" and (
        value is None or str(value).strip().lower() in ("", "none", "no limit", "all")
    ):
        return None

    try:
        number = float(value) if kind == "float" else int(str(value).strip())
    except (TypeError, ValueError):
        expected = "a number" if kind == "float" else "a whole number"
        raise ValueError(f"{info['label']}: expected {expected}") from None
    if isinstance(value, bool):
        raise ValueError(f"{info['label']}: expected a number")
    if not info["min"] <= number <= info["max"]:
        raise ValueError(
            f"{info['label']}: must be between {info['min']} and {info['max']}"
        )
    return number


def current_values():
    return {info["name"]: globals()[info["name"]] for info in SETTINGS_INFO}


def apply_values(values):
    """Sets settings by name (validated). Settings not given keep their value."""
    for name, value in values.items():
        globals()[name] = validate(name, value)


def restore_defaults():
    apply_values(DEFAULTS)
