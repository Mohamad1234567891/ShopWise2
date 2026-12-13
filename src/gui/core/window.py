import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from src.constants import constants
from src.gui.components.card import ProductCard
from src.gui.components.emoji_icon import emoji_icon
from src.gui.components.loading import SmallLoader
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

        self.setWindowTitle("ShopWise")
        self.setWindowIcon(emoji_icon("🛒"))
        self.resize(850, 650)
        self.setMinimumSize(345, 560)

        central_widget = QWidget()
        self.setCentralWidget(central_widget)

        self.layout = QVBoxLayout(central_widget)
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
