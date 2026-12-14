
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QScrollArea, QVBoxLayout, QWidget

from src.gui.components.sidebar_history_card import SidebarHistoryCard


class SidebarHistoryContainer(QScrollArea):

    def __init__(self, parent=None):
        super().__init__(parent)

        self.cards = []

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

    def add_card(self, product_name: str):
        card = SidebarHistoryCard(product_name)

        # Connect the X button to remove this exact card
        card.remove_requested.connect(
            lambda _name, current_card=card: self._remove_card(current_card)
        )

        self.cards.append(card)
        self.cards_layout.addWidget(card)

        return card

    def _remove_card(self, card):
        if card in self.cards:
            self.cards.remove(card)
            self.cards_layout.removeWidget(card)
            card.deleteLater()
