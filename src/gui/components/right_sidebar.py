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

from pathlib import Path

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


def _has_bookmark_assets() -> bool:
    """Checks src/assets using a portable relative path so it works on any machine."""
    project_root = Path(__file__).resolve().parents[3]
    assets_dir = project_root / "src" / "assets"
    if not assets_dir.exists():
        return False
    return any(assets_dir.glob("*bookmark*.svg")) or any(assets_dir.glob("*.svg"))


class BookmarkToggleButton(QPushButton):
    """Centered bookmark toggle button: outlined when collapsed, filled when expanded."""

    def __init__(
        self,
        active_color: str = "#38bdf8",
        inactive_color: str = "#e2e8f0",
        parent=None,
    ):
        super().__init__(parent)
        self._active_color = QColor(active_color)
        self._inactive_color = QColor(inactive_color)
        self._is_expanded = True

        self.setFixedSize(36, 36)
        self.setCursor(Qt.PointingHandCursor)
        self.setObjectName("ToggleSidebarBtn")

    def set_expanded_state(self, expanded: bool):
        self._is_expanded = expanded
        self.update()

    def _bookmark_path(self, center_x: float, center_y: float, w: float, h: float) -> QPainterPath:
        left = center_x - w / 2.0
        right = center_x + w / 2.0
        top = center_y - h / 2.0
        bottom = center_y + h / 2.0
        notch_y = bottom - h * 0.24

        path = QPainterPath()
        path.moveTo(left, top)
        path.lineTo(right, top)
        path.lineTo(right, bottom)
        path.lineTo(center_x, notch_y)
        path.lineTo(left, bottom)
        path.closeSubpath()
        return path

    def paintEvent(self, event):
        super().paintEvent(event)

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        cx = self.width() / 2.0
        cy = self.height() / 2.0
        icon_w = 13.0
        icon_h = 17.0
        path = self._bookmark_path(cx, cy, icon_w, icon_h)

        if self._is_expanded:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(self._active_color)
            painter.drawPath(path)
        else:
            pen = QPen(self._inactive_color, 1.8)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(path)

        painter.end()


class RightSidebar(QFrame):
    """Modern tech collapsible right-side panel for ShopWise."""

    toggled = Signal(bool)

    def __init__(
        self,
        title: str = "INSIGHTS",
        expanded_width: int = 290,
        collapsed_width: int = 56,
        parent=None,
    ):
        super().__init__(parent)
        self.expanded_width = expanded_width
        self.collapsed_width = collapsed_width
        self.is_expanded = True
        self.has_assets = _has_bookmark_assets()

        self.setObjectName("RightSidebar")
        self.setMinimumWidth(self.expanded_width)
        self.setMaximumWidth(self.expanded_width)

        self.setStyleSheet("""
            QFrame#RightSidebar {
                background: qlineargradient(
                    x1: 0, y1: 0, x2: 0, y2: 1,
                    stop: 0 #0f172a,
                    stop: 1 #1e293b
                );
                border-left: 1px solid #334155;
            }
            QLabel#SidebarTitle {
                color: #f8fafc;
                font-size: 13px;
                font-weight: 700;
                letter-spacing: 1.5px;
                background: transparent;
            }
            QPushButton#ToggleSidebarBtn {
                background-color: #1e293b;
                border: 1px solid #334155;
                border-radius: 10px;
                padding: 0px;
                margin: 0px;
            }
            QPushButton#ToggleSidebarBtn:hover {
                background-color: rgba(56, 189, 248, 0.16);
                border: 1px solid #38bdf8;
            }
            QPushButton#ToggleSidebarBtn:pressed {
                background-color: rgba(2, 132, 199, 0.35);
            }
            QFrame#SidebarDivider {
                background-color: #334155;
                max-height: 1px;
                min-height: 1px;
            }
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(10, 14, 10, 14)
        self.main_layout.setSpacing(14)

        # Header row: centered bookmark toggle button + title
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(0, 0, 0, 0)
        header_layout.setSpacing(10)

        self.toggle_btn = BookmarkToggleButton(
            active_color="#38bdf8",
            inactive_color="#e2e8f0",
            parent=self,
        )
        self.toggle_btn.setToolTip("Collapse panel")
        self.toggle_btn.clicked.connect(self.toggle)

        self.title_label = QLabel(title)
        self.title_label.setObjectName("SidebarTitle")

        header_layout.addWidget(self.toggle_btn)
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()

        self.main_layout.addLayout(header_layout)

        # Subtle horizontal divider
        self.divider = QFrame()
        self.divider.setObjectName("SidebarDivider")
        self.main_layout.addWidget(self.divider)

        # Content container for future widgets
        self.content_area = QWidget()
        self.content_area.setStyleSheet("background: transparent;")
        self.content_layout = QVBoxLayout(self.content_area)
        self.content_layout.setContentsMargins(0, 0, 0, 0)
        self.content_layout.setSpacing(12)
        self.main_layout.addWidget(self.content_area)

        self.main_layout.addStretch()

        # Smooth open/close width animation
        self.anim = QPropertyAnimation(self, b"maximumWidth")
        self.anim.setDuration(240)
        self.anim.setEasingCurve(QEasingCurve.InOutCubic)
        self.anim.valueChanged.connect(self._sync_min_width)
        self.anim.finished.connect(self._on_anim_finished)

    def _sync_min_width(self, value):
        self.setMinimumWidth(int(value))

    def _on_anim_finished(self):
        if self.is_expanded:
            self.title_label.setVisible(True)
            self.divider.setVisible(True)
            self.content_area.setVisible(True)

    def add_widget(self, widget: QWidget):
        """Add custom cards, filters, or widgets inside the sidebar."""
        self.content_layout.addWidget(widget)

    def toggle(self):
        """Open or close the right sidebar."""
        self.set_expanded(not self.is_expanded)

    def set_expanded(self, expand: bool):
        if self.is_expanded == expand:
            return

        self.is_expanded = expand
        target_width = self.expanded_width if expand else self.collapsed_width

        self.toggle_btn.set_expanded_state(expand)
        self.toggle_btn.setToolTip("Collapse panel" if expand else "Expand panel")
        if not expand:
            self.title_label.setVisible(False)
            self.divider.setVisible(False)
            self.content_area.setVisible(False)

        self.anim.stop()
        self.anim.setStartValue(self.width())
        self.anim.setEndValue(target_width)
        self.anim.start()

        self.toggled.emit(expand)