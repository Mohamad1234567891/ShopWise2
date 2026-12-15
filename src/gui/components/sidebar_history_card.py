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
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton


class SidebarHistoryCard(QFrame):
    """One continuous search in the left sidebar: click it to show its latest
    results, '×' removes it. A dot marks it when it found something new."""

    remove_requested = Signal(str)
    clicked = Signal(str)

    def __init__(self, product_name: str, parent=None):
        super().__init__(parent)

        self.product_name = product_name
        self.setCursor(Qt.PointingHandCursor)

        self.setObjectName("SidebarHistoryCard")
        self.setMinimumHeight(58)
        self.setMaximumHeight(72)

        # Main layout
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 8, 10, 8)
        layout.setSpacing(8)

        # Product name
        self.name_label = QLabel(product_name)
        self.name_label.setObjectName("ProductName")
        self.name_label.setWordWrap(False)
        self.name_label.setToolTip(product_name)

        layout.addWidget(self.name_label, 1)

        # "New results" dot, shown by set_alert()
        self.alert_label = QLabel("●")
        self.alert_label.setObjectName("AlertDot")
        self.alert_label.hide()
        layout.addWidget(self.alert_label)

        # Remove button
        self.remove_button = QPushButton("×")
        self.remove_button.setObjectName("RemoveButton")
        self.remove_button.setFixedSize(28, 28)
        self.remove_button.setCursor(Qt.PointingHandCursor)
        self.remove_button.setToolTip("Remove product")

        self.remove_button.clicked.connect(
            lambda: self.remove_requested.emit(self.product_name)
        )

        layout.addWidget(self.remove_button)

        # Card styling
        self.setStyleSheet("""
            QFrame#SidebarHistoryCard {
                background-color: #202331;
                border: 1px solid #303447;
                border-radius: 12px;
            }

            QFrame#SidebarHistoryCard:hover {
                background-color: #292d40;
                border: 1px solid #8057d9;
            }

            QLabel#ProductName {
                color: #f1f2f7;
                font-size: 13px;
                font-weight: 600;
                background: transparent;
                border: none;
            }

            QPushButton#RemoveButton {
                background: transparent;
                color: #a5a8b8;
                font-size: 21px;
                font-weight: 400;
                border: none;
                border-radius: 7px;
            }

            QPushButton#RemoveButton:hover {
                background-color: #49303a;
                color: #ff707e;
            }

            QPushButton#RemoveButton:pressed {
                background-color: #63313b;
            }

            QLabel#AlertDot {
                color: #38bdf8;
                font-size: 12px;
                background: transparent;
                border: none;
            }
        """)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.product_name)
        super().mousePressEvent(event)

    def set_alert(self, message: str | None):
        """Shows the dot (with the message as tooltip), or hides it with None."""
        self.alert_label.setVisible(bool(message))
        self.setToolTip(message or "")
        self.name_label.setToolTip(message or self.product_name)
