import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from src.constants import constants
from src.gui.components.card import ProductCard
from src.gui.components.emoji_icon import emoji_icon
from src.gui.components.loading import SmallLoader
from src.gui.components.left_sidebar import LeftSidebar
from src.gui.components.right_sidebar import RightSidebar
from src.gui.components.saved_card import SidebarProductCard
from src.gui.components.scroll import ScrollContainer
from src.gui.components.search_bar import SearchBar
from src.gui.core import gui_scrape_worker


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
        self._load_sample_saved_cards()  # <-- Example cards to preview right away
        root_layout.addWidget(self.right_sidebar)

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

    def _load_sample_saved_cards(self):
        """Temporary sample cards so you can see the saved card style in the sidebar."""
        sample_products = [
            {
                "storeName": "Amazon",
                "productName": "Samsung Galaxy S25 256GB",
                "imageURL": "",
                "price": "$799",
                "rating": 4.7,
                "ratingAmount": "1,240",
                "productURL": "https://example.com/s25",
                "color": "blue",
            },
            {
                "storeName": "Best Buy",
                "productName": "Apple iPhone 16 128GB",
                "imageURL": "",
                "price": "$729",
                "rating": 4.5,
                "ratingAmount": "890",
                "productURL": "https://example.com/iphone16",
                "color": "gold",
            },
        ]
        for item in sample_products:
            self.add_saved_card(item)

    def _refresh_saved_counter(self):
        self.saved_header_label.setText(f"SAVED ({len(self._saved_cards)})")

    def add_saved_card(self, product: dict):
        key = str(product.get("productURL") or product.get("productName") or "")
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
        saved_card.removed.connect(self.remove_saved_card)

        insert_pos = max(0, self.saved_cards_layout.count() - 1)
        self.saved_cards_layout.insertWidget(insert_pos, saved_card)
        self._saved_cards[key] = saved_card
        self._refresh_saved_counter()

    def remove_saved_card(self, key: str):
        card = self._saved_cards.pop(key, None)
        if card is None:
            return

        card.cancel_image()
        self.saved_cards_layout.removeWidget(card)
        card.setParent(None)
        card.deleteLater()
        self._refresh_saved_counter()

    def on_search(self, query):  # note: plain def, not async
        if self.worker is not None and self.worker.isRunning():
            return  # ignore a second search while one is running

        self.scroll_container.clear()
        self.no_results_label.hide()

        self.loader.start()
        self.loading_hint.show()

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
            self.scroll_container.add_item(card)

    def on_error(self, message):
        print(f"[!] Search failed: {message}")

    def stop_loading_ui(self):
        self.loader.close_loading()
        self.loading_hint.hide()


def start_gui():
    """Starts the graphical user interface"""
    app = QApplication(sys.argv)
    app.setWindowIcon(emoji_icon("🛒"))
    window = Window()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    start_gui()