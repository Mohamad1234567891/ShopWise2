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

Price-based scoring, ranking and color-coding. Builds price clusters and keeps the
dominant subgroup, scores every product with the Wilson lower bound of its rating
divided by its relative price, subtracts a review-sentiment penalty, and assigns each
result the row color used by the CLI and the GUI.
"""

import math
import re
import statistics

from src.core import settings
from src.core.data_analysis import relevance_analysis, sentiment_analysis, translator


def has_valid_price(item):
    price_str = str(item.get("price", "")).strip()
    match = re.search(r"[-+]?\d*\.\d+|\d+", price_str)
    if not match:
        return False  # "N/A", "", None, no digits
    if re.match(r"\D*-\s*\.?\d", price_str):
        return False  # negative price
    return float(match.group()) > 0  # removes 0 / 0.00


# ------------------------------------------------------------------ price clusters
# Accessories and unrelated products usually sit far away from the real
# product's price, so they form their own small clusters. The scoring below
# is anchored to the dominant cluster instead of the whole mixed set.
# The cluster factors live in settings.py and can be overridden from the
# command line (-c / --cluster, --min-factor, --max-factor).

# ------------------------------------------------------------------ value score
# A continuous "best value" score instead of coarse buckets:
#   value = quality / price_ratio
# quality is a Wilson lower bound of the star rating (a 5.0 with 1 review
# never beats a 4.7 with 5000 reviews), price_ratio is the price divided by
# the cheapest price of the main cluster. Unrated products get a quality
# floor so they still rank sensibly (by price) when no store exposes ratings.
QUALITY_FLOOR = 0.5  # value given to products without any rating
REVIEW_PENALTY_FACTOR = 0.05  # subtracted per average review severity (0..3)


def wilson_lower_bound(rating, count):
    """Lower bound of the Wilson score interval for a 0-5 star rating with
    'count' ratings, at 95% confidence. This is the standard way to rank rated
    items: it punishes ratings backed by very few reviews."""
    try:
        rating_val = float(rating)
    except (ValueError, TypeError):
        return 0.0
    if rating_val <= 0:
        return 0.0

    try:
        count_val = int(float(count))
    except (ValueError, TypeError):
        count_val = 0
    if count_val <= 0:
        return 0.0

    p = max(0.0, min(1.0, rating_val / 5.0))
    n = count_val
    z = 1.96  # 95% confidence
    return (
        p + z * z / (2 * n) - z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n)
    ) / (1 + z * z / n)


def price_clusters(prices):
    """Splits sorted prices into clusters separated by large jumps."""
    prices = sorted(prices)
    clusters = [[prices[0]]]
    for price in prices[1:]:
        if price > clusters[-1][-1] * settings.CLUSTER_GAP_FACTOR:
            clusters.append([price])
        else:
            clusters[-1].append(price)
    return clusters


def keep_dominant_subgroup(family_items):
    """Keeps only the family items that share the family's dominant extra word.

    When the query's accessory word matches nothing (English "cover" vs Turkish
    "kılıf"), the best-matching family can mix several accessory types with
    similar prices - covers AND screen protectors. The word that appears in
    more than half of the family's names defines what the user almost
    certainly meant, so items without it are marked with familyMember = False
    and later removed by assign_points. Works in any language, with no word
    lists."""
    names = [
        " ".join(
            relevance_analysis.normalize_runs(
                item.get("productName") or item.get("pageTitle") or ""
            )
        )
        for item, _ in family_items
    ]

    candidates = set()
    for name in names:
        for run in name.split():
            if len(run) >= 2 and not run.isdigit():
                candidates.add(run)

    if not candidates:
        return family_items

    total = len(family_items)
    dominant_tokens = [
        token
        for token in candidates
        if sum(1 for name in names if token in name) > total / 2
    ]
    if not dominant_tokens:
        return family_items

    kept = []
    for index, (item, val) in enumerate(family_items):
        if all(token in names[index] for token in dominant_tokens):
            kept.append((item, val))
        else:
            item["familyMember"] = False  # removed later by assign_points
    return kept


def dominant_price_cluster(parsed_data):
    """Returns the price list of the product family the user searched for.

    Among the clusters that contain the best name-match (the "relevance" key
    set by relevance_analysis.filter_products):
        - clusters clearly cheaper than the priciest best matches are treated as
            accessories of the product and ignored,
        - among the remaining (top price band) clusters, the tightest one wins
            (the same product costs similar money everywhere, while junk is
            scattered), ties broken by the higher price,
        - the family is every best-match offer within a wide band around that
            anchor, so ALL variants of the product (storage sizes, plus/ultra
            models, different sellers) survive together.
    When the query has words that NO product matched, the user is most likely
    looking for a related accessory (whose local name differs from the query's
    word), so the largest family wins instead of the priciest.
    Falls back to the largest cluster (when it is big enough to trust) and
    returns None when prices look uniform or ambiguous."""

    prices = [val for _, val in parsed_data]
    if len(prices) < 2:
        return None

    clusters = price_clusters(prices)
    if len(clusters) < 2:
        return None  # one uniform cluster: nothing to separate

    def cluster_tightness(cluster):
        return min(cluster) / max(cluster) if len(cluster) >= 2 else 0.0

    has_relevance = any("relevance" in item for item, _ in parsed_data)
    if has_relevance:
        best_rel = max(
            (item.get("relevance", 0.6) for item, _ in parsed_data), default=0.6
        )
        candidates = []
        for cluster in clusters:
            cluster_values = set(cluster)
            if any(
                item.get("relevance", 0.6) == best_rel
                for item, val in parsed_data
                if val in cluster_values
            ):
                candidates.append(cluster)

        if candidates:
            # accessories of the product are (much) cheaper than the product itself:
            # the anchor must come from the top price band of the best matches
            multi = [c for c in candidates if len(c) >= 2]
            priciest = (
                max(multi, key=lambda c: statistics.median(c))
                if multi
                else max(candidates, key=lambda c: statistics.median(c))
            )
            priciest_median = statistics.median(priciest)
            top_band = [
                c for c in candidates if statistics.median(c) >= 0.3 * priciest_median
            ]

            # If the query contains words that NO product matched (best_rel < 1),
            # the user is most likely looking for a RELATED item - an accessory
            # like "cover", whose local name (Turkish "kılıf") is different from
            # the query's word. In that case the expensive base product ties with
            # the accessory on relevance, and the accessory family is usually the
            # largest one in the results - so the largest family wins instead of
            # the priciest. Fully matched queries (best_rel == 1) keep the normal
            # top-price-band behavior.
            if best_rel < 1.0:
                top_band = [max(candidates, key=len)]

            anchor = max(
                top_band, key=lambda c: (cluster_tightness(c), statistics.median(c))
            )
            anchor_median = statistics.median(anchor)

            # the family: every best-match offer close to the anchor - this keeps
            # all variants of the product alive while excluding the cheap
            # accessories around it
            family_items = [
                (item, val)
                for item, val in parsed_data
                if item.get("relevance", 0.6) == best_rel
                and anchor_median * 0.3 <= val <= anchor_median * 3.3
            ]

            # When the query had unmatched words, the family can mix several
            # accessory types with similar prices (covers AND screen protectors).
            # The dominant word of the names defines what the user meant.
            if best_rel < 1.0 and len(family_items) >= 3:
                family_items = keep_dominant_subgroup(family_items)

            if family_items:
                return sorted(val for _, val in family_items)
            return None

    # fallback: no relevance stamps -> the largest cluster, when it is big
    # enough to trust
    by_size = max(clusters, key=len)
    if len(by_size) >= 3 and len(by_size) >= 0.4 * len(prices):
        return by_size
    return None


def assign_points(store_list):
    if not store_list:
        return store_list

    # 0. Remove products with no price, 0, negative, or N/A
    store_list = [item for item in store_list if has_valid_price(item)]

    # 1. Parse numerical prices and pair them with original dicts
    parsed_data = []
    for item in store_list:
        price_str = str(item.get("price", "0"))
        match = re.search(r"[-+]?\d*\.\d+|\d+", price_str)
        price_val = float(match.group()) if match else 0.0
        parsed_data.append((item, price_val))

    n = len(parsed_data)
    if n == 0:
        return store_list

    # 2. When one price cluster clearly dominates, it represents the product the
    #    user actually searched for. The value score below is anchored to THAT
    #    cluster, so cheap accessories (or crazy bundles) can no longer shift the
    #    results. Items in far-away clusters are removed entirely, nearby
    #    clusters (other variants, storage sizes...) stay but get a price penalty.
    main_cluster = dominant_price_cluster(parsed_data)

    if main_cluster is not None:
        main_median = statistics.median(main_cluster)
        keep_min, keep_max = (
            main_median * settings.KEEP_MIN_FACTOR,
            main_median * settings.KEEP_MAX_FACTOR,
        )
        parsed_data = [
            (item, val) for item, val in parsed_data if keep_min <= val <= keep_max
        ]

        # When a PERFECT name-match exists (relevance 1.0), anything that matches
        # noticeably worse is a different model (MatePad Pro 12.2, Air, ... for a
        # "matepad 12x" search) - drop it entirely instead of showing it among
        # the results. Searches without a perfect match keep the relaxed behavior.
        best_rel = max(
            (item.get("relevance", 0.6) for item, _ in parsed_data), default=0.6
        )
        if best_rel >= 1.0:
            parsed_data = [
                (item, val)
                for item, val in parsed_data
                if item.get("relevance", 0.6) >= best_rel - 0.2
            ]

        # remove items that did not share the family's dominant word
        # (marked by dominant_price_cluster / keep_dominant_subgroup)
        parsed_data = [
            (item, val) for item, val in parsed_data if item.get("familyMember", True)
        ]
        store_list = [item for item, _ in parsed_data]
        sorted_prices = sorted(main_cluster)
    else:
        sorted_prices = sorted(val for _, val in parsed_data)

    if not sorted_prices:
        return store_list

    main_values = set(main_cluster) if main_cluster is not None else None
    cluster_min = sorted_prices[0]

    # 3. Value score: continuous blend of price position and rating quality.
    #    A higher value score = better deal. The best deal becomes gold, the
    #    cheapest stays blue, and the lowest scores become red.
    for item, price_val in parsed_data:
        # --- Price ratio (1.0 = cheapest in the main cluster) ---
        if main_values is not None and price_val not in main_values:
            price_ratio = (
                2.0  # nearby cluster (another variant): treat as twice the price
            )
        elif cluster_min > 0:
            price_ratio = max(1.0, price_val / cluster_min)
        else:
            price_ratio = 1.0

        # --- Quality: Wilson lower bound of the rating (0..1) ---
        quality_score = wilson_lower_bound(item.get("rating"), item.get("ratingAmount"))
        quality_score = max(quality_score, QUALITY_FLOOR)

        # --- Review sentiment penalty (0 positive .. 3 severely negative) ---
        review_list = item.get("review", item.get("reviews", []))
        review_penalty = 0.0
        if isinstance(review_list, list) and review_list:
            try:
                translated = translator.translate_reviews_to_english(review_list)
                severities = [
                    sentiment_analysis.evaluate_review(text)
                    for text in translated
                    if isinstance(text, str) and text.strip()
                ]
                if severities:
                    review_penalty = REVIEW_PENALTY_FACTOR * (
                        sum(severities) / len(severities)
                    )
            except Exception:
                review_penalty = 0.0

        # --- Total value ---
        value_score = quality_score / price_ratio - review_penalty

        # --- Update 'points' Key ---
        if "points" in item:
            item["points"] += value_score
        else:
            item["points"] = value_score

    return store_list


def analyze_results(store_list):
    store_list = assign_points(store_list)

    if not store_list:
        return []

    # Helper function to extract numerical price
    def get_price_val(item):
        price_str = str(item.get("price", "0"))
        match = re.search(r"[-+]?\d*\.\d+|\d+", price_str)
        return float(match.group()) if match else 0.0

    # Helper function to get points
    def get_points(item):
        return item.get("points", 0)

    items = list(store_list)

    # 1. Find the item with the most points (Gold) and the cheapest (Blue) -
    #    every product is then ordered strictly by its points, so the cheapest
    #    keeps the position its points earned instead of always being second.
    gold_item = max(items, key=get_points)
    cheapest_item = min(items, key=get_price_val)

    # 2. Identify the 5 items with the least points (Red), tracked by id()
    sorted_by_points_asc = sorted(items, key=get_points)
    red_ids = {id(it) for it in sorted_by_points_asc[:5]}

    # 3. Order everything strictly by points, best to worst
    ordered_list = sorted(items, key=get_points, reverse=True)

    # 4. Assign colors (Gold > Blue > Red > White)
    for item in ordered_list:
        if item is gold_item:
            item["color"] = "gold"
        elif item is cheapest_item:
            item["color"] = "blue"
        elif id(item) in red_ids:
            item["color"] = "red"
        else:
            item["color"] = "white"

    return ordered_list
