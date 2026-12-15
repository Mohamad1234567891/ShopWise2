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

Rating normalization. convert_value_to_max_of_5 maps a value ('4.5/5', '50%', 3 out of
10...) onto the standard 0-5 scale used by the scoring system.
"""

from src.operations import string_operations


def convert_value_to_max_of_5(value, str_max_value=None):
    """Converts a value to a scale between 0 and 5 based on the maximum value. if a
    maximum value is not provided and the value was a string it tries to analyze that
    string and infer
       the maximum value from it.

    value: A string, int, or a float value representing the value we want to do the
        operation on.
    str_max_value: An optional string including the maximum scale.


    Examples:
        str_max_value = "100"
        value = 50
        output -> 2.5
        ----------------------
        str_max_value = "10"
        value = 5
        output -> 2.5
        ----------------------
        str_max_value = None
        value = "5/10"
        output -> 2.5
        ----------------------
        str_max_value = None
        value = "50%"
        output -> 2.5
    """

    if value is None or isinstance(value, bool) or value == "":
        return None

    nums = (
        [float(value)]
        if isinstance(value, (int, float))
        else string_operations.extract_numbers_from_text(value)
    )

    if not nums:
        return None

    max_values = (
        string_operations.extract_numbers_from_text(str_max_value)
        if str_max_value not in (None, "")
        else []
    )

    max_value = max_values[0] if max_values else None

    pair = nums[:2]

    if max_value:
        raw_value = min(pair) if len(pair) == 2 and max(pair) == max_value else nums[0]

    elif len(pair) == 2 and max(pair) in (5, 10, 100):
        raw_value, max_value = min(pair), max(pair)

    else:
        raw_value = nums[0]
        max_value = (
            5
            if raw_value <= 5
            else 10
            if raw_value <= 10
            else 100
            if raw_value <= 100
            else None
        )

    if not max_value or raw_value < 0:
        return None

    result = (
        round(raw_value / max_value * 5, 2) if max_value != 5 else round(raw_value, 2)
    )

    return result if result <= 5 else None
