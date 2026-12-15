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

from PySide6.QtCore import QThread, Signal  # PyQt: use pyqtSignal instead of Signal

from src.core.data_acquisition.scraping import scraper
from src.core.data_analysis import statistical_analysis


class ScrapeWorker(QThread):
    """Background QThread that runs the scraping pipeline and emits
    finished_ok(products, stats) on success or failed(message) on error, keeping the GUI
    responsive."""

    finished_ok = Signal(list, dict)  # products, stats
    failed = Signal(str)

    def __init__(self, query, parent=None):
        super().__init__(parent)
        self.query = query

    def run(self):
        try:
            products, stats = asyncio.run(scraper.start_scraping(self.query))
            products = statistical_analysis.analyze_results(
                products
            )  # same as the CLI path
            self.finished_ok.emit(products, stats)
        except Exception as exc:
            self.failed.emit(repr(exc))
