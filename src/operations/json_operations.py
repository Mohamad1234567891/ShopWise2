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

JSON extraction from store pages. Safely loads JSON that is wrapped in comments or CDATA
or slightly broken (trailing commas, several objects), walks nested structures with a
bounded DFS, and pulls Schema.org JSON-LD blocks, embedded frontend state
(__NEXT_DATA__...) and product links out of them.
"""

import json
import re
from urllib.parse import urljoin

from src.constants import regex_constants, string_constants


def get_json_hierarchy(data, max_nodes=300_000):
    """Iterate through a nested Json (Dictionaries and Lists) using a depth first
    search(DFS) stack. Yields all dictionaries it finds along with its parent

    data: the json structured data we will process
    max_nodes: amount of nodes we are allowed to process, preventing any potential
        crashes

    Yields:
        a pair of node parent as a tuple (node, parent)
        node: the current dictionary being processed
        parent: the dictionary, list, or None that the node was found inside it, a None
            value means that the node is at the root and have no parent


    Examples:
        data = {"name": "Phone", "price": 123, "specs": {"ram": "8GB"}}

        # Step 1: Yields the root dict (no parent)
        # -> ({"name": "Phone", "price": 123, "specs": {"ram": "8GB"}}, None)

        # Step 2: Yields the nested "specs" dict, paired with its parent root dict
        # -> ({"ram": "8GB"}, {"name": "Phone", "price": 123, "specs": {"ram": "8GB"}})
    """

    # (data, parent)
    stack, seen = [(data, None)], 0

    while stack and seen < max_nodes:
        node, parent = stack.pop()
        seen += 1

        if isinstance(node, dict):
            yield node, parent
            stack.extend(
                (v, node)
                for v in reversed(list(node.values()))
                if isinstance(v, (dict, list))
            )

        elif isinstance(node, list):
            stack.extend(
                (v, parent) for v in reversed(node) if isinstance(v, (dict, list))
            )


def load_json(text):
    """json.loads that survives HTML comments, CDATA, trailing commas and several
    objects in one script."""

    if not text:
        return []

    text = re.sub(
        r"^\s*(?:<!--|//\s*<!\[CDATA\[)|(?:-->|//\s*\]\]>)\s*$", "", text.strip()
    ).strip()

    for candidate in (text, re.sub(r",\s*([}\]])", r"\1", text)):
        try:
            return [json.loads(candidate, strict=False)]
        except ValueError:
            pass

    out, decoder, i = [], json.JSONDecoder(strict=False), 0

    while True:
        starts = [p for p in (text.find("{", i), text.find("[", i)) if p != -1]
        if not starts:
            return out
        try:
            obj, i = decoder.raw_decode(text, min(starts))
            out.append(obj)
        except ValueError:
            i = min(starts) + 1


def json_ld_blocks(doc):
    """Extracts and parses all Schema.org JSON-LD script blocks from an HTML
    document tree using case-insensitive XPath queries.

    Args:
        doc: The parsed HTML document tree (lxml element).

    Returns:
        list: A list of parsed JSON-LD data objects (dictionaries or lists) extracted
            from script tags.

    Examples:
        # Extracts JSON-LD blocks from a parsed HTML document:
        ld_blocks = json_ld_blocks(parsed_doc)
    """
    blocks = []
    for script in doc.xpath(
        '//script[contains(translate(@type,"LDJSON","ldjson"),"ld+json")]'
    ):
        blocks.extend(load_json(script.text))
    return blocks


def embedded_json(doc):
    """Extracts and parses embedded JSON data blocks from <script> tags within an HTML
    document (supporting __NEXT_DATA__, application/json mime types, and window initial
    state assignments).

    Args:
        doc: The parsed HTML document tree (e.g., lxml element).

    Returns:
        list: A list of parsed JSON objects/dictionaries extracted from the script tags.

    Examples:
        # Extracts embedded JSON state data from a React/Next.js page:
        json_data_blocks = embedded_json(parsed_doc)
    """
    blocks, decoder = [], json.JSONDecoder(strict=False)
    for script in doc.xpath("//script[not(@src)]"):
        text, kind = script.text or "", (script.get("type") or "").lower()
        if "ld+json" in kind or len(text) < 40 or len(text) > 25_000_000:
            continue
        if "json" in kind:
            blocks.extend(load_json(text))
        elif not kind or "javascript" in kind or kind == "module":
            tries = 0
            for match in regex_constants.ASSIGN_RE.finditer(text):
                start = match.start()
                if (
                    start == 0 or text[start - 1] in "=!<>+-*/%&|^?:"
                ):  # '==', '<=', '+=' are not assignments
                    continue
                name = regex_constants.VARIABLE_BEFORE_RE.search(
                    text, max(0, start - 80), start
                )
                if not name or not regex_constants.STATE_NAME_RE.search(name.group(1)):
                    continue
                tries += 1
                try:
                    blocks.append(decoder.raw_decode(text, match.end() - 1)[0])
                except ValueError:
                    pass
                if tries >= 40:
                    break
    return blocks


def json_product_links(blocks, page_url):
    """Extracts product link URLs from embedded JSON blocks by scanning for objects
    containing product names, price attributes, and valid navigation keys.

    Args:
        blocks (list): A list of parsed JSON data structures (dictionaries or lists).
        page_url (str): The absolute URL of the current page for resolving relative
            links.

    Returns:
        list[str]: A list of absolute resolved product URLs found within the JSON
        blocks.

    Examples:
        # Extracts product links from embedded JSON-LD or state blocks:
        json_links = json_product_links(json_blocks, "https://store.com/shop")
    """
    links = []
    for node, _ in get_json_hierarchy(blocks):
        name = next(
            (
                node[k]
                for k in string_constants.NAME_KEYS
                if isinstance(node.get(k), str) and len(node[k].strip()) >= 3
            ),
            None,
        )
        if not name or not any(
            "price" in str(k).lower() and v not in (None, "", 0)
            for k, v in node.items()
        ):
            continue

        for key in string_constants.URL_KEYS:
            value = node.get(key)
            if isinstance(value, dict):
                value = value.get("href") or value.get("url") or value.get("path")
            if (
                isinstance(value, str)
                and value.strip().startswith(("http", "/"))
                and not re.search(
                    r"\.(?:jpe?g|png|gif|webp|svg|js|css|json)(?:[?#]|$)|/api/", value
                )
            ):
                links.append(urljoin(page_url, value.strip()))
                break

    return links
