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

Region and store discovery. Auto-detects the user's country, translates the query into
the region's language only when the translation keeps every original token (so brand
names survive) and returns the regional store search URLs together with the effective
query.
"""

from urllib.parse import quote

import requests

from src.constants import constants
from src.core import settings
from src.core.data_analysis import relevance_analysis


def auto_detect_country():
    """Automatically detects the user's country code via IP geolocation."""
    try:
        request_headers = {"User-Agent": "Mozilla/5.0"}
        api_response = requests.get(
            "https://ipapi.co/json/", headers=request_headers, timeout=5
        )
        if api_response.status_code == 200:
            response_data = api_response.json()
            return response_data.get("country_code", "US").upper()
    except Exception:
        pass
    return "TR"  # Fallback


# Caches for the translation step, so the models are loaded only once.
installed_languages = None
translators = {}


def preserves_tokens(original, translated):
    """True when the translation kept every token of the original query.

    Argos can mangle brand/model words ('matepad' -> 'eşipad'), and searching
    stores with such a query would give WORSE results. A translation is only
    trusted when every original token survives it."""
    original_runs = relevance_analysis.normalize_runs(original)
    translated_runs = relevance_analysis.normalize_runs(translated)
    return all(run in translated_runs for run in original_runs)


def translate_query(search_query, region_code):
    """Translates the query into the region's local language (best effort).

    Local stores name their products in their own language (Turkish "kılıf"
    for "cover"), so an English query often matches nothing. When the Argos
    model for the region is installed AND the translation keeps every token
    of the original query intact, the translated query is used. Returns the
    original query unchanged otherwise."""
    global installed_languages, translators

    target_lang = constants.REGION_LANGUAGES.get(region_code)
    if not target_lang or target_lang == "en":
        return search_query

    try:
        import argostranslate.translate as argos_translate

        if installed_languages is None:
            installed_languages = {
                lang.code: lang for lang in argos_translate.get_installed_languages()
            }
        if "en" not in installed_languages or target_lang not in installed_languages:
            return search_query

        # never translate a query that is already in the region's language
        try:
            from langdetect import detect

            if detect(search_query) == target_lang:
                return search_query
        except Exception:
            pass

        key = (target_lang,)
        if key not in translators:
            translators[key] = installed_languages["en"].get_translation(
                installed_languages[target_lang]
            )

        translated = translators[key].translate(search_query)
        if (
            translated
            and translated.strip()
            and preserves_tokens(search_query, translated)
        ):
            return translated.strip()
    except Exception:
        pass

    return search_query


def direct_store_url(store_domain, search_query):
    """Builds the store's search-results URL directly from its template.

    Returns None when no template is known for the store (the store is then
    skipped for this search)."""
    template = constants.SEARCH_URL_TEMPLATES.get(store_domain)
    if not template:
        return None
    return template.format(query=quote(search_query))


def get_regional_store_urls(search_query):
    """Detects the user's region and returns a search URL for every store in
    that region, built directly from the templates in Constants - no search
    engine is involved, so all stores are resolved instantly.

    The query is first translated into the region's language (when possible),
    because local stores respond far better to local queries. Returns
    (urls, effective_query), where effective_query is the query actually used -
    it is also the one the relevance filter should compare product names
    against."""
    region_code = auto_detect_country()

    if settings.VERBOSE:
        print(f"[*] Auto-detected Region: {region_code}")

    effective_query = translate_query(search_query, region_code)

    if settings.VERBOSE and effective_query != search_query:
        print(f"[*] Translated the query to the region's language: {effective_query}")

    store_list = constants.STORES_BY_REGION.get(
        region_code, constants.STORES_BY_REGION["TR"]
    )

    urls = []
    for store_domain in store_list:
        store_url = direct_store_url(store_domain, effective_query)
        if store_url:
            urls.append(store_url)

    return urls, effective_query
