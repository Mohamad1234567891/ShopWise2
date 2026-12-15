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

Settings part of the database: the values of src/core/settings.py that the user
edited in the Settings panel (GUI) or the settings menu (CLI).

Only edited values are stored; a setting set back to its default value is removed, so
a setting that was never edited (or was restored) always uses the default written in
settings.py. Every entry point (GUI, CLI and background service) calls
apply_saved_settings() at startup.
"""

import json

from src.core import settings
from src.database import database


def load_saved_settings():
    """Returns {name: value} of the edited settings. Unknown or invalid rows (e.g. a
    setting removed from settings.py) are ignored."""
    with database.connect() as conn:
        rows = conn.execute("SELECT name, value FROM settings").fetchall()
    saved = {}
    for row in rows:
        try:
            saved[row["name"]] = settings.validate(
                row["name"], json.loads(row["value"])
            )
        except ValueError:
            continue
    return saved


def apply_saved_settings():
    """Applies the defaults, then the edited values on top of them."""
    settings.restore_defaults()
    saved = load_saved_settings()
    settings.apply_values(saved)
    return saved


def save_settings(values):
    """Validates and saves {name: value}: values equal to the default are deleted,
    the others stored. Applies them to the running program. Raises ValueError (and
    saves nothing) if a value is not valid."""
    validated = {name: settings.validate(name, value) for name, value in values.items()}
    timestamp = database.now()
    with database.connect() as conn:
        for name, value in validated.items():
            if value == settings.DEFAULTS[name] and type(value) is type(
                settings.DEFAULTS[name]
            ):
                conn.execute("DELETE FROM settings WHERE name = ?", (name,))
            else:
                conn.execute(
                    "INSERT INTO settings (name, value, updated_at) VALUES (?, ?, ?) "
                    "ON CONFLICT(name) DO UPDATE SET value = excluded.value, "
                    "updated_at = excluded.updated_at",
                    (name, json.dumps(value), timestamp),
                )
    settings.apply_values(validated)
    return validated


def reset_settings():
    """Forgets every edited setting (back to the defaults of settings.py)."""
    with database.connect() as conn:
        conn.execute("DELETE FROM settings")
    settings.restore_defaults()
