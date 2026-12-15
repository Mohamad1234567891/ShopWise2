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

Browser page actions written in Python with Playwright's Python API: counting the
page elements (to detect when a page stops changing), scrolling step by step to
trigger lazy-loaded content, clicking the reviews tab and clicking "more reviews"
buttons. The review and "more" words are matched in every supported language.
"""

import asyncio
import math
import re

# Elements a user can click to open a tab or load more content.
CLICKABLE_SELECTOR = (
    'button, [role="tab"], [role="button"], a[href^="#"], a[href^="javascript"], '
    "summary"
)

REVIEW_WORDS_RE = re.compile(
    r"review|rezension|bewertung|avis|opini|reseñ|resen|recensi|yorum|değerlendirme|"
    r"degerlendirme|comment|valoraci|avalia|beoordeling|recensie|opinie|отзыв|"
    r"レビュー|口コミ|评价|评论|리뷰|후기|مراجع|تقييم",
    re.IGNORECASE,
)
MORE_WORDS_RE = re.compile(
    r"more|fazla|daha|mehr|weitere|plus|más|mas|altri|mais|meer|więcej|еще|ещё|"
    r"もっと|更多|더보기|المزيد|all|tüm|alle|tous|todas|tutte",
    re.IGNORECASE,
)
# Buttons that open a form or a login instead of showing reviews.
NOT_OPENER_RE = re.compile(
    r"write|yaz|schreib|écri|escrib|scriv|ekle|add|submit|gönder|post|login|giriş",
    re.IGNORECASE,
)

# The nearest element (itself or an ancestor) whose class or id mentions reviews
# (case-insensitive: XPath 1.0 has no lower-case(), so translate() is used).
_LOWER = "translate({}, 'ABCDEFGHIJKLMNOPQRSTUVWXYZ', 'abcdefghijklmnopqrstuvwxyz')"
_REVIEW_CONTAINER_XPATH = (
    "xpath=ancestor-or-self::*["
    f"contains({_LOWER.format('@class')}, 'review') or "
    f"contains({_LOWER.format('@id')}, 'review') or "
    f"contains({_LOWER.format('@class')}, 'comment') or "
    f"contains({_LOWER.format('@class')}, 'yorum')][1]"
)

MAX_CANDIDATES = 40  # elements inspected per click attempt
CLICK_TIMEOUT_MS = 3000


async def count_elements(page):
    """Number of elements on the page; it keeps changing while the page loads."""
    return await page.locator("*").count()


async def scroll_through(page):
    """Scrolls down step by step so lazy-loaded products and reviews appear, and ends
    at the bottom of the page."""
    viewport_height = (page.viewport_size or {}).get("height") or 900
    body = await page.locator("body").bounding_box()
    page_height = body["height"] if body else viewport_height
    steps = min(8, max(2, math.ceil(page_height / viewport_height)))
    step = max(viewport_height, page_height / steps)
    for _ in range(steps):
        await page.mouse.wheel(0, step)
        await asyncio.sleep(0.15)
    await scroll_to_bottom(page)


async def scroll_to_bottom(page):
    body = await page.locator("body").bounding_box()
    await page.mouse.wheel(0, (body["height"] if body else 10000) + 1000)


async def _visible_short_text(element):
    """The element's text if it is visible and short (a button label), else None."""
    if not await element.is_visible():
        return None
    text = (await element.inner_text()).strip()
    return text if 0 < len(text) < 60 else None


async def _is_already_open(element):
    if await element.get_attribute("aria-selected") == "true":
        return True
    if await element.get_attribute("aria-expanded") == "true":
        return True
    # An opened <details><summary> section.
    return (
        await element.locator("xpath=self::summary[parent::details[@open]]").count() > 0
    )


async def click_review_tab(page):
    """Clicks the "Reviews" tab. Returns True if it clicked; a tab that is already
    open is left alone."""
    candidates = page.locator(CLICKABLE_SELECTOR).filter(has_text=REVIEW_WORDS_RE)
    for index in range(min(await candidates.count(), MAX_CANDIDATES)):
        element = candidates.nth(index)
        text = await _visible_short_text(element)
        if text is None or MORE_WORDS_RE.search(text) or NOT_OPENER_RE.search(text):
            continue
        if await _is_already_open(element):
            return False
        await element.click(timeout=CLICK_TIMEOUT_MS)
        return True
    return False


async def click_more_reviews(page):
    """Clicks one "more reviews" button. Returns the number of page elements before
    the click (to check that the click loaded something), or -1 if there is no such
    button."""
    candidates = page.locator(CLICKABLE_SELECTOR).filter(has_text=MORE_WORDS_RE)
    for index in range(min(await candidates.count(), MAX_CANDIDATES)):
        element = candidates.nth(index)
        text = await _visible_short_text(element)
        if text is None or NOT_OPENER_RE.search(text):
            continue
        about_reviews = REVIEW_WORDS_RE.search(text)
        if not about_reviews:
            container = element.locator(_REVIEW_CONTAINER_XPATH)
            if await container.count():
                class_name = await container.first.get_attribute("class") or ""
                about_reviews = REVIEW_WORDS_RE.search(class_name)
        if not about_reviews:
            continue
        before = await count_elements(page)
        await element.click(timeout=CLICK_TIMEOUT_MS)
        return before
    return -1
