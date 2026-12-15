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

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.constants import constants
from src.core import settings
from src.database import (
    bookmarks,
    caches,
    continuous_searches,
    database,
    user_settings,
)
from src.gui.components.card import ProductCard
from src.gui.components.emoji_icon import emoji_icon
from src.gui.components.left_sidebar import LeftSidebar
from src.gui.components.loading import SmallLoader
from src.gui.components.right_sidebar import RightSidebar
from src.gui.components.saved_card import SidebarProductCard
from src.gui.components.scroll import ScrollContainer
from src.gui.components.search_bar import SearchBar
from src.gui.components.settings_dialog import SettingsDialog
from src.gui.core import gui_scrape_worker
from src.services import app_services


class Window(QMainWindow):
    """Main ShopWise window: search bar, color-legend box, loading hint and the
    scrollable product-card grid; launches a background ScrapeWorker per search and
    renders the results as cards."""

    def __init__(self):
        super().__init__()
        self.worker = None
        self._saved_cards: dict[str, SidebarProductCard] = {}

        self.setWindowTitle("ShopWise")
        self.setWindowIcon(emoji_icon("🛒"))
        self.resize(850, 650)
        self.setMinimumSize(345, 560)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        root_layout = QHBoxLayout(central_widget)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)
        self.left_sidebar = LeftSidebar()
        root_layout.addWidget(self.left_sidebar)

        main_content_widget = QWidget()
        self.layout = QVBoxLayout(main_content_widget)
        self.layout.setContentsMargins(20, 20, 30, 20)
        self.layout.setSpacing(12)

        self.logo_space = QWidget()
        self.logo_space.setFixedHeight(30)
        self.layout.addWidget(self.logo_space)

        search_row = QHBoxLayout()
        search_row.setContentsMargins(0, 0, 0, 0)
        search_row.setSpacing(10)

        suggestions = ["Samsung Galaxy S25 256GB", "Apple iPhone 16", "Google Pixel 9"]
        self.search_bar = SearchBar(suggestions=suggestions)
        self.search_bar.setMaximumWidth(700)

        self.loader = SmallLoader(size=24)

        search_row.addStretch()
        search_row.addWidget(self.search_bar)
        search_row.addWidget(self.loader)
        search_row.addStretch()

        self.layout.addLayout(search_row)
        self.search_bar.search_submitted.connect(self.on_search)

        # Color legend box - sits under the search bar, above the results,
        # and never overlaps the loading hint (which appears below it).
        # The text comes from the same constants the CLI legend uses.
        legend_box = QFrame()
        legend_box.setObjectName("LegendBox")
        legend_box.setStyleSheet("""
            QFrame#LegendBox {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 10px;
            }
        """)
        legend_grid = QGridLayout(legend_box)
        legend_grid.setContentsMargins(14, 10, 14, 10)
        legend_grid.setHorizontalSpacing(14)
        legend_grid.setVerticalSpacing(6)
        legend_grid.setColumnStretch(0, 1)
        legend_grid.setColumnStretch(1, 1)

        for index, (title, rich_color, html_color, description) in enumerate(
            constants.LEGEND_ITEMS
        ):
            row, column = divmod(index, 2)

            item_widget = QWidget()
            item_layout = QHBoxLayout(item_widget)
            item_layout.setContentsMargins(0, 0, 0, 0)
            item_layout.setSpacing(6)

            dot_label = QLabel("●")
            dot_label.setFixedWidth(14)
            dot_label.setStyleSheet(
                f"color: {html_color}; font-size: 12px; background: transparent;"
            )

            text_label = QLabel(f"<b>{title}</b> — {description}")
            text_label.setTextFormat(Qt.RichText)
            text_label.setWordWrap(True)
            text_label.setToolTip(description)
            text_label.setStyleSheet(
                "color: #cbd5e1; font-size: 10px; background: transparent;"
            )

            item_layout.addWidget(dot_label, 0, Qt.AlignTop)
            item_layout.addWidget(text_label, 1)
            legend_grid.addWidget(item_widget, row, column)

        self.layout.addWidget(legend_box)

        # No-results message - sits right under the color legend and shows
        # in yellow when a search ends with zero products.
        self.no_results_label = QLabel("No products was found")
        self.no_results_label.setAlignment(Qt.AlignCenter)
        self.no_results_label.setStyleSheet("""
            QLabel {
                color: #ca8a04;
                font-size: 14px;
                font-weight: 600;
                letter-spacing: 0.3px;
                background: transparent;
                padding-top: 2px;
            }
        """)

        self.no_results_label.hide()
        self.layout.addWidget(self.no_results_label)

        self.loading_hint = QLabel(
            "Scraping the network, hold on this might take about 30 seconds..."
        )
        self.loading_hint.setAlignment(Qt.AlignCenter)
        self.loading_hint.setStyleSheet("""
            QLabel {
                color: #94a3b8;
                font-size: 13px;
                font-weight: 500;
                letter-spacing: 0.3px;
                background: transparent;
                padding-top: 2px;
            }
        """)

        self.loading_hint.hide()
        self.layout.addWidget(self.loading_hint)

        self.scroll_container = ScrollContainer()
        self.layout.addWidget(self.scroll_container)

        root_layout.addWidget(main_content_widget, stretch=1)

        self.right_sidebar = RightSidebar()
        self._init_saved_cards_area()
        root_layout.addWidget(self.right_sidebar)

        self._init_persistence()

    # ================================================================ persistence
    def _init_persistence(self):
        """Loads the bookmarks and continuous searches saved in the database, makes
        sure the background service is running and starts the periodic refresh."""
        self.displayed_query = None  # query whose results are displayed
        self.displayed_updated_at = None  # cache timestamp of those results
        self.result_cards = {}  # product key -> ProductCard of the displayed results
        self.pending_query = None  # query being scraped by the worker

        self.search_bar.continuous_search_requested.connect(
            self.on_continuous_search_requested
        )
        self.left_sidebar.history.card_clicked.connect(
            self.on_continuous_search_clicked
        )
        self.left_sidebar.history.card_removed.connect(
            self.on_continuous_search_removed
        )
        self.left_sidebar.settings_requested.connect(self.open_settings)

        app_services.on_app_start()

        for product in bookmarks.list_bookmarks():
            self._add_saved_card_widget(product["productKey"], product)

        searches = continuous_searches.list_continuous_searches()
        for search in searches:
            self.left_sidebar.history.add_card(search["query"], key=search["id"])
        self.left_sidebar.refresh_title()
        self.refresh_from_database()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(settings.GUI_REFRESH_INTERVAL * 1000)
        self.refresh_timer.timeout.connect(self.refresh_from_database)
        self.refresh_timer.start()

    def refresh_from_database(self):
        """Picks up what the background service did while the GUI is open: marks the
        continuous searches that found something new and re-displays the results the
        user is looking at when their cache was refreshed."""
        for search_id, card in list(self.left_sidebar.history.cards.items()):
            unseen = continuous_searches.unseen_notifications(search_id)
            card.set_alert(unseen[-1]["message"] if unseen else None)

        if self.displayed_query and (
            self.worker is None or not self.worker.isRunning()
        ):
            updated_at = caches.last_updated(self.displayed_query)
            if updated_at and updated_at != self.displayed_updated_at:
                products = caches.get_cached_results(self.displayed_query)
                if products:
                    self.display_results(self.displayed_query, products)

    def _update_continuous_button(self):
        query = self.displayed_query
        if not query or not self.result_cards:
            self.search_bar.set_continuous_search_available(False)
        elif continuous_searches.find_continuous_search(query) is not None:
            self.search_bar.set_continuous_search_available(
                False, f"'{query}' is already a continuous search"
            )
        else:
            self.search_bar.set_continuous_search_available(
                True, f"Keep searching '{query}' in the background every hour"
            )

    def on_continuous_search_requested(self):
        if not self.displayed_query or not self.result_cards:
            return
        search = app_services.start_continuous_search(self.displayed_query)
        self.left_sidebar.history.add_card(search["query"], key=search["id"])
        self.left_sidebar.refresh_title()
        self._update_continuous_button()

    def on_continuous_search_clicked(self, search_id):
        search = continuous_searches.get_continuous_search(search_id)
        if search is None:
            return
        continuous_searches.mark_notifications_seen(search_id)
        card = self.left_sidebar.history.card(search_id)
        if card is not None:
            card.set_alert(None)

        self.search_bar.input_field.setText(search["query"])
        products = caches.get_cached_results(search["query"])
        if products:
            self.display_results(search["query"], products)
        else:
            self.on_search(search["query"])

    def on_continuous_search_removed(self, search_id):
        app_services.stop_continuous_search(search_id)
        self.left_sidebar.refresh_title()
        self._update_continuous_button()

    # ================================================================ settings
    def open_settings(self):
        """Opens the Settings panel; Save stores the edits in the database and
        applies them right away, Cancel leaves everything unchanged."""
        dialog = SettingsDialog(settings.current_values(), self)
        if dialog.exec() != QDialog.Accepted:
            return
        old_interval = settings.CONTINUOUS_SEARCH_INTERVAL
        try:
            user_settings.save_settings(dialog.values())
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid setting", str(exc))
            return
        if settings.CONTINUOUS_SEARCH_INTERVAL != old_interval:
            continuous_searches.reschedule(settings.CONTINUOUS_SEARCH_INTERVAL)
        self.refresh_timer.setInterval(settings.GUI_REFRESH_INTERVAL * 1000)

    # ================================================================ bookmarks
    def _init_saved_cards_area(self):
        self.saved_header_label = QLabel("SAVED (0)")
        self.saved_header_label.setStyleSheet("""
            QLabel {
                color: #94a3b8;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1px;
                background: transparent;
            }
        """)
        self.right_sidebar.add_widget(self.saved_header_label)

        self.saved_scroll_area = QScrollArea()
        self.saved_scroll_area.setWidgetResizable(True)
        self.saved_scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.saved_scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollBar:vertical {
                background: transparent;
                width: 6px;
            }
            QScrollBar::handle:vertical {
                background: #334155;
                border-radius: 3px;
                min-height: 20px;
            }
            QScrollBar::handle:vertical:hover {
                background: #38bdf8;
            }
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
                height: 0px;
            }
        """)

        self.saved_cards_widget = QWidget()
        self.saved_cards_widget.setStyleSheet("background: transparent;")
        self.saved_cards_layout = QVBoxLayout(self.saved_cards_widget)
        self.saved_cards_layout.setContentsMargins(0, 0, 2, 0)
        self.saved_cards_layout.setSpacing(8)
        self.saved_cards_layout.addStretch()

        self.saved_scroll_area.setWidget(self.saved_cards_widget)
        self.right_sidebar.add_widget(self.saved_scroll_area)

    def _refresh_saved_counter(self):
        self.saved_header_label.setText(f"SAVED ({len(self._saved_cards)})")

    def add_saved_card(self, product: dict):
        """Bookmarks a product: saves it in the database and adds it to the sidebar."""
        key = bookmarks.add_bookmark(product)
        self._add_saved_card_widget(key, product)

    def _add_saved_card_widget(self, key: str, product: dict):
        if not key or key in self._saved_cards:
            return

        saved_card = SidebarProductCard(
            product.get("storeName", ""),
            product.get("productName", ""),
            product.get("imageURL", ""),
            product.get("price", ""),
            product.get("rating", 0),
            product.get("ratingAmount", "N/A"),
            "view Offer",
            product.get("productURL", ""),
            product.get("color", "white"),
            parent=self.saved_cards_widget,
        )
        saved_card.removed.connect(lambda _url, k=key: self.remove_saved_card(k))

        insert_pos = max(0, self.saved_cards_layout.count() - 1)
        self.saved_cards_layout.insertWidget(insert_pos, saved_card)
        self._saved_cards[key] = saved_card
        self._refresh_saved_counter()

    def remove_saved_card(self, key: str):
        """Removes a bookmark from the database, the sidebar and the result card."""
        bookmarks.remove_bookmark(key)
        result_card = self.result_cards.get(key)
        if result_card is not None:
            result_card.set_bookmarked(False)

        card = self._saved_cards.pop(key, None)
        if card is None:
            return

        card.cancel_image()
        self.saved_cards_layout.removeWidget(card)
        card.setParent(None)
        card.deleteLater()
        self._refresh_saved_counter()

    def on_bookmark_toggled(self, product: dict, bookmarked: bool):
        if bookmarked:
            self.add_saved_card(product)
        else:
            self.remove_saved_card(database.product_key(product))

    # ================================================================ searching
    def on_search(self, query):  # note: plain def, not async
        if self.worker is not None and self.worker.isRunning():
            return  # ignore a second search while one is running
        if not query or not query.strip():
            return

        # Searched before (and still valid): show the cached results instantly.
        cached = caches.get_cached_results(query)
        if cached:
            self.display_results(query, cached)
            return

        self.scroll_container.clear()
        self.result_cards = {}
        self.displayed_query = None
        self.no_results_label.hide()
        self._update_continuous_button()

        self.loader.start()
        self.loading_hint.show()

        self.pending_query = query
        self.worker = gui_scrape_worker.ScrapeWorker(query, self)
        self.worker.finished_ok.connect(self.on_results)
        self.worker.failed.connect(self.on_error)
        self.worker.finished.connect(
            self.stop_loading_ui
        )  # runs on success and failure
        self.worker.start()

    def on_results(self, products, stats):
        if not products:
            self.no_results_label.show()
            return

        caches.save_search_results(self.pending_query, products)
        self.display_results(self.pending_query, products)

    def display_results(self, query, products):
        """Shows result cards, with the bookmarked ones already marked."""
        self.scroll_container.clear()
        self.result_cards = {}
        self.no_results_label.setVisible(not products)

        saved_keys = bookmarks.bookmarked_keys()
        for product in products:
            card = ProductCard(
                product["storeName"],
                product["productName"],
                product["imageURL"],
                product["price"],
                product["rating"],
                product["ratingAmount"],
                "view Offer",
                product["productURL"],
                product["color"],
            )
            key = database.product_key(product)
            card.set_bookmarked(key in saved_keys)
            card.bookmark_toggled.connect(
                lambda state, p=product: self.on_bookmark_toggled(p, state)
            )
            self.result_cards[key] = card
            self.scroll_container.add_item(card)

        self.displayed_query = query
        self.displayed_updated_at = caches.last_updated(query)
        self._update_continuous_button()

    def on_error(self, message):
        print(f"[!] Search failed: {message}")

    def stop_loading_ui(self):
        self.loader.close_loading()
        self.loading_hint.hide()


def start_gui(apply_saved_settings=True):
    """Starts the graphical user interface. The settings saved in the database are
    applied first, unless the caller (the CLI) already applied them."""
    if apply_saved_settings:
        user_settings.apply_saved_settings()
    app = QApplication.instance() or QApplication(sys.argv)
    app.setWindowIcon(emoji_icon("🛒"))
    window = Window()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    start_gui()
