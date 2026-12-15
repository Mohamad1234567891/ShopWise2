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

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QCursor, QDesktopServices
from PySide6.QtWidgets import QPushButton


class Button(QPushButton):
    """Styled 'View Offer' button that opens the product URL in the default browser when
    clicked."""

    def __init__(self, text, url_string):
        QPushButton.__init__(self, text)
        self.url_string = url_string
        self.clicked.connect(self.on_clicked)

        # style using Qt,QCursor
        self.setFixedSize(110, 34)
        self.setCursor(QCursor(Qt.PointingHandCursor))
        self.setStyleSheet("""
                    QPushButton {
                        background-color: #1f3a52;
                        color: #ffffff;
                        font-size: 13px;
                        font-weight: 600;
                        border-radius: 17px;
                        border: none;
                        padding: 4px 10px;
                    }
                    QPushButton:hover {
                        background-color: #2b4f70;
                    }
                    QPushButton:pressed {
                        background-color: #142738;
                    }
                """)

    def on_clicked(self):
        url = QUrl(self.url_string)
        QDesktopServices.openUrl(url)
