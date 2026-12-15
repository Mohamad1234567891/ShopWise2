"""
This file is part of ShopWise2, an open-source multi-region, multi-store
price-comparison and product-search engine.

Copyright (c) 2026 Muhammed Bekiroğlu and the ShopWise2 contributors.

Original ShopWise2 repository: https://github.com/Mohamad1234567891/ShopWise2

Muhammed Bekiroğlu (ShopWise2 team leader and top contributor) YouTube channel:
    https://www.youtube.com/@ALShajaraComputerScienceInstit

Licensed under the Mozilla Public License 2.0 with Additional Attribution
Terms — see the LICENSE file.
"""

import asyncio
import json
import math
from urllib.parse import quote

from src.core import settings
from src.core.data_acquisition.processing_and_extracting import product_page
from src.operations import string_operations


class ProductReviewExtractor:
    """Many stores load reviews with JavaScript from a JSON request. The browser opens
    ONE product,
    we find that request (it contains the product's ID), and every other product reuses
    it directly."""

    def __init__(self):
        self.template = None  # e.g. https://api.store.com/reviews?productId={id}&page=0
        self.id_kind = None  # which product identifier goes into {id}
        self.learning = None  # set while the first product is being rendered
        self.renders = 0
        self.renders_with_reviews = 0

    def learn_patterns(self, captured, ids):
        """This method discovers a store's API patterns and learns them to reuse later
        in other products from the same store instead of
        loading an entire webpages and scraping for data, which this method we save an
        enormous time.

        captured: this parameter contains all the JSON data received from the website
        ids: this parameter contains all the product ids captured(most stores assign
            each product on their store id our program captures it and store it for
            later usage)
        """

        for item in captured:
            # we are trying to read fetched data, and fetched data usually exists in
            # 'GET' HTTP method, so if this current item is not a 'GET' method or it
            # does not contain any reviews, then we skip the current iteration because
            # we are not interested in that data
            if item[
                "method"
            ] != "GET" or not string_operations.get_reviews_from_json_if_any(
                item["data"]
            ):
                continue

            # kind: the kind of id (lasturl or sku)
            for kind, id_value in sorted(
                ids.items(), key=lambda kv: -len(kv[1])
            ):  # loop through the ids sorted from the longest strings to shortest
                for form in (id_value, quote(id_value)):
                    if form in item["url"]:
                        self.template, self.id_kind = (
                            item["url"].replace(form, "{id}"),
                            kind,
                        )
                        return True
        return False

    @staticmethod
    async def get_json(fetcher, url, referer):
        response = await fetcher.fetch_data_through_http_request(
            url, referer=referer, want_json=True, retries=1
        )
        try:
            return json.loads(response["html"]) if response["status"] == 200 else None
        except ValueError:
            return None

    async def fetch(self, fetcher, ids, referer, into):
        """The product's review pages through the learned request (MAX_REVIEW_PAGES
        pages at most).
        Reviews are added to 'into' as they arrive. Returns how many new reviews were
        found."""
        value = ids.get(self.id_kind)
        if not self.template or not value or fetcher.http_requestor is None:
            return 0
        found, limit = [], settings.MAX_REVIEW_PAGES or 200

        def add(data):  # how many new reviews the page brought
            before = len(found)
            texts = (
                string_operations.get_reviews_from_json_if_any(data)
                if data is not None
                else []
            )
            string_operations.merge_reviews(found, texts)
            string_operations.merge_reviews(into, texts)
            return len(found) - before

        url = self.template.replace("{id}", quote(value))
        first = await self.get_json(fetcher, url, referer)
        if not add(first) or limit <= 1:
            return len(found)
        page_size, done = len(found), 1
        items, pages = product_page.announced_totals(first, page_size)
        pages = pages or (math.ceil(items / page_size) if items else None)
        if (
            pages and pages > 1
        ):  # the response says how many pages there are: download them at the same time
            urls = []
            for _ in range(min(pages, limit) - 1):
                url = product_page.next_page(url, page_size)
                if not url:
                    break
                urls.append(url)
            new_per_page = [
                add(data)
                for data in await asyncio.gather(
                    *(self.get_json(fetcher, u, referer) for u in urls)
                )
            ]
            done += len(urls)
            if not urls or min(new_per_page) == 0 or new_per_page[-1] < page_size:
                return len(
                    found
                )  # an empty or a part-filled page: that was the last one
        url = product_page.next_page(
            url, page_size
        )  # then one page after another until a page brings nothing new
        while url and done < limit:
            if not add(await self.get_json(fetcher, url, referer)):
                break
            done += 1
            url = product_page.next_page(url, page_size)
        return len(found)
