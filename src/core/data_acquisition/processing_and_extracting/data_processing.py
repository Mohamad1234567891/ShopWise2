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

Extraction heuristics for store pages. Turns raw HTML and JSON into product fields:
price candidates and word lists, visible text, review bodies from the DOM or embedded
JSON, counters (total reviews...), meta tags and the phase-1 processing used by Scraper.
It also collects the deferred reviews for the products that end up being displayed.
"""

import asyncio
import json
import re
from urllib.parse import urljoin, urlparse

from lxml import etree

from src.constants import constants, regex_constants, string_constants
from src.core import settings
from src.core.data_acquisition.processing_and_extracting import product_page
from src.operations import (
    html_operations,
    json_operations,
    string_operations,
    thread_operations,
    url_operations,
)


async def more_reviews(fetcher, store, pdp_url, page, data, reviews):
    """Asynchronously fetches additional product reviews beyond those present on the
       initial product detail page, handling multi-page review pagination or fallback
       JavaScript/API review fetching.

    Args:
        fetcher: The network/browser fetching utility instance.
        store (dict): Metadata dictionary containing store configuration (e.g.,
            'reviewApi').
        pdp_url (str): The target product detail page URL.
        page (dict): The current page dictionary containing metadata like URL and
            transport method.
        data (dict): Parsed product dictionary containing review links and
            identification attributes.
        reviews (list): Mutable list where newly collected reviews are appended
            in-place.

    Fetches secondary review pages or triggers JS/API review requests if initial reviews
    are empty:
    await more_reviews(fetcher, store, pdp_url, page, data, reviews)
    """
    if data["reviewLinks"]:
        await product_page.collect_review_pages(
            fetcher, data["reviewLinks"][0], page["url"], reviews
        )

    http_mode = (
        fetcher.http_requestor is not None
        and url_operations.get_domain_from_url(pdp_url) not in fetcher.browser_only
    )

    if not reviews and http_mode:
        # Fallback: If raw collection yielded no reviews, attempt fetching via store
        # review API or browser target
        target = (
            data["reviewLinks"][0]
            if data["reviewLinks"]
            else (pdp_url if page["via"] == "http" else None)
        )
        if target:
            await product_page.js_reviews(
                fetcher, store["reviewApi"], target, data["ids"], reviews
            )


async def process_product(fetcher, store, index, pdp_url, listing_url, progress):
    """Asynchronously processes an individual product detail page (PDP), handling
    initial fetching, client-side JavaScript rendering fallback, deep review pagination
    with timeout safety, and structuring the final product record.

    Args:
        fetcher: The network/browser fetching utility instance.
        store (dict): Metadata dictionary containing store configuration and results
            list.
        index (int): Sequential index of the product for ordering.
        pdp_url (str): The target product detail page URL.
        listing_url (str): The originating listing page URL used as a referer.
        progress (dict): Shared dictionary tracking overall scraping metrics and totals.

    Examples:
        # After successful extraction and processing, the product data is
        # appended to store["results"] along with its index:

        # store["results"] layout:
        # [
        #     (1, {
        #         "storeName": "TechStore",
        #         "productName": "Wireless Gaming Mouse",
        #         "price": "$49.99",
        #         "rating": 4.6,
        #         "imageURL": "https://store.com/images/mouse.jpg",
        #         "productURL": "https://store.com/item/123",
        #         "ratingAmount": 128,
        #         "reviews": ["Great battery life!", "Very responsive."]
        #     })
        # ]
    """
    try:
        # Phase 1 fetches the product page and extracts its data. Reviews are
        # NOT crawled here anymore - collect_reviews_for_product runs later, only
        # for the products that survived filtering, so irrelevant products
        # never waste time on review crawling.
        page = await fetcher.get(
            pdp_url,
            referer=listing_url,
            render_options={"navigate": True},
            priority=constants.NEXT,
        )

        if not page["html"] or page["blocked"] or page["status"] >= 400:
            reason = page.get("error") or (
                "blocked by the store" if page["blocked"] else f"HTTP {page['status']}"
            )
            if settings.VERBOSE:
                print(f"  -> Error processing product page {pdp_url}: {reason}")
            return
        data = await thread_operations.parallel_dispatch(
            product_page.extract_product_page, page["html"], page["url"], page["json"]
        )

        # Fallback: If raw HTTP missed key attributes due to dynamic JS rendering,
        # escalate to a browser fetch
        if (
            page["via"] == "http"
            and not (data["price"] and (data["productName"] or data["pageTitle"]))
            and not fetcher.browser_failed
        ):
            rendered = await fetcher.fetch_data_through_browser(pdp_url, navigate=True)
            if rendered["html"] and not rendered["blocked"]:
                more = await thread_operations.parallel_dispatch(
                    product_page.extract_product_page,
                    rendered["html"],
                    rendered["url"],
                    rendered["json"],
                )
                for key in (
                    "productName",
                    "price",
                    "rating",
                    "ratingAmount",
                    "imageURL",
                    "pageTitle",
                ):
                    if data[key] in (None, ""):
                        data[key] = more[key]
                string_operations.merge_reviews(data["reviews"], more["reviews"])
                data["reviewLinks"] = data["reviewLinks"] or more["reviewLinks"]
                page = rendered

        product_data = {
            "storeName": data["storeName"],
            "productName": data["productName"] or data["pageTitle"] or "N/A",
            "price": data["price"] or "N/A",
            "rating": data["rating"] if data["rating"] is not None else "N/A",
            "imageURL": data["imageURL"] or "N/A",
            "productURL": url_operations.clean_url(page["url"]),
            "ratingAmount": data["ratingAmount"]
            if data["ratingAmount"] is not None
            else "N/A",
            "reviews": list(data["reviews"]) if settings.GET_REVIEWS else [],
            # review context kept for the deferred review-crawling phase
            "reviewLinks": data["reviewLinks"],
            "ids": data["ids"],
        }
        store["results"].append((index, product_data))
        progress["done"] += 1

        if settings.VERBOSE:
            print(
                f"=== Processed Product {progress['done']}/{progress['total']} ({store['domain']}) ==="
            )
            print(json.dumps(product_data, indent=4, ensure_ascii=False))
            print("-" * 50)

    except Exception as e:
        if settings.VERBOSE:
            print(
                f"  -> Error processing product page {pdp_url}: {type(e).__name__}: {e}"
            )
        else:
            print("", end="")


async def collect_reviews_for_product(fetcher, store, product):
    """Crawls the additional reviews of one product that survived filtering.

    This is the deferred review phase: only the products the user will
    actually see pay this cost, so the expensive review crawling never runs
    for irrelevant products."""
    if not settings.GET_REVIEWS or settings.MAX_REVIEW_PAGES == 0:
        return
    try:
        rating_amount = product.get("ratingAmount")
        if rating_amount in (None, "", "N/A", 0, "0"):
            return

        data = {
            "reviewLinks": product.get("reviewLinks", []),
            "ids": product.get("ids", {}),
        }
        reviews = list(product.get("reviews", []))
        page = {"url": product.get("productURL", ""), "via": "http"}
        try:
            await asyncio.wait_for(
                more_reviews(
                    fetcher, store, product.get("productURL", ""), page, data, reviews
                ),
                settings.PRODUCT_TIME_LIMIT,
            )
        except asyncio.TimeoutError:
            pass
        product["reviews"] = reviews
    except Exception:
        pass


def extract_meta_tags(doc):
    """Extracts and maps all HTML meta tags from a parsed document tree into a
    dictionary,
    using property, name, or itemprop attributes as normalized lowercase keys and their
    corresponding content as values.

    Args:
        doc: The parsed HTML document tree (lxml element).

    Returns:
        dict[str, str]: A dictionary mapping normalized meta property/name/itemprop keys
        to their content values.

    Examples:
        # Extracts OpenGraph and standard meta tags into a lookup dictionary:
        metas = metaTags(parsed_doc)
        description = metas.get("og:description") or metas.get("description")
    """
    metas = {}
    for meta in doc.xpath("//meta[@content]"):
        key = (
            (meta.get("property") or meta.get("name") or meta.get("itemprop") or "")
            .strip()
            .lower()
        )
        if key and key not in metas:
            metas[key] = meta.get("content")
    return metas


def is_price_word(el):
    """Determines whether an HTML element exhibits semantic traits, classes, or
    attributes
    associated with pricing (supporting both English 'price' and Turkish 'fiyat'
    terminology,
    as well as predefined price keyword sets).

    Args:
        el: The HTML element node (e.g., lxml element) to inspect.

    Returns:
        bool: True if the element matches price-related semantic keywords, False
            otherwise.

    Examples:
        # Checks if a price label span contains pricing semantics:
        span_el = parsed_doc.xpath('//span[@class="product-price"]')[0]
        if isPriceWord(span_el):
            print("Element is price-related!")
    """
    if el is None:
        return False

    semantic_tokens = html_operations.extract_semantic(el)
    return any(
        t in string_constants.PRICE_WORDS or "price" in t or "fiyat" in t
        for t in semantic_tokens
    )


def price_words(el):
    """Extracts semantic words and class-name tokens from an HTML element, automatically
    splitting joined compound forms containing 'price' (e.g., 'oldprice' yields both
    'oldprice'
    and 'old', 'pricesale' yields 'sale') for robust semantic classification.

    Args:
        el: The HTML element node (e.g., lxml element) to inspect.

    Returns:
        set[str]: A set of semantic words and split token variations.

    Examples:
        # Extracts split price-related semantic tokens from an element class:
        tokens = price_words(price_element)
    """
    words = html_operations.extract_semantic(el)
    return (
        words
        | {t[:-5] for t in words if t.endswith("price")}
        | {t[5:] for t in words if t.startswith("price")}
    )


def is_old_price(el):
    """Determines whether an element or any of its ancestor nodes (up to 2 levels up)
    represent an old, discounted, or crossed-out price by evaluating HTML strike tags,
    CSS text-decoration styles, and semantic old-price vocabulary sets.

    Args:
        el: The HTML element node (e.g., lxml element) to inspect.

    Returns:
        bool: True if the element or its parent represents an old/slashed price, False
            otherwise.

    Examples:
        # Checks if a price span is wrapped in a deletion tag or has old-price styling:
        if is_old_price(span_element):
            print("This is the previous/original price.")
    """
    node = el
    for _ in range(3):
        if node is None:
            break
        words = price_words(node)
        if (
            node.tag in ("del", "s", "strike")
            or "line-through" in (node.get("style") or "")
            or {"line", "through"} <= words
            or words & string_constants.STRONG_OLD_WORDS
            or (words & string_constants.WEAK_OLD_WORDS and is_price_word(node))
        ):
            return True
        node = node.getparent()
    return False


def price_candidates(root, start=None, accept=None, stop_after=None):
    """Scans and extracts price candidates from an HTML document tree in page order,
    identifying short text nodes matching currency patterns or pricing semantics while
    filtering out long text blocks, non-price numbers, and crossed-out old prices.

    Args:
        root: The root HTML element tree (e.g., lxml element).
        start (optional): An element node to begin scanning from. Defaults to None.
        accept (callable, optional): A filter function taking an element and returning a
            boolean for acceptance. Defaults to None.
        stop_after (int, optional): Number of valid current prices to process after the
            first non-crossed-out price before halting. Defaults to None.

    Returns:
        list[tuple[etree.Element, str]]: A list of tuples containing the price element
        and its formatted price string.

    Examples:
        # Extracts price candidates from an HTML document starting from a product
        container:
        prices = price_candidates(parsed_doc, start=product_element, stop_after=3)
        for el, price_text in prices:
            print(price_text)
    """
    found, checked, own_texts, since = {}, {}, {}, None
    for text, el in product_page.page_texts(root, start):
        if not any(ch.isdigit() for ch in text) or (
            len(text) > 120 and len(text.strip()) > 60
        ):
            continue  # A long text is never (part of) a price

        # Inspect the text's element and up to 2 parents (handling prices split across
        # <span>s)
        for _ in range(3):
            if (
                el is None
                or not isinstance(el.tag, str)
                or el.tag in string_constants.SKIP_TAGS
                or el.tag in string_constants.BIG_TAGS
                or len(el) > 8
            ):
                break
            if el not in checked:
                value = string_operations.text_of(el)
                checked[el] = len(value) > 60
                parent = el.getparent()

                if (
                    not checked[el]
                    and "%" not in value
                    and (
                        regex_constants.CURRENCY_RE.search(value)
                        or is_price_word(el)
                        or is_price_word(parent)
                    )
                ):
                    numbers = string_operations.extract_numbers_from_text(value)
                    if len(numbers) == 1 and numbers[0] > 0:
                        if (
                            parent is not None and parent not in own_texts
                        ):  # Cache texts written directly in the parent
                            own_texts[parent] = " ".join(
                                t for t in [parent.text] + [c.tail for c in parent] if t
                            )
                        if not regex_constants.NOT_PRICE_RE.search(
                            value
                            + " "
                            + (own_texts[parent] if parent is not None else "")
                        ):
                            ok = accept is None or bool(accept(el))
                            found[el] = (value, numbers[0], ok)
                            if since is not None:
                                since += 1
                            elif ok and not is_old_price(el):
                                # First current price: from here on, count subsequent
                                # prices
                                since = 0

            if checked[el]:
                break
            el = el.getparent()

        if stop_after and since is not None and since > stop_after:
            break

    # Resolve duplicate or nested price elements (e.g., handling split currency symbols
    # or side-by-side prices)
    drop = set()
    for el in found:
        for ancestor in list(el.iterancestors())[:3]:
            if ancestor not in found:
                continue
            (outer, outer_number, _), (inner, inner_number, _) = (
                found[ancestor],
                found[el],
            )
            if inner in outer:
                extra = regex_constants.CURRENCY_RE.sub(
                    "", outer.replace(inner, " ", 1)
                )
                if any(ch.isalpha() for ch in extra) and (
                    regex_constants.CURRENCY_RE.search(inner) or HOLDS_NAME(ancestor)
                ):
                    drop.add(ancestor)
                elif (
                    any(ch.isdigit() for ch in extra)
                    and regex_constants.CURRENCY_RE.search(inner)
                    and int(outer_number) != int(inner_number)
                ):  # A whole price next to other digits
                    drop.add(ancestor)
                else:
                    drop.add(el)
            elif outer_number == inner_number:
                drop.add(el)

    return [
        (el, value)
        for el, (value, number, ok) in found.items()
        if ok and el not in drop
    ]


HOLDS_NAME = etree.XPath(
    "boolean(.//a[normalize-space()] | .//h1 | .//h2 | .//h3 | .//h4 | .//h5 | .//h6)"
)


def visible_text(el):
    """Extracts and cleans all visible text visible to a visitor within an HTML
    element, automatically stripping out hidden elements and invisible tags like
    scripts and stylesheets.

    Args:
        el: The HTML element node (e.g., lxml element).

    Returns:
        str: The cleaned visible text string.

    Examples:
        # Extracts visible text from a product description container:
        text = visibleText(description_element)
    """
    out = []

    def walk(node):
        if node.text:
            out.append(node.text)
        for child in node:
            if (
                isinstance(child.tag, str)
                and child.tag not in string_constants.INVISIBLE_TAGS
                and not html_operations.is_hidden(child)
            ):
                walk(child)
            if child.tail:
                out.append(child.tail)

    walk(el)
    return string_operations.clean(" ".join(out)) or ""


def review_body(item):
    """Extracts the primary review body opinion text from an individual review card
    container,
    preferring explicitly labeled review body elements or falling back to the longest
    valid opinion text.

    Args:
        item: The HTML review card element node (e.g., lxml element).

    Returns:
        str | None: The extracted review body text, or None if no valid review opinion
        is found.

    Examples:
        # Extracts review body text from a single review card:
        review_text = reviewBody(review_card_element)
    """
    candidates = []
    for el in item.iterdescendants():
        if not isinstance(el.tag, str) or el.tag in string_constants.REVIEW_SKIP_TAGS:
            continue
        names = string_operations.name_words(el)
        itemprop = (el.get("itemprop") or "").lower()
        is_body = any(
            w & string_constants.REVIEW_BODY_WORDS
            and not w & string_constants.REVIEW_PART_WORDS
            for w in names
        )
        if not (is_body or itemprop in ("reviewbody", "description")) or any(
            w & string_constants.REVIEW_PART_WORDS
            and not w & string_constants.REVIEW_BODY_WORDS
            for w in names
        ):
            continue
        if html_operations.is_hidden(el) or any(
            html_operations.is_hidden(a)
            or a.tag in string_constants.REVIEW_SKIP_TAGS
            or any(
                w & string_constants.REVIEW_PART_WORDS
                and not w & string_constants.REVIEW_BODY_WORDS
                for w in string_operations.name_words(a)
            )
            for a in el.iterancestors()
            if a is not item and item in a.iterancestors()
        ):
            continue
        text = visible_text(el)
        if string_operations.is_opinion_text(text):
            score = (
                6 * (itemprop in ("reviewbody", "description"))
                + 3 * is_body
                + 2
                * any(
                    w & string_constants.REVIEW_WORDS
                    and w & string_constants.REVIEW_BODY_WORDS
                    for w in names
                )
            )
            candidates.append((score, el, text))

    inner = {el for _, el, _ in candidates}
    # A wrapper around another text element is not the text itself (e.g., body + its
    # "Read more" button)
    leaves = [
        c for c in candidates if not any(d in inner for d in c[1].iterdescendants())
    ]
    if leaves:
        return max(leaves, key=lambda c: (c[0], len(c[2])))[2]

    # Fallback when nothing is explicitly labeled: find the longest text in the card
    # that is not a title, name, date, or button
    best = ""
    for el in item.iter():
        if (
            not isinstance(el.tag, str)
            or el.tag in string_constants.REVIEW_SKIP_TAGS
            or el.tag in string_constants.INVISIBLE_TAGS
        ):
            continue
        own = (
            string_operations.clean(
                " ".join(t for t in [el.text] + [c.tail for c in el] if t)
            )
            or ""
        )
        if (
            len(own) > len(best)
            and string_operations.is_opinion_text(own)
            and not any(
                html_operations.is_hidden(a)
                or a.tag in string_constants.REVIEW_SKIP_TAGS
                or any(
                    w & string_constants.REVIEW_PART_WORDS
                    for w in string_operations.name_words(a)
                )
                for a in [el]
                + [x for x in el.iterancestors() if item in x.iterancestors()]
            )
        ):
            best = own

    return best or None


def dom_reviews(doc):
    """Extracts all product reviews and user opinions from an HTML document tree using
    DOM review card heuristics, microdata annotations, and semantic attribute analysis,
    while filtering out ads, boilerplate sections, and non-opinion text.

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).

    Returns:
        list[str]: A deduplicated, merged list of clean review opinion text strings.

    Examples:
        # Extracts all product reviews from an HTML review page:
        reviews = dom_reviews(parsed_doc)
        for review in reviews:
            print("-", review)
    """
    body = doc.find("body") if doc.find("body") is not None else doc

    def is_review_card(el):
        """Checks whether an element qualifies as a distinct review card container."""
        itemtype = (el.get("itemtype") or "").lower()
        if (el.get("itemprop") or "").lower() == "review" or itemtype.endswith(
            "/review"
        ):
            return True
        names = string_operations.element_names(el)
        return (
            bool(names)
            and bool(regex_constants.REVIEW_HINT_RE.search(" ".join(names)))
            and any(
                string_operations.name_kind(string_operations.split_name(n)) == "card"
                for n in names
            )
        )

    def bad_place(el):
        """Determines if an element is located within a form, header, footer, nav, or ad
        block."""
        return any(
            a.tag in ("form", "header", "footer", "nav")
            or any(
                w & string_constants.AD_WORDS for w in string_operations.name_words(a)
            )
            for a in [el] + list(el.iterancestors())
        )

    def signature(el):
        """Returns a signature (tag and class set) for identifying repeated review cards
        in lists."""
        return el.tag, frozenset((el.get("class") or "").split())

    # Single efficient pass over the page to locate elements referencing reviews
    hinted = []
    for el in body.iter():
        if (
            isinstance(el.tag, str)
            and el.tag not in string_constants.REVIEW_SKIP_TAGS
            and (
                (el.get("itemprop") or "").lower() in ("review", "reviewbody")
                or (el.get("itemtype") or "").lower().endswith("/review")
                or regex_constants.REVIEW_HINT_RE.search(
                    " ".join(string_operations.element_names(el))
                )
            )
        ):
            hinted.append(el)

    cards = [el for el in hinted if is_review_card(el)]
    card_set = set(cards)
    parent_card = {
        el: next((a for a in el.iterancestors() if a in card_set), None) for el in cards
    }
    sub_cards = {}
    for el, parent in parent_card.items():
        if parent is not None:
            sub_cards.setdefault(parent, []).append(el)

    def reviews_in(card):
        """Recursively extracts individual review items or containers holding multiple
        review cards."""
        repeated = [
            c
            for c in sub_cards.get(card, [])
            if sum(signature(x) == signature(c) for x in sub_cards.get(card, [])) >= 2
        ]
        return [r for c in repeated for r in reviews_in(c)] if repeated else [card]

    items = [
        r
        for el in cards
        if parent_card[el] is None
        for r in reviews_in(el)
        if not bad_place(r)
    ]
    texts = [review_body(item) for item in items]

    # Fallback: capture loose review texts not enclosed in a recognized card (e.g.,
    # itemprop="reviewBody")
    item_set = set(items)
    loose = []
    for el in hinted:
        strong = (el.get("itemprop") or "").lower() == "reviewbody" or any(
            string_operations.name_kind(words) == "body"
            and set(words) & string_constants.REVIEW_WORDS
            and set(words) & string_constants.STRONG_BODY_WORDS
            for words in string_operations.name_tokens(el)
        )
        if (
            strong
            and not any(a in item_set for a in el.iterancestors())
            and el not in item_set
            and not bad_place(el)
            and not any(
                html_operations.is_hidden(a)
                for a in [el] + list(el.iterancestors())[:6]
            )
        ):
            loose.append(el)

    loose_set = set(loose)
    for el in loose:
        if not any(d in loose_set for d in el.iterdescendants()):
            texts.append(visible_text(el))

    return string_operations.merge_reviews(
        [], [t for t in texts if string_operations.is_opinion_text(t)]
    )


def is_counter_text(text):
    """Determines whether a text string represents a rating/review widget count or
    summary (e.g., '2.345 değerlendirme', '(87)', '4,6 out of 5') rather than an actual
    review opinion.

    Args:
        text (str): The text string to evaluate.

    Returns:
        bool: True if the text is a counter or rating widget, False otherwise.

    Examples:
        # Filters out rating counts from review candidates:
        if is_counter_text("(87)"):
            `print(`"Skipping count widget.")
    """
    return len(text) <= 40 and bool(
        regex_constants.COUNT_TEXT_RE.fullmatch(text)
        or (
            re.search(r"\d", text)
            and regex_constants.RATING_TEXT_RE.search(text)
            and len(text.split()) <= 6
        )
    )


def review_page_links(doc, page_url):
    """Extracts and returns a list of absolute URLs pointing to dedicated product review
    sub-pages by scanning anchor tags for review keywords, matching product IDs or
    slugs,
    and filtering out external domains or irrelevant links.

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).
        page_url (str): The absolute URL of the current product page.

    Returns:
        list[str]: A list of cleaned, verified review page URLs.

    Examples:
        # Discovers dedicated review pages for pagination crawling:
        review_links = review_page_links(parsed_doc, "https://store.com/item/123")
    """
    ids = list(url_operations.extract_ids(page_url).values())
    slug = (
        [s for s in urlparse(page_url).path.split("/") if s][-1:]
        if urlparse(page_url).path.strip("/")
        else []
    )
    site, page_key, links = (
        url_operations.get_domain_from_url(page_url),
        url_operations.clean_sort_url(page_url),
        [],
    )
    page_has_word = bool(regex_constants.REVIEW_LINK_RE.search(urlparse(page_url).path))

    for href in doc.xpath("//a/@href"):
        href = href.strip()
        if (
            not href
            or href.startswith(("#", "javascript:", "mailto:"))
            or not (page_has_word or regex_constants.REVIEW_LINK_RE.search(href))
        ):  # Quick skip: no review keywords present
            continue

        url = url_operations.clean_url(urljoin(page_url, href))
        tail = urlparse(url).path + "?" + urlparse(url).query

        if (
            url_operations.get_domain_from_url(url) != site
            or url_operations.clean_sort_url(url) == page_key
            or not regex_constants.REVIEW_LINK_RE.search(tail)
            or regex_constants.NOT_REVIEW_LINK_RE.search(tail)
        ):
            continue

        if (ids and any(i in url for i in ids)) or (
            not ids and slug and len(slug[0]) >= 5 and slug[0] in url
        ):
            if url not in links:
                links.append(url)

    return links


def extract_listing_links(html, page_url, captured=()):
    """Extracts all product listing detail links from a category, search, or catalog
    page.

    Args:
        html (str): The raw HTML content of the listing page.
        page_url (str): The absolute URL of the listing page.
        captured (tuple, optional): Captured network payloads or embedded data items.
            Defaults to ().

    Returns:
        list[str]: A list of absolute product URLs discovered on the listing page.

    Examples:
        # Extracts product links from a search results page:
        links = extract_listing_links(html_content, "https://store.com/search?q=laptop")
    """
    doc = html_operations.parse_html(html)
    return product_page.product_links_from_listing(
        doc,
        page_url,
        json_operations.embedded_json(doc) + [item["data"] for item in captured],
    )


def store_name_of(doc, metas, page_url):
    """Extracts the primary store or brand name from OpenGraph/application meta tags,
    schema.org structured data (WebSite/Organization types), or falls back to
    capitalizing the domain name.

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).
        metas (dict): A dictionary of extracted page meta tags.
        page_url (str): The absolute URL of the page.

    Returns:
        str: The identified store name.

    Examples:
        # Determines the store name for a product page:
        store_name = store_name_of(doc, metas, "https://www.store.com/item/123")
    """
    name = string_operations.clean(
        metas.get("og:site_name")
    ) or string_operations.clean(metas.get("application-name"))
    if not name:
        for block in json_operations.json_ld_blocks(doc):
            for node in (
                (block.get("@graph") or [block])
                if isinstance(block, dict)
                else (block if isinstance(block, list) else [])
            ):
                if (
                    isinstance(node, dict)
                    and product_page.schema_types(node) & string_constants.STORE_TYPES
                    and string_operations.clean(node.get("name"))
                ):
                    return string_operations.clean(node.get("name"))

    if name:
        return name

    label = url_operations.get_domain_from_url(page_url).split(".")[0]
    return label.capitalize() if label else "E-Commerce Store"
