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

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from src.gui.components.sidebar_history_card import SidebarHistoryCard


class SidebarHistoryContainer(QScrollArea):
    """Scrollable list of SidebarHistoryCards, each identified by a key (the
    continuous search id). Emits card_clicked(key) and card_removed(key)."""

    card_clicked = Signal(object)
    card_removed = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)

        self.cards = {}

        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)

        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)

        self.setStyleSheet("""
            QScrollArea {
                background: transparent;
                border: none;
            }
        """)

        # Scrollable content
        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background: transparent;")

        # Vertical card layout
        self.cards_layout = QVBoxLayout(self.content_widget)
        self.cards_layout.setContentsMargins(5, 5, 5, 5)
        self.cards_layout.setSpacing(10)
        self.cards_layout.setAlignment(Qt.AlignTop)

        self.setWidget(self.content_widget)

    def add_card(self, product_name: str, key=None):
        key = product_name if key is None else key
        if key in self.cards:
            return self.cards[key]

        card = SidebarHistoryCard(product_name)

        # Connect the X button to remove this exact card
        card.remove_requested.connect(lambda _name, k=key: self._on_remove(k))
        card.clicked.connect(lambda _name, k=key: self.card_clicked.emit(k))

        self.cards[key] = card
        self.cards_layout.addWidget(card)

        return card

    def card(self, key):
        return self.cards.get(key)

    def remove_card(self, key):
        card = self.cards.pop(key, None)
        if card is not None:
            self.cards_layout.removeWidget(card)
            card.deleteLater()

    def _on_remove(self, key):
        self.remove_card(key)
        self.card_removed.emit(key)
