from PySide6.QtWidgets import QFrame, QVBoxLayout, QWidget


class LeftSidebar(QFrame):
    """Empty left-side panel. Other components get added with add_widget()."""

    def __init__(self, width: int = 200, parent=None):
        super().__init__(parent)

        self.setObjectName("LeftSidebar")
        self.setFixedWidth(width)
        self.setStyleSheet("""
            QFrame#LeftSidebar {
                background-color: #0f172a;
                border-right: 1px solid #334155;
            }
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(12, 14, 12, 14)
        self.main_layout.setSpacing(10)
        self.main_layout.addStretch()

    def add_widget(self, widget: QWidget):
        """Add a widget (button, label, etc.) to the sidebar, top to bottom."""
        self.main_layout.insertWidget(self.main_layout.count() - 1, widget)