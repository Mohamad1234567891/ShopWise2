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

Product-page parsing. Extracts product data from Schema.org JSON-LD, microdata and the
visible DOM, picks the best real product image (filtering store logos and gallery noise)
and understands review pagination: next-page links, announced totals and page
predictions.
"""

import asyncio
import json
import re
from urllib.parse import parse_qsl, urlencode, urljoin, urlparse, urlunparse

from lxml import etree

from src.constants import regex_constants, string_constants
from src.core import settings
from src.core.data_acquisition.processing_and_extracting import data_processing
from src.core.data_analysis import relevance_analysis
from src.operations import (
    html_operations,
    json_operations,
    math_operations,
    string_operations,
    thread_operations,
    url_operations,
)


def next_page(url, received_count):
    """Generates the URL for the next page of an API review request by incrementing
    pagination query parameters (such as page numbers or item offsets) based on
    the number of items received so far.

    Args:
        url (str): The current API request URL containing pagination query parameters.
        received_count (int): The number of items received in the current batch, used to
                             increment offset-based pagination.

    Returns:
        str | None: The updated URL for the next page, or None if no recognized
        pagination parameter is found.

    Examples:
        # Increments a page parameter by 1:
        next_page("https://store.com/api/reviews?page=1", received_count=10)
        # Returns: "https://store.com/api/reviews?page=2"

        # Increments an offset parameter by received_count:
        next_page("https://store.com/api/reviews?offset=0", received_count=15)
        # Returns: "https://store.com/api/reviews?offset=15"
    """
    parsed = urlparse(url)
    query = parse_qsl(parsed.query, keep_blank_values=True)

    # Iterate through query parameters to identify page or offset keys
    for i, (key, value) in enumerate(query):
        if (
            value.isdigit()
            and key.lower()
            in string_constants.PAGE_PARAMS | string_constants.OFFSET_PARAMS
        ):
            # Page params increment by 1; offset params increment by the number of items
            # received
            step = (
                1
                if key.lower() in string_constants.PAGE_PARAMS
                else max(received_count, 1)
            )
            query[i] = (key, str(int(value) + step))
            return urlunparse(parsed._replace(query=urlencode(query)))

    return None


def announced_totals(data, received):
    """Extracts announced total item counts and page counts from API JSON response
    dictionaries (such as pagination metadata) using iterative traversal.

    Args:
        data (dict): The parsed JSON response dictionary containing potential metadata
            or pagination keys.
        received (int): The number of items already received or collected, used to
            validate minimum item counts.

    Returns:
        tuple[int | None, int | None]: A tuple of (items, pages), where each element is
        an integer count
                                      if discovered, or None if not present or invalid.

    Examples:
        # Extracts total items and pages from a pagination metadata structure:
        response_json = {"data": {"pagination": {"totalPages": 5, "totalItems": 120}}}
        totals, pages = announced_totals(response_json, received=20)
        # Returns: (120, 5)
    """
    items = pages = None
    stack = [data] if isinstance(data, dict) else []

    # Traverse the dictionary iteratively using a stack to find total/page keys
    while stack:
        node = stack.pop()
        for key, value in node.items():
            if isinstance(value, dict):
                stack.append(value)
            elif isinstance(value, int) and not isinstance(value, bool) and value > 0:
                key = str(key).lower()
                if key in string_constants.TOTAL_PAGE_KEYS and pages is None:
                    pages = value
                elif (
                    key in string_constants.TOTAL_ITEM_KEYS
                    and items is None
                    and value >= received
                ):
                    items = value

    return items, pages


def predict_pages(current_url, next_url, count):
    """Predicts and generates URLs for subsequent paginated pages in advance when the
    pagination pattern follows a predictable sequence (e.g., query parameters like
    ?page=2 or path segments like /page/2), enabling concurrent pre-fetching.

    Args:
        current_url (str): The URL of the current or first page.
        next_url (str): The URL of the immediate next page used to detect the pattern.
        count (int): The maximum number of subsequent page URLs to generate.

    Returns:
        list[str]: A list of Predicted URLs for upcoming pages, or an empty list if no
        pattern is detected.

    Examples:
        # Given current_url ending in ?page=1 and next_url ending in ?page=2, predicts 3
        pages ahead:
        predictPages("https://store.com/items?page=1", "https://store.com/items?page=2",
        3)
        # Returns: [
        #     "https://store.com/items?page=2",
        #     "https://store.com/items?page=3",
        #     "https://store.com/items?page=4"
        # ]
    """
    a, b = urlparse(current_url), urlparse(next_url)
    if a.netloc != b.netloc or count < 1:
        return []

    qa, qb = dict(parse_qsl(a.query)), parse_qsl(b.query)

    # Handle query-parameter based pagination (e.g., ?page=2, ?start=20)
    if a.path == b.path:
        for i, (key, value) in enumerate(qb):
            others = all(qa.get(k) == v for k, v in qb if k != key)
            previous = qa.get(key)
            if (
                value.isdigit()
                and others
                and previous != value
                and (previous is None or previous.isdigit())
            ):
                start = int(value)
                step = (
                    start - int(previous)
                    if previous is not None
                    else (1 if start == 2 else start)
                )
                if step <= 0:
                    return []
                urls = []
                for k in range(count):
                    query = list(qb)
                    query[i] = (key, str(start + k * step))
                    urls.append(urlunparse(b._replace(query=urlencode(query))))
                return urls
        return []

    # Handle path-segment based pagination (e.g., /page/2, /page/3)
    page_in_path = re.match(r"^(.*?/page[/=-]?)(\d+)(/?)$", b.path)
    if (
        a.query == b.query
        and page_in_path
        and page_in_path.group(2) == "2"
        and re.sub(r"/page[/=-]?\d+/?$", "", a.path).rstrip("/")
        == page_in_path.group(1).rstrip("/=-").rsplit("/page", 1)[0].rstrip("/")
    ):
        return [
            urlunparse(
                b._replace(
                    path=f"{page_in_path.group(1)}{2 + k}{page_in_path.group(3)}"
                )
            )
            for k in range(count)
        ]

    return []


def schema_types(node):
    """Extracts and normalizes all Schema.org types from a JSON-LD node dictionary,
    stripping URI prefixes or namespaces and converting them to lowercase lowercase
    sets.

    Args:
        node (dict): A Schema.org JSON-LD data node dictionary.

    Returns:
        set[str]: A set of normalized, lowercase schema type strings (e.g., {"product",
        "review"}).

    Examples:
        # Extracts normalized types from a schema node:
        node = {"@type": ["https://schema.org/Product", "Review"]}
        types = schema_types(node)
        # Returns: {"product", "review"}
    """
    t = node.get("@type")
    # Normalize '@type' value into a list whether it's a single string, a list of
    # strings, or missing
    t = [t] if isinstance(t, str) else t if isinstance(t, list) else []

    # Strip URL bases/namespaces (e.g., 'http://schema.org/Product' -> 'Product') and
    # lowercase
    return {str(x).rsplit("/", 1)[-1].rsplit(":", 1)[-1].lower() for x in t if x}


def schema_nodes(data, depth=0):
    """Recursively yields all valid Schema.org JSON-LD objects from a parsed data
    structure
    up to a maximum recursion depth, pruning irrelevant branches such as navigation
    elements,
    breadcrumbs, and related products.

    Args:
        data (dict | list): The parsed JSON-LD data structure or node.
        depth (int, optional): The current recursion depth used to prevent stack
            overflows. Defaults to 0.

    Yields:
        dict: Valid Schema.org data nodes encountered during traversal.

    Examples:
        # Yields all valid schema nodes from a parsed JSON-LD block:
        for node in schema_nodes(json_ld_data):
            print(schema_types(node))
    """
    if depth > 15:
        return

    if isinstance(data, list):
        for item in data:
            yield from schema_nodes(item, depth + 1)
    elif isinstance(data, dict):
        # Skip breadcrumbs and site navigation elements to focus on primary content
        if schema_types(data) & {"breadcrumblist", "sitenavigationelement"}:
            return

        yield data

        # Recurse into nested dictionaries and lists while skipping unrelated product
        # keys
        for key, value in data.items():
            if key not in string_constants.RELATED_KEYS and isinstance(
                value, (dict, list)
            ):
                yield from schema_nodes(value, depth + 1)


def schema_products(doc):
    """Extracts all product schema objects and HTML5 microdata product items from a
    parsed HTML document, filtering out irrelevant related items.

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).

    Returns:
        list[dict]: A list of dictionaries representing extracted product schema nodes
        and microdata items.

    Examples:
        # Extracts all product schemas and microdata from an HTML document:
        products = schema_products(parsed_doc)
        for product in products:
            print(product.get("@type"))
    """
    products = [
        n
        for n in schema_nodes(json_operations.json_ld_blocks(doc))
        if schema_types(n) & string_constants.PRODUCT_TYPES
    ]

    # Extract microdata products from elements marked with itemscope and Product
    # itemtype
    for scope in doc.xpath(
        '//*[@itemscope][contains(@itemtype,"Product") or contains(@itemtype,"product")]'
    ):
        if (
            not set((scope.get("itemprop") or "").split())
            & string_constants.RELATED_KEYS
        ):
            products.append(html_operations.microdata_item(scope))

    return products


def schema_price(node, depth=0):
    """Extracts and formats product pricing and currency information (e.g., '49999.00
    TRY')
    from Schema.org product nodes, supporting direct pricing, offers, AggregateOffers,
    price specifications, and product variants.

    Args:
        node (dict): A Schema.org product or offer node dictionary.
        depth (int, optional): The current recursion depth used to limit variant
            traversal. Defaults to 0.

    Returns:
        str | None: A formatted price and currency string, or None if no valid price is
        found.

    Examples:
        # Extracts price from a product node with an offer:
        product_node = {
            "@type": "Product",
            "offers": {"price": "49999.00", "priceCurrency": "TRY"}
        }
        price_str = schema_price(product_node)
        # Returns: "49999.00 TRY"
    """
    offers = node.get("offers")
    # Fallback: if offers are missing but price exists directly on the node, treat node
    # as its own offer
    if not isinstance(offers, (dict, list)) and node.get("price") not in (None, ""):
        offers = node

    flat = []
    # Flatten offer structures (handling single offers, lists, and nested
    # AggregateOffers)
    for offer in offers if isinstance(offers, list) else [offers]:
        if isinstance(offer, dict):
            flat.append(offer)
            inner = offer.get("offers")
            flat.extend(
                o
                for o in (inner if isinstance(inner, list) else [inner])
                if isinstance(o, dict)
            )

    # Iterate through flattened offers to extract price and currency
    for offer in flat:
        value = (
            offer.get("price")
            if offer.get("price") not in (None, "")
            else offer.get("lowPrice")
        )
        currency = string_operations.clean(offer.get("priceCurrency"))
        specs = offer.get("priceSpecification")

        # Check price specifications if direct price is missing
        for spec in specs if isinstance(specs, list) else [specs]:
            if (
                value in (None, "")
                and isinstance(spec, dict)
                and spec.get("price") not in (None, "")
                and not re.search(
                    r"strikethrough|listprice|msrp",
                    str(spec.get("priceType", "")),
                    re.I,
                )
            ):
                value, currency = (
                    spec.get("price"),
                    currency or string_operations.clean(spec.get("priceCurrency")),
                )

        if value not in (None, "") and not isinstance(value, (dict, list)):
            return f"{string_operations.clean(value)} {currency or ''}".strip()

    # Fallback: recursively search through product variants if allowed by depth limit
    variants = node.get("hasVariant")
    for variant in (
        (variants if isinstance(variants, list) else [variants]) if depth < 2 else []
    ):
        if isinstance(variant, dict):
            price = schema_price(variant, depth + 1)
            if price:
                return price

    return None


def schema_reviews(value):
    """Extracts and cleans review text strings from Schema.org Review objects,
    dictionaries, or lists of reviews by checking common text fields (`reviewBody`,
    `description`, `text`, or `name`).

    Args:
        value: A single Schema.org review dictionary, raw review string, or a list of
            review objects/strings.

    Returns:
        list[str]: A list of cleaned review text strings.

    Examples:
        # Extracts text from a Schema.org review dictionary:
        review_node = {"@type": "Review", "reviewBody": "Great product!", "author":
        "John"}
        texts = schema_reviews(review_node)
        # Returns: ["Great product!"]
    """
    texts = []
    # Normalize input to always iterate over a list of review items
    for review in value if isinstance(value, list) else [value]:
        if isinstance(review, dict):
            # Fallback across common schema review text keys
            text = (
                string_operations.clean(review.get("reviewBody"))
                or string_operations.clean(review.get("description"))
                or string_operations.clean(review.get("text"))
                or string_operations.clean(review.get("name"))
            )
        else:
            text = string_operations.clean(review)

        if text:
            texts.append(text)

    return texts


def next_page_link(doc, page_url):
    """Finds and extracts the absolute URL for the 'next page' of a paginated review
    list
    from an HTML document using semantic attributes, link relations, and text matching
    (supporting both English and Turkish descriptors).

    Args:
        doc: The parsed HTML document tree
        page_url (str): The URL of the current page, used for relative link resolution
            and path validation.

    Returns:
        str | None: The absolute URL pointing to the next review page, or None if no
        valid link is found.

    Examples:
        # Extracts the 'next page' URL from a parsed DOM tree:
        next_url = next_page_link(parsed_doc, "https://store.com/item/reviews?page=1")
    """
    # Extract path pattern without digits to ensure pagination stays within the same
    # structural path
    same_pattern = re.sub(r"\d+", "", urlparse(page_url).path.rstrip("/"))

    # Gather candidate hrefs from rel="next" links and anchor elements matching text or
    # semantic hints
    hrefs = doc.xpath('//link[@rel="next"]/@href | //a[@rel="next"]/@href')
    hrefs += [
        a.get("href")
        for a in doc.xpath("//a[@href]")
        if regex_constants.NEXT_TEXT_RE.match(
            string_operations.text_of(a)
            or string_operations.clean(a.get("aria-label"))
            or string_operations.clean(a.get("title"))
            or ""
        )
        or "next" in html_operations.extract_semantic(a)
        or "sonraki" in html_operations.extract_semantic(a)
    ]

    for href in hrefs:
        href = (href or "").strip()
        if href and not href.startswith(("#", "javascript:")):
            url = url_operations.clean_url(urljoin(page_url, href))
            # Validate that the candidate URL differs from current and matches the
            # pagination pattern structure
            if (
                url_operations.clean_sort_url(url)
                != url_operations.clean_sort_url(page_url)
                and re.sub(r"\d+", "", urlparse(url).path.rstrip("/")) == same_pattern
            ):
                return url

    return None


def schema_reviews(value):
    """Extracts and cleans review text strings from Schema.org Review objects,
    dictionaries, or lists of reviews by checking common text fields (`reviewBody`,
    `description`, `text`, or `name`).

    Args:
        value: A single Schema.org review dictionary, raw review string, or a list of
            review objects/strings.

    Returns:
        list[str]: A list of cleaned review text strings.

    Examples:
        # Extracts text from a Schema.org review dictionary:
        review_node = {"@type": "Review", "reviewBody": "Great product!", "author":
        "John"}
        texts = schema_reviews(review_node)
        # Returns: ["Great product!"]
    """
    texts = []
    # Normalize input to always iterate over a list of review items
    for review in value if isinstance(value, list) else [value]:
        if isinstance(review, dict):
            # Fallback across common schema review text keys
            text = (
                string_operations.clean(review.get("reviewBody"))
                or string_operations.clean(review.get("description"))
                or string_operations.clean(review.get("text"))
                or string_operations.clean(review.get("name"))
            )
        else:
            text = string_operations.clean(review)

        if text:
            texts.append(text)

    return texts


def first_product_image(value, page_url):
    """The first non-logo image from a schema image value (string or list).

    n11 and similar stores mix their own logo into the schema image list -
    skip any entry that looks like a logo/icon and return the first real
    product image instead."""
    entries = value if isinstance(value, (list, tuple)) else [value]
    for entry in entries:
        url = url_operations.first_url(entry, page_url)
        if url and not regex_constants.LOGO_IMAGE_RE.search(url):
            return url
    return url_operations.first_url(value, page_url)


def from_schema(node, page_url):
    variants = (
        node.get("hasVariant")
        if isinstance(node.get("hasVariant"), list)
        else [node.get("hasVariant")]
    )
    variant = next((v for v in variants if isinstance(v, dict)), {})
    data = {
        "productName": string_operations.clean(node.get("name")),
        "imageURL": first_product_image(node.get("image"), page_url)
        or first_product_image(variant.get("image"), page_url),
        "price": schema_price(node),
        "rating": None,
        "ratingAmount": None,
        "reviews": schema_reviews(node.get("review") or node.get("reviews")),
    }
    rating = node.get("aggregateRating")
    rating = rating[0] if isinstance(rating, list) and rating else rating
    if isinstance(rating, dict):
        data["rating"] = math_operations.convert_value_to_max_of_5(
            rating.get("ratingValue"), rating.get("bestRating")
        )
        data["ratingAmount"] = string_operations.get_count(
            rating.get("ratingCount")
            if rating.get("ratingCount") not in (None, "")
            else rating.get("reviewCount")
        )
    return data


def linked_pages(doc, page_url, next_url):
    """Discovers and extracts pagination links belonging to the same paginated list
    structure as the provided next_url (e.g., '1 2 3 4 ... Next' page links).

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).
        page_url (str): The absolute URL of the current page.
        next_url (str): The absolute URL of the next page, used as a structural pattern
            reference.

    Returns:
        list[str]: A sorted list of cleaned, unique pagination URLs matching the list
        shape.

    Examples:
        # Finds all accessible review list pagination pages:
        pagination_urls = linked_pages(parsed_doc, "https://store.com/reviews",
        "https://store.com/reviews?page=2")
    """
    if not next_url:
        return []

    shape = re.sub(r"\d+", "", urlparse(next_url).path.rstrip("/"))
    keys = set()

    for href in doc.xpath("//a/@href"):
        href = href.strip()
        if href and not href.startswith(("#", "javascript:")):
            url = url_operations.clean_url(urljoin(page_url, href))
            if (
                urlparse(url).netloc == urlparse(next_url).netloc
                and re.sub(r"\d+", "", urlparse(url).path.rstrip("/")) == shape
            ):
                keys.add(url_operations.clean_sort_url(url))

    return sorted(keys)


def reviews_on_page(html, page_url, captured=()):
    """Extracts all product reviews and pagination metadata from a raw HTML document
    and captured JSON payloads, aggregating them from schema markup, DOM elements,
    and embedded JSON.

    Args:
        html (str): The raw HTML content of the page.
        page_url (str): The URL of the current page, used as a reference for relative
            link resolution.
        captured (tuple/list, optional): Captured network/API JSON payloads containing
            auxiliary review data. Defaults to ().

    Returns:
        dict: A dictionary containing:
            - 'reviews' (list[str]): An aggregated list of unique extracted review
                texts.
            - 'next' (str | None): The resolved URL pointing to the next review page, if
                found.
            - 'linked' (list[str]): A list of all discovered pagination or linked review
                page URLs.

    Examples:
        # Extracts reviews and pagination links from an HTML page string:
        result = reviews_on_page(html_content, "https://store.com/item/reviews")
        print(result["reviews"])
        print(result["next"])
    """
    doc = html_operations.parse_html(html)
    reviews = []

    # Extract reviews from Schema.org JSON-LD blocks (Product types containing reviews
    # or standalone review nodes)
    for node in schema_nodes(json_operations.json_ld_blocks(doc)):
        if schema_types(node) & string_constants.PRODUCT_TYPES:
            string_operations.merge_reviews(
                reviews, schema_reviews(node.get("review") or node.get("reviews"))
            )
        elif "review" in schema_types(node):
            string_operations.merge_reviews(reviews, schema_reviews(node))

    # Extract reviews from standard schema products in the DOM
    for node in schema_products(doc):
        string_operations.merge_reviews(
            reviews, schema_reviews(node.get("review") or node.get("reviews"))
        )

    # Extract reviews directly from DOM elements using store selectors
    string_operations.merge_reviews(reviews, data_processing.dom_reviews(doc))

    # Extract reviews from any embedded JSON scripts found in the document
    string_operations.merge_reviews(
        reviews,
        string_operations.get_reviews_from_json_if_any(
            json_operations.embedded_json(doc)
        ),
    )

    # Extract reviews from any auxiliary captured network JSON items
    for item in captured:
        string_operations.merge_reviews(
            reviews, string_operations.get_reviews_from_json_if_any(item["data"])
        )

    # Determine the 'next page' pagination URL and all linked review pages
    next_url = next_page_link(doc, page_url)

    return {
        "reviews": reviews,
        "next": next_url,
        "linked": linked_pages(doc, page_url, next_url),
    }


async def js_reviews(fetcher, api, url, ids, into):
    """Asynchronously fetches reviews that only appear after JavaScript execution or
    dynamic API requests. It first attempts using a learned API template, falling back
    to full browser rendering and pattern learning if necessary, with concurrency locks
    to handle simultaneous learning phases.

    Args:
        fetcher: The network/browser fetching utility instance.
        api (object): The API helper instance managing review endpoints, templates, and
            learning state.
        url (str): The target product page URL.
        ids (list/dict): Product identification attributes needed for API review
            queries.
        into (list): A mutable collection where collected review texts are merged
            in-place.

    Examples:
        # Fetches dynamic reviews via learned API template or falls back to browser
        rendering:
        await js_reviews(fetcher, store["reviewApi"], pdp_url, data["ids"], reviews)
    """
    # Wait if another product task is currently learning the review request pattern
    if api.learning is not None and not api.learning.is_set():
        await api.learning.wait()

        # Attempt fetching using a pre-established API template if available
    if api.template and await api.fetch(fetcher, ids, url, into):
        return

    # Skip browser rendering if browsers previously failed or the store consistently
    # yields no reviews
    if fetcher.browser_failed or (api.renders >= 3 and api.renders_with_reviews == 0):
        return

    learner = api.learning is None
    if learner:
        api.learning = asyncio.Event()

    try:
        # Fall back to a full browser fetch to render dynamic content and capture review
        # payloads
        page = await fetcher.fetch_data_through_browser(
            url, navigate=True, open_reviews=True
        )
        api.renders += 1

        texts = (
            (
                await thread_operations.parallel_dispatch(
                    reviews_on_page, page["html"], page["url"], page["json"]
                )
            )["reviews"]
            if page["html"]
            else []
        )

        api.renders_with_reviews += bool(texts)
        string_operations.merge_reviews(into, texts)

        # If no template exists yet, attempt to learn API patterns from network/JSON
        # responses
        if not api.template and api.learn_patterns(page["json"], ids):
            await api.fetch(
                fetcher, ids, url, into
            )  # Fetch subsequent review pages using the newly learned request
    finally:
        if learner:
            api.learning.set()


async def collect_review_pages(fetcher, first_url, referer, into):
    """Asynchronously paginates through multiple pages of product reviews up to a
    configured
    maximum, fetching linked review pages concurrently in batches and then following
    sequential
    pagination links until no new reviews are found or limits are reached.

    Args:
        fetcher: The network/browser fetching utility instance.
        first_url (str): The starting URL for the first page of reviews.
        referer (str): The originating product detail page URL used as a referer header.
        into (list): A mutable collection where all collected review texts are merged
            in-place.

    Collects all reviews across paginated review sections up to MAX_REVIEW_PAGES:
    await collect_review_pages(fetcher, "https://store.com/item/reviews?page=1",
    "https://store.com/item/123", reviews)
    """
    found, limit = [], settings.MAX_REVIEW_PAGES or 200

    async def read_page(url):
        page = await fetcher.get(
            url,
            referer=referer,
            render_options={"navigate": True, "open_reviews": True},
        )
        if not page["html"] or page["status"] >= 400:
            return None, None
        return page, await thread_operations.parallel_dispatch(
            reviews_on_page, page["html"], page["url"], page["json"]
        )

    def add(result):  # True when the page brought new reviews
        before = len(found)
        texts = result["reviews"] if result else []
        string_operations.merge_reviews(found, texts)
        string_operations.merge_reviews(into, texts)
        return len(found) > before

    page, result = await read_page(first_url)
    if not add(result) or not result["next"] or limit <= 1:
        return

    read, visited, last = (
        1,
        {
            url_operations.clean_sort_url(first_url),
            url_operations.clean_sort_url(page["url"]),
        },
        result,
    )
    linked = set(result["linked"]) | {url_operations.clean_sort_url(result["next"])}
    batch = []

    # Predict and gather concurrently linked review pages (e.g., page 2, 3, etc.)
    for url in predict_pages(page["url"], result["next"], limit - 1):
        if url_operations.clean_sort_url(url) not in linked:
            break
        batch.append(url)

    if batch:
        for url, (_, res) in zip(
            batch, await asyncio.gather(*(read_page(u) for u in batch))
        ):
            read += 1
            visited.add(url_operations.clean_sort_url(url))
            if not add(res):
                return  # A page without new reviews signals the end of valid pagination
            last = res

    # Follow any remaining subsequent pagination links sequentially
    url = last["next"]
    while url and url_operations.clean_sort_url(url) not in visited and read < limit:
        visited.add(url_operations.clean_sort_url(url))
        _, res = await read_page(url)
        read += 1
        if not add(res):
            break
        url = res["next"]


def page_texts(root, start=None):
    """Yields every text fragment in an HTML document tree in document order along with
    its associated element (starting from an optional 'start' element). Text fragments
    following inline elements (like currency symbols or icons) are correctly attributed
    to their parent container.

    Args:
        root: The root HTML element tree (e.g., lxml element).
        start (optional): An element node to begin traversal from. Defaults to None
            (starts from root).

    Yields:
        tuple[str, etree.Element]: A tuple containing the text string and its associated
        lxml Element.

    Examples:
        # Iterates through all text segments starting from a specific product container:
        for text, el in page_texts(product_root, start_element):
            print(f"{el.tag}: {text}")
    """
    started = start is None
    for event, el in etree.iterwalk(root, events=("start", "end")):
        if event == "start":
            if not started:
                if el is not start:
                    continue
                started = True
            if el.text and isinstance(el.tag, str):
                yield el.text, el
        elif started and el.tail and el is not root:
            yield el.tail, el.getparent()


def pick_price(candidates, lowest_wins=False):
    """Selects the most accurate current product price from a list of price candidates,
    preferring active/current non-crossed-out prices, explicitly marked sale prices,
    or falling back to the first or lowest available price.

    Args:
        candidates (list[tuple[etree.Element, str]]): A list of tuples containing price
            elements and their string values.
        lowest_wins (bool, optional): If True and multiple unmarked prices exist,
            selects the lowest price (useful for product cards containing old and new
            prices). Defaults to False.

    Returns:
        str | None: The selected price string, or None if no candidates are provided.

    Examples:
        # Selects the active current price from extracted candidates:
        active_price = pick_price(price_candidates, lowest_wins=True)
    """
    if not candidates:
        return None

    current = [
        c for c in candidates if not data_processing.is_old_price(c[0])
    ] or candidates
    marked = [
        c
        for c in current
        if data_processing.price_words(c[0]) & string_constants.NOW_WORDS
        or (
            c[0].getparent() is not None
            and data_processing.price_words(c[0].getparent())
            & string_constants.NOW_WORDS
        )
    ]

    if marked:
        return marked[0][1]

    if (
        lowest_wins and len(current) > 1
    ):  # Two unmarked prices in a card typically represent old price + new price
        return min(
            current, key=lambda c: string_operations.extract_numbers_from_text(c[1])[0]
        )[1]

    return current[0][1]


def rating_from_page(root, skip=None):
    """Extracts product rating scores and review counts from HTML rating widgets,
    supporting
    aria-labels, star rating percentages, rating text values, and localized rating
    counts
    (compatible with English, Turkish, and multilingual patterns).

    Args:
        root: The root HTML element tree (e.g., lxml element).
        skip (callable, optional): A filter function taking an element and returning
            True to skip it. Defaults to None.

    Returns:
        tuple[float | None, int | None]: A tuple containing the normalized rating (out
        of 5) and the total review/rating count.

    Examples:
        # Extracts rating and review count from a product page tree:
        rating, review_count = rating_from_page(parsed_doc)
        print(f"Rating: {rating}/5 ({review_count} reviews)")
    """
    rating = amount = None
    for el in root.iter():
        if not isinstance(el.tag, str) or el.tag in string_constants.SKIP_TAGS:
            continue

        words = html_operations.extract_semantic(el)
        # 'rating-count' / 'ratingCount' designates the review count, not the score
        # itself
        is_rating = (
            any(
                t.startswith(string_constants.RATING_WORDS)
                or t.endswith(("rating", "stars"))
                for t in words
            )
            and "count" not in words
        )

        rating_here = False
        if rating is None and is_rating and not (skip and skip(el)):
            for value in (
                el.get("aria-label"),
                el.get("title"),
                el.get("data-rating"),
                el.get("data-value"),
                el.get("content") if el.get("itemprop") == "ratingValue" else None,
            ):
                rating = (
                    math_operations.convert_value_to_max_of_5(value)
                    if value and re.search(r"\d", value)
                    else None
                )
                if rating is not None:
                    break

            if rating is None:
                width = re.search(r"width:\s*([\d.]+)%", el.get("style") or "")
                if width and 0 < float(width.group(1)) <= 100:
                    rating = round(float(width.group(1)) / 20, 2)

            if rating is None:
                value = string_operations.text_of(el)
                if len(value) <= 40 and re.search(
                    r"^\s*\d(?:[.,]\d{1,2})?\s*$|\d\s*(?:/|out of|von|sur|su|de|z|"
                    r"üzerinden|中)\s*\d|\d\s*\D{0,12}\s*(?:/|out of|üzerinden)",
                    value,
                ):
                    rating = math_operations.convert_value_to_max_of_5(value)

            # E.g., '4,6' written next to star icons, with count in a child element:
            # '4,6 (1.234)'
            if rating is None:
                own = (
                    string_operations.clean(
                        " ".join(
                            t for t in [el.text] + [child.tail for child in el] if t
                        )
                    )
                    or ""
                )
                if re.fullmatch(r"\d[.,]\d{1,2}", own):
                    rating = math_operations.convert_value_to_max_of_5(own)

            rating_here = rating is not None

        # Extract the review count from count elements or rating elements whose text
        # represents a count ('320 ratings')
        if (
            amount is None
            and not rating_here
            and (
                not is_rating
                or regex_constants.COUNT_NEAR_RE.search(string_operations.text_of(el))
            )
        ):
            value = None
            if (
                words & string_constants.COUNT_WORDS
            ):  # E.g., '(1.234)', '87 reviews', 'Yorumlar (12)'
                text = string_operations.text_of(el)
                numbers = string_operations.extract_numbers_from_text(text)
                count_name = bool(
                    words & {"count", "total"}
                )  # 'review-count', 'ratingCount': any single number is valid
                value = (
                    text
                    if numbers
                    and len(text) <= 40
                    and "%" not in text
                    and not regex_constants.RATING_TEXT_RE.search(text)
                    and not regex_constants.DATE_RE.search(text)
                    and (
                        regex_constants.COUNT_NEAR_RE.match(text)
                        or len(numbers) == 1
                        and (
                            count_name
                            or regex_constants.BARE_COUNT_RE.fullmatch(text)
                            or regex_constants.COUNT_NEAR_RE.search(text)
                        )
                    )
                    else None
                )
            elif len(el) == 0 and el.tag in (
                "span",
                "div",
                "a",
                "small",
                "p",
                "b",
                "strong",
            ):
                match = regex_constants.COUNT_TEXT_RE.fullmatch(
                    string_operations.text_of(el)
                )
                value = (match.group(1) or match.group(2)) if match else None

            if value and not (skip and skip(el)):
                amount = string_operations.get_count(value)

        if rating is not None and amount is not None:
            break

    return rating, amount


def in_noise(el):
    """Inside header/footer/menus or a 'related products' / 'recently viewed' block."""
    for node in [el] + list(el.iterancestors()):
        if (
            node.tag in ("header", "footer", "nav")
            or html_operations.extract_semantic(node) & string_constants.NOISE_WORDS
        ):
            return True
    return False


def collect_image_sources(doc):
    """Every image URL the page actually displays - img tags, CSS backgrounds
    and gallery data-* attributes. Used to check whether a schema image is
    really shown on the page or is stale metadata."""
    sources = []
    for img in doc.xpath(".//img"):
        for attr in ("src", "data-src", "data-lazy-src", "data-original"):
            value = (img.get(attr) or "").strip()
            if value:
                sources.append(value)
        dynamic = img.get("data-a-dynamic-image")
        if dynamic:
            try:
                sources.extend(json.loads(dynamic).keys())
            except Exception:
                pass
    for element in doc.xpath(".//*[@style]"):
        sources.extend(
            re.findall(
                r"url\(\s*['\"]?([^'\"()]+)['\"]?\s*\)", element.get("style") or ""
            )
        )
    for element in doc.xpath(
        ".//*[@data-src or @data-zoom-image or @data-large or @data-full or "
        "@data-original or @data-lazy or @data-lazy-src or @data-image or "
        "@data-img or @data-bg]"
    ):
        for attr in (
            "data-src",
            "data-zoom-image",
            "data-large",
            "data-full",
            "data-original",
            "data-lazy",
            "data-lazy-src",
            "data-image",
            "data-img",
            "data-bg",
        ):
            value = (element.get(attr) or "").strip()
            if value and len(value) < 300:
                sources.append(value)
                break
    return sources


def best_image(root, page_url, title=None):
    """The main product image of a page region.

    Candidate images are collected from <img> tags, from inline CSS
    background-image declarations (many galleries lazy-load images through
    backgrounds, e.g. n11) and from data-* attributes holding image URLs.
    Each candidate is scored by:
      - words of the element and its closest containers (main/zoom words win,
        thumbnail/logo words lose),
      - how well its alt/aria-label text matches the product title,
      - its displayed size (large images win, tiny ones lose),
      - its position (images inside headers/footers/menus or "related"
        containers lose - store logos live there).
    Returns the absolute URL of the best candidate, or None."""
    best, best_score = None, -99
    title_runs = relevance_analysis.normalize_runs(title) if title else []

    candidates = []

    for img in root.xpath(".//img"):
        src = None

        # Amazon: data-a-dynamic-image is a JSON map of url -> [width, height];
        # the largest entry is the best-quality product image
        dynamic = img.get("data-a-dynamic-image")
        if dynamic:
            try:
                entries = json.loads(dynamic)
                src = max(
                    entries,
                    key=lambda url: (
                        int(entries[url][0]) if isinstance(entries[url], list) else 0
                    ),
                )
            except Exception:
                src = None

        if not src:
            for attr in (
                "data-old-hires",
                "data-zoom-image",
                "data-large",
                "data-full",
                "data-src",
                "data-original",
                "data-lazy",
                "data-lazy-src",
                "src",
            ):
                value = (img.get(attr) or "").strip()
                if value and not value.startswith("data:"):
                    src = value
                    break
        if not src and img.get("srcset"):
            src = img.get("srcset").split(",")[-1].strip().split(" ")[0]
        if src:
            candidates.append((img, src))

    # galleries that lazy-load through CSS backgrounds instead of <img> tags
    for element in root.xpath(".//*[@style]"):
        style = element.get("style") or ""
        for url in re.findall(r"url\(\s*['\"]?([^'\"()]+)['\"]?\s*\)", style):
            candidates.append((element, url))

    # galleries that keep image URLs in data-* attributes on divs (a fixed
    # list of attribute names keeps this scan fast)
    for element in root.xpath(
        ".//*[@data-src or @data-zoom-image or @data-large or @data-full or "
        "@data-original or @data-lazy or @data-lazy-src or @data-image or "
        "@data-img or @data-bg]"
    ):
        for attr in (
            "data-src",
            "data-zoom-image",
            "data-large",
            "data-full",
            "data-original",
            "data-lazy",
            "data-lazy-src",
            "data-image",
            "data-img",
            "data-bg",
        ):
            value = (element.get(attr) or "").strip()
            if (
                value
                and len(value) < 300
                and re.search(r"\.(?:jpe?g|png|webp|avif)(?:\?|#|$)", value, re.I)
            ):
                candidates.append((element, value))
                break  # one image attribute per element is enough

    for element, raw_src in candidates:
        src = raw_src.strip()
        if (
            not src
            or src.startswith("data:")
            or regex_constants.LOGO_IMAGE_RE.search(src)
        ):
            continue

        words = (
            set()
        )  # the element's own names, short data-* values, and its 3 closest containers
        for k, v in element.attrib.items():
            if k.startswith("data-") and v and len(v) < 60 and "/" not in v:
                words |= {
                    t
                    for t in re.split(
                        r"[\W_]+", regex_constants.CAMEL_RE.sub(r"\1 \2", v).lower()
                    )
                    if t
                }
        ancestors = list(element.iterancestors())
        for node in [element] + ancestors[:3]:
            words |= html_operations.extract_semantic(node)

        # a store logo lives in the header/footer/menus, and related-product
        # images live in "related/recommended" containers
        noise = any(
            node.tag in ("header", "footer", "nav")
            or html_operations.extract_semantic(node) & string_constants.NOISE_WORDS
            for node in ancestors[:6]
        )

        dimensions = [
            int(n)
            for attr in ("width", "height")
            for n in re.findall(r"\d+", (element.get(attr) or ""))
        ]
        small = any(
            re.fullmatch(r"\d{1,2}|100", n)
            for n in (element.get(a) or "" for a in ("width", "height"))
            if n
        ) or bool(dimensions and all(dim <= 100 for dim in dimensions))
        large = any(dim >= 300 for dim in dimensions)

        # the product image's alt text almost always describes the product,
        # while a logo's alt is the store name
        alt_similarity = 0.0
        if title_runs:
            alt_runs = relevance_analysis.normalize_runs(
                element.get("alt")
                or element.get("aria-label")
                or element.get("title")
                or ""
            )
            if alt_runs:
                alt_similarity = sum(1 for run in title_runs if run in alt_runs) / len(
                    title_runs
                )

        score = (
            3 * bool(words & string_constants.MAIN_IMAGE_WORDS)
            + 2
            * any(
                element.get(a)
                for a in (
                    "data-old-hires",
                    "data-zoom-image",
                    "data-large",
                    "data-full",
                )
            )
            + 6 * alt_similarity
            + 2 * large
            - 3 * bool(words & string_constants.THUMB_IMAGE_WORDS)
            - 2 * small
            - 4 * noise
        )

        if score > best_score:
            best, best_score = urljoin(page_url, src), score

    # never return a logo/icon just because it is the only image on the page -
    # "No image" is better than the store logo
    return best if best_score >= 0 else None


def dom_product(doc, page_url):
    """Extracts product details (title, price, rating, review count, and main image URL)
    from a product page lacking structured data (JSON-LD or microdata) by analyzing
    DOM structure, heading elements, document order, and visual/semantic regions.

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).
        page_url (str): The absolute URL of the page used for resolving relative image
            links.

    Returns:
        dict: A dictionary containing extracted product fields: 'productName', 'price',
              'rating', 'ratingAmount', and 'imageURL'.

    Examples:
        # Extracts product information purely from DOM heuristics:
        product_data = dom_product(parsed_doc, "https://store.com/item/123")
        print(product_data.get("productName"), product_data.get("price"))
    """
    body = doc.find("body") if doc.find("body") is not None else doc
    data = {
        "productName": None,
        "price": None,
        "rating": None,
        "ratingAmount": None,
        "imageURL": None,
    }

    # Locate the primary product <h1> heading (ignoring boilerplate noise)
    h1 = next(
        (
            h
            for h in body.iter("h1")
            if len(string_operations.text_of(h)) >= 3 and not in_noise(h)
        ),
        None,
    )
    data["productName"] = string_operations.text_of(h1) if h1 is not None else None

    # Establish document order map for element positioning
    order = {el: i for i, el in enumerate(body.iter())}
    start = order.get(h1, 0)

    # Search for price candidates appearing after the title, falling back to page-wide
    # search if needed
    candidates = []
    if h1 is not None:  # The product price typically appears after its title
        candidates = data_processing.price_candidates(
            body,
            start=h1,
            accept=lambda el: order.get(el, 0) > start and not in_noise(el),
            stop_after=40,
        )

    if (
        not candidates
    ):  # Fallback: scan all valid prices on the page outside noise regions
        candidates = data_processing.price_candidates(
            body, accept=lambda el: not in_noise(el)
        )

    candidates.sort(key=lambda c: order.get(c[0], 0))
    data["price"] = pick_price(candidates[:8])

    # Define the bounding region for rating and image extraction around the title and
    # price
    region = body
    if (
        h1 is not None and candidates
    ):  # Find the smallest ancestor element enclosing both title and price
        h1_ancestors = set(h1.iterancestors())
        region = next(
            (a for a in candidates[0][0].iterancestors() if a in h1_ancestors), body
        )
    elif (
        h1 is not None
    ):  # Fallback if no price found: expand around title until sufficient text length
        region = h1.getparent()
        while (
            region is not None
            and region.getparent() is not None
            and region.getparent().tag != "html"
            and len(string_operations.text_of(region)) < 300
        ):
            region = region.getparent()
        region = region if region is not None else body

    if h1 is not None:
        data["rating"], data["ratingAmount"] = rating_from_page(
            region, skip=lambda el: order.get(el, 0) < start or in_noise(el)
        )

        holder = region
        # Expand search upwards as image galleries are frequently siblings of the
        # title/price block
        for _ in range(3):
            data["imageURL"] = best_image(holder, page_url, data["productName"] or None)
            if (
                data["imageURL"]
                or holder.getparent() is None
                or holder.getparent().tag in ("body", "html")
            ):
                break
            holder = holder.getparent()

        # last resort: search the whole page - galleries are sometimes far
        # away from the title block (e.g. n11 loads them in a lazy container)
        if not data["imageURL"] and holder is not body:
            data["imageURL"] = best_image(body, page_url, data["productName"] or None)

    return data


def product_links_from_listing(doc, page_url, blocks):
    """Aggregates and extracts all product detail page URLs from a catalog or listing
    page
    using schema.org microdata, DOM product cards, embedded JSON objects, and structural
    pattern matching.

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).
        page_url (str): The absolute URL of the listing page.
        blocks (list): Embedded JSON blocks extracted from the page scripts.

    Returns:
        list[str]: A deduplicated list of absolute product URLs discovered on the page.

    Examples:
        # Extracts all product URLs from a category or search listing page:
        product_urls = product_links_from_listing(parsed_doc,
        "https://store.com/search", json_blocks)
    """
    site, page_key, found = (
        url_operations.get_domain_from_url(page_url),
        url_operations.clean_sort_url(page_url),
        {},
    )

    def add(url):
        if isinstance(url, str) and url.strip():
            url = url_operations.clean_url(urljoin(page_url, url.strip()))
            if (
                url.startswith("http")
                and url_operations.get_domain_from_url(url) == site
                and url_operations.clean_sort_url(url) != page_key
            ):
                path = urlparse(url).path
                # navigation pages (login, cart, campaigns, account, ...) and
                # review pages are not products - never add them as candidates
                if regex_constants.JUNK_PATH_RE.search(
                    path
                ) or regex_constants.REVIEW_LINK_RE.search(path):
                    return
                found.setdefault(url_operations.clean_sort_url(url), url)

    # 1. Schema.org product lists and JSON-LD nodes
    for node in schema_nodes(json_operations.json_ld_blocks(doc)):
        types = schema_types(node)
        item = node.get("item")
        if types & string_constants.PRODUCT_TYPES:
            add(node.get("url"))
        elif "listitem" in types:
            add(
                (item.get("url") or item.get("@id"))
                if isinstance(item, dict)
                else (node.get("url") or item)
            )

    # Microdata product scopes
    for scope in doc.xpath('//*[@itemscope][contains(@itemtype,"Product")]'):
        add(html_operations.microdata_item(scope).get("url"))

    # 2. Product cards (price + link association)
    for url in html_operations.card_links(doc, page_url):
        add(url)

    # 3. Product objects embedded in page JSON blocks
    for url in json_operations.json_product_links(blocks, page_url):
        add(url)

    # 4. Fallback: repeated link pattern matching
    if not found:
        for url in url_operations.pattern_links(doc, page_url):
            add(url)

    return list(found.values())


def extract_product_page(html, page_url, captured=()):
    """Extracts all comprehensive product details from a product page HTML document,
    including metadata, schema structured data, DOM fallback heuristics, reviews,
    review page pagination links, store names, and product identifiers.

    Args:
        html (str): The raw HTML content of the product page.
        page_url (str): The absolute URL of the product page.
        captured (tuple, optional): Captured network payloads or embedded data items.
            Defaults to ().

    Returns:
        dict: A dictionary containing all extracted product fields ('productName',
            'imageURL',
              'price', 'rating', 'ratingAmount', 'reviews', 'pageTitle', 'storeName',
              'reviewLinks', 'ids').

    Examples:
        # Extracts full product details and reviews from a product page:
        product_info = extract_product_page(html_content, "https://store.com/item/123")
    """
    doc = html_operations.parse_html(html)
    metas = data_processing.extract_meta_tags(doc)
    canonical = doc.xpath(
        '//link[translate(@rel,"CANONICAL","canonical")="canonical"]/@href'
    )
    keys = {url_operations.clean_sort_url(page_url)} | (
        {url_operations.clean_sort_url(urljoin(page_url, canonical[0]))}
        if canonical
        else set()
    )
    products = schema_products(doc)

    # Prefer schema blocks whose image is a real product image - n11 and
    # similar stores embed related products and their own logo as additional
    # schema blocks, and picking one of those gave a logo or a wrong photo.
    def has_good_image(product):
        image = product.get("image")
        image = image[0] if isinstance(image, list) and image else image
        return not (
            isinstance(image, str) and regex_constants.LOGO_IMAGE_RE.search(image)
        )

    selectable = [n for n in products if has_good_image(n)] or products

    # prefer the schema block whose name matches the page title - n11 and
    # similar stores embed related products as extra schema blocks, and
    # without this check a kılıf page could get the tablet's photo
    page_title_text = string_operations.clean(doc.findtext(".//title")) or ""
    title_runs = relevance_analysis.normalize_runs(page_title_text)

    def name_overlap(product):
        name_runs = relevance_analysis.normalize_runs(product.get("name") or "")
        if not title_runs or not name_runs:
            return 0.0
        return sum(1 for run in name_runs if run in title_runs) / len(name_runs)

    node = (
        next(
            (
                n
                for n in selectable
                if isinstance(n.get("url"), str)
                and url_operations.clean_sort_url(urljoin(page_url, n["url"])) in keys
            ),
            None,
        )
        or next(
            (n for n in selectable if schema_price(n) and name_overlap(n) > 0.5), None
        )
        or max(selectable, key=name_overlap, default=None)
    )

    empty = {
        "productName": None,
        "imageURL": None,
        "price": None,
        "rating": None,
        "ratingAmount": None,
        "reviews": [],
    }
    data = from_schema(node, page_url) if node else empty

    # n11 and similar stores sometimes put their LOGO into the schema image
    # (n11scdn.../a1/org/...). Never trust a logo-looking schema image - let
    # the DOM heuristics find the real product photo instead.
    if data["imageURL"] and regex_constants.LOGO_IMAGE_RE.search(data["imageURL"]):
        data["imageURL"] = None

    # The schema image is only trustworthy when the page actually displays
    # it. n11 accessories carry the TABLET's photo in their own schema while
    # the visible gallery shows the real product - in that case the visible
    # gallery image wins.
    dom_image_needed = any(
        data[k] in (None, "")
        for k in ("productName", "price", "rating", "ratingAmount", "imageURL")
    )
    displayed = set()
    if data["imageURL"]:
        displayed = {
            url_operations.clean_sort_url(src) for src in collect_image_sources(doc)
        }
        if url_operations.clean_sort_url(data["imageURL"]) not in displayed:
            dom_image_needed = True

    # Fill gaps using meta tags, then fallback to visible DOM heuristics
    if not data["imageURL"]:
        meta_image = url_operations.first_url(
            metas.get("og:image")
            or metas.get("og:image:secure_url")
            or metas.get("twitter:image"),
            page_url,
        )
        # n11 and similar stores put their LOGO into og:image - never trust a
        # logo-looking meta image, let the DOM heuristics decide instead
        if meta_image and not regex_constants.LOGO_IMAGE_RE.search(meta_image):
            data["imageURL"] = meta_image
    if not data["price"]:
        amount = (
            metas.get("product:price:amount")
            or metas.get("og:price:amount")
            or metas.get("product:sale_price:amount")
        )
        currency = (
            metas.get("product:price:currency") or metas.get("og:price:currency") or ""
        )
        data["price"] = (
            f"{string_operations.clean(amount)} {string_operations.clean(currency) or ''}".strip()
            if string_operations.clean(amount)
            else None
        )

    if dom_image_needed:
        dom = dom_product(doc, page_url)
        for key in ("productName", "price", "rating", "ratingAmount", "imageURL"):
            if data[key] in (None, ""):
                data[key] = dom[key]
        # prefer the visible gallery image over a schema image that the page
        # never displays anywhere
        if (
            data["imageURL"]
            and dom.get("imageURL")
            and url_operations.clean_sort_url(data["imageURL"]) not in displayed
            and url_operations.clean_sort_url(data["imageURL"])
            != url_operations.clean_sort_url(dom["imageURL"])
        ):
            data["imageURL"] = dom["imageURL"]

    # final safety net: no matter which source produced it, a logo-shaped
    # image is never a product image
    if data["imageURL"] and regex_constants.LOGO_IMAGE_RE.search(data["imageURL"]):
        data["imageURL"] = None

    data["productName"] = data["productName"] or string_operations.clean(
        metas.get("og:title")
    )
    data["pageTitle"] = string_operations.clean(
        doc.findtext(".//title")
    )  # Fallback name (browser tab title)

    # Aggregate reviews from schema, DOM, embedded JSON blocks, and captured data
    reviews = string_operations.merge_reviews(
        list(data["reviews"]), data_processing.dom_reviews(doc)
    )
    string_operations.merge_reviews(
        reviews,
        string_operations.get_reviews_from_json_if_any(
            json_operations.embedded_json(doc)
        ),
    )
    for item in captured:
        string_operations.merge_reviews(
            reviews, string_operations.get_reviews_from_json_if_any(item["data"])
        )
    data["reviews"] = reviews

    data["storeName"] = data_processing.store_name_of(doc, metas, page_url)
    data["reviewLinks"] = data_processing.review_page_links(doc, page_url)

    id_keys = (
        "sku",
        "productID",
        "productGroupID",
        "mpn",
        "gtin13",
        "gtin",
        "gtin12",
        "gtin8",
    )
    variant = (
        next(
            (
                v
                for v in (
                    node.get("hasVariant")
                    if isinstance(node.get("hasVariant"), list)
                    else [node.get("hasVariant")]
                )
                if isinstance(v, dict)
            ),
            {},
        )
        if node
        else {}
    )
    data["ids"] = url_operations.extract_ids(
        page_url,
        [(k, node.get(k)) for k in id_keys]
        + [("variant" + k, variant.get(k)) for k in id_keys]
        if node
        else [],
    )
    return data


def reviews_on_page(html, page_url, captured=()):
    """Extracts all review opinions present on a given page (product page or dedicated
    review page)
    along with pagination links for subsequent review pages ('next' and 'linked').

    Args:
        html (str): The raw HTML content of the review page.
        page_url (str): The absolute URL of the review page.
        captured (tuple, optional): Captured network payloads or embedded data items.
            Defaults to ().

    Returns:
        dict: A dictionary containing 'reviews' (list of review strings), 'next' (next
            page URL),
              and 'linked' (sorted list of matching pagination URLs).

    Examples:
        # Extracts reviews and pagination links from a product review page:
        review_data = reviews_on_page(html_content,
        "https://store.com/item/123/reviews")
    """
    doc = html_operations.parse_html(html)
    reviews = []

    for node in schema_nodes(json_operations.json_ld_blocks(doc)):
        if schema_types(node) & string_constants.PRODUCT_TYPES:
            string_operations.merge_reviews(
                reviews, schema_reviews(node.get("review") or node.get("reviews"))
            )
        elif "review" in schema_types(node):
            string_operations.merge_reviews(reviews, schema_reviews(node))

    for node in schema_products(doc):
        string_operations.merge_reviews(
            reviews, schema_reviews(node.get("review") or node.get("reviews"))
        )

    string_operations.merge_reviews(reviews, data_processing.dom_reviews(doc))
    string_operations.merge_reviews(
        reviews,
        string_operations.get_reviews_from_json_if_any(
            json_operations.embedded_json(doc)
        ),
    )

    for item in captured:
        string_operations.merge_reviews(
            reviews, string_operations.get_reviews_from_json_if_any(item["data"])
        )

    next_url = next_page_link(doc, page_url)
    return {
        "reviews": reviews,
        "next": next_url,
        "linked": linked_pages(doc, page_url, next_url),
    }
