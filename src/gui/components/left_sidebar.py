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
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from src.gui.components.sidebar_history_container import SidebarHistoryContainer


class LeftSidebar(QFrame):
    """Left-side panel: the ShopWise2 name, the list of continuous searches and the
    Settings button. Other components get added with add_widget()."""

    settings_requested = Signal()

    def __init__(self, width: int = 200, parent=None):
        super().__init__(parent)

        self.setObjectName("LeftSidebar")
        self.setFixedWidth(width)
        self.setStyleSheet("""
            QFrame#LeftSidebar {
                background-color: #0f172a;
                border-right: 1px solid #334155;
            }
            QLabel#AppTitle {
                color: #f8fafc;
                font-size: 20px;
                font-weight: 800;
                letter-spacing: 0.5px;
                background: transparent;
            }
            QLabel#LeftSidebarTitle {
                color: #94a3b8;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 1px;
                background: transparent;
            }
            QFrame#LeftSidebarDivider {
                background-color: #334155;
                max-height: 1px;
                min-height: 1px;
            }
            QPushButton#SettingsButton {
                background-color: #1e293b;
                color: #e2e8f0;
                font-size: 13px;
                font-weight: 600;
                border: 1px solid #334155;
                border-radius: 10px;
                padding: 8px;
            }
            QPushButton#SettingsButton:hover {
                background-color: rgba(56, 189, 248, 0.16);
                border: 1px solid #38bdf8;
            }
            QPushButton#SettingsButton:pressed {
                background-color: rgba(2, 132, 199, 0.35);
            }
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(12, 14, 12, 14)
        self.main_layout.setSpacing(10)

        self.app_title_label = QLabel("ShopWise2")
        self.app_title_label.setObjectName("AppTitle")
        self.app_title_label.setAlignment(Qt.AlignCenter)
        self.main_layout.addWidget(self.app_title_label)

        divider = QFrame()
        divider.setObjectName("LeftSidebarDivider")
        self.main_layout.addWidget(divider)

        self.title_label = QLabel("CONTINUES SEARCHES (0)")
        self.title_label.setObjectName("LeftSidebarTitle")
        self.title_label.setWordWrap(True)
        self.main_layout.addWidget(self.title_label)

        self.history = SidebarHistoryContainer()
        self.main_layout.addWidget(self.history, 1)

        self.settings_button = QPushButton("⚙  Settings")
        self.settings_button.setObjectName("SettingsButton")
        self.settings_button.setCursor(QCursor(Qt.PointingHandCursor))
        self.settings_button.clicked.connect(self.settings_requested.emit)
        self.main_layout.addWidget(self.settings_button)

    def refresh_title(self):
        self.title_label.setText(f"CONTINUES SEARCHES ({len(self.history.cards)})")

    def add_widget(self, widget: QWidget):
        """Add a widget (button, label, etc.) to the sidebar, above the Settings
        button."""
        self.main_layout.insertWidget(self.main_layout.count() - 1, widget)
