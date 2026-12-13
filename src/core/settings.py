"""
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
