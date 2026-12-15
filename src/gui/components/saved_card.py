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

from PySide6.QtCore import (
    QEasingCurve,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QRectF,
    Qt,
    Signal,
)
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtNetwork import QNetworkReply
from PySide6.QtWidgets import (
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QPushButton,
    QStyle,
    QVBoxLayout,
    QWidget,
)

from src.gui.components.card import ProductCard


def _find_filled_bookmark_svg() -> Path | None:
    """Finds the filled bookmark SVG inside src/assets using a portable relative path."""
    project_root = Path(__file__).resolve().parents[3]
    assets_dir = project_root / "src" / "assets"
    if not assets_dir.exists():
        return None

    svg_files = sorted(assets_dir.glob("*bookmark*.svg")) or sorted(assets_dir.glob("*.svg"))
    for path in svg_files:
        upper = path.name.upper()
        if "FILL1" in upper or "FILLED" in upper:
            return path

    return svg_files[0] if svg_files else None


def _build_colored_bookmark_pixmap(
    widget: QWidget,
    color_hex: str,
    size: int = 24,
) -> QPixmap:
    """Creates a clean colored bookmark pixmap without any box/square around it."""
    dpr = 2
    target_px = size * dpr
    svg_path = _find_filled_bookmark_svg()

    if svg_path and svg_path.exists():
        raw_pm = QIcon(str(svg_path)).pixmap(target_px * 2, target_px * 2)
        if not raw_pm.isNull():
            colored_pm = QPixmap(raw_pm.size())
            colored_pm.fill(Qt.GlobalColor.transparent)

            p2 = QPainter(colored_pm)
            p2.setRenderHint(QPainter.RenderHint.Antialiasing)
            p2.drawPixmap(0, 0, raw_pm)
            p2.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
            p2.fillRect(colored_pm.rect(), QColor(color_hex))
            p2.end()

            return colored_pm.scaled(
                target_px,
                target_px,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )

    return widget.style().standardIcon(
        QStyle.StandardPixmap.SP_DialogSaveButton
    ).pixmap(target_px, target_px)


class SavedBookmarkRemoveButton(QPushButton):
    """Borderless bookmark icon button; clicking removes/closes the saved card."""

    def __init__(self, normal_pm: QPixmap, hover_pm: QPixmap, parent=None):
        super().__init__(parent)
        self._normal_pm = normal_pm
        self._hover_pm = hover_pm
        self._hovered = False

        self.setFixedSize(28, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("Remove from saved")
        self.setFlat(True)
        self.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                padding: 0px;
                margin: 0px;
            }
        """)

    def enterEvent(self, event):
        self._hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._hovered = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event):
        pm = self._hover_pm if self._hovered else self._normal_pm
        if pm.isNull():
            return

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)

        draw_w = pm.width() / 2.0
        draw_h = pm.height() / 2.0
        x = (self.width() - draw_w) / 2.0
        y = (self.height() - draw_h) / 2.0

        painter.drawPixmap(QRectF(x, y, draw_w, draw_h), pm, QRectF(pm.rect()))
        painter.end()


class SidebarProductCard(ProductCard):
    """Inherits all data, image loading, badges, and URL actions from ProductCard,
    but displays them in a compact horizontal layout tailored for RightSidebar."""

    removed = Signal(str)  # emits button_url when user removes/closes the saved card

    def __init__(
        self,
        store_name: str,
        product_name: str,
        image_url: str,
        price: str,
        rating: float,
        rating_amount: str = "N/A",
        button_text: str = "View",
        button_url: str = "",
        color: str = "white",
        parent=None,
    ):
        super().__init__(
            store_name=store_name,
            product_name=product_name,
            image_url=image_url,
            price=price,
            rating=rating,
            rating_amount=rating_amount,
            button_text=button_text,
            button_url=button_url,
            color=color,
            parent=parent,
        )
        self._is_removing = False
        self._rebuild_sidebar_view()
        self._setup_animations()

    def _rebuild_sidebar_view(self):
        # 1. Resize card for the narrow sidebar width
        self.setMinimumSize(0, 116)
        self.setMaximumSize(16777215, 132)
        self.setGraphicsEffect(None)  # Qt deletes the inherited glow shadow here
        self.shadow = None

        # Accent border color inherited from self.color_theme
        accent_map = {
            "blue": "#3b82f6",
            "gold": "#eab308",
            "red": "#ef4444",
        }
        accent_border = accent_map.get(self.color_theme, "#334155")

        self.setStyleSheet(f"""
            SidebarProductCard {{
                background-color: rgba(15, 23, 42, 0.9);
                border: 1px solid {accent_border};
                border-radius: 12px;
            }}
            SidebarProductCard:hover {{
                background-color: rgba(30, 41, 59, 0.98);
                border: 1px solid #38bdf8;
            }}
        """)

        # 2. Detach existing widgets from the vertical ProductCard layout
        old_layout = self.layout()
        if old_layout is not None:
            while old_layout.count():
                item = old_layout.takeAt(0)
                if item.layout():
                    while item.layout().count():
                        item.layout().takeAt(0)
            QWidget().setLayout(old_layout)

        # 3. Restyle the inherited widgets for the sidebar view
        self.image_label.setFixedSize(74, 74)
        self.image_label.setStyleSheet("""
            QLabel {
                background-color: #020617;
                border: 1px solid #1e293b;
                border-radius: 9px;
                color: #64748b;
                font-size: 10px;
            }
        """)

        self.store_label.setStyleSheet("""
            QLabel {
                color: #94a3b8;
                font-size: 9px;
                font-weight: 700;
                letter-spacing: 0.6px;
                background: transparent;
            }
        """)

        self.title_label.setFixedHeight(30)
        self.title_label.setStyleSheet("""
            QLabel {
                color: #f8fafc;
                font-size: 11px;
                font-weight: 600;
                background: transparent;
            }
        """)

        self.price_label.setStyleSheet("""
            QLabel {
                color: #38bdf8;
                font-size: 12px;
                font-weight: 800;
                background: transparent;
            }
        """)

        self.rating_label.setStyleSheet("""
            QLabel {
                background-color: rgba(37, 99, 235, 0.25);
                color: #93c5fd;
                border: 1px solid rgba(59, 130, 246, 0.4);
                font-size: 10px;
                font-weight: 700;
                padding: 1px 5px;
                border-radius: 5px;
            }
        """)

        # Compact extra detail: ratings count under price
        self.rating_count_label.show()
        self.rating_count_label.setStyleSheet("""
            QLabel {
                color: #64748b;
                font-size: 9px;
                font-weight: 600;
                background: transparent;
            }
        """)

        self.action_button.setText("Open")
        self.action_button.setFixedSize(46, 22)
        self.action_button.setStyleSheet("""
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                font-size: 10px;
                font-weight: 700;
                border: none;
                border-radius: 6px;
            }
            QPushButton:hover {
                background-color: #38bdf8;
                color: #0f172a;
            }
        """)

        # 4. Build the new horizontal view
        new_layout = QHBoxLayout(self)
        new_layout.setContentsMargins(9, 9, 9, 9)
        new_layout.setSpacing(10)

        # Left: Product Photo
        new_layout.addWidget(self.image_label, 0, Qt.AlignVCenter)

        # Right: Info Column
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 0, 0, 0)
        right_col.setSpacing(2)

        # Top mini-row: Store name + Larger borderless filled bookmark remove/close button
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.addWidget(self.store_label)
        top_row.addStretch()

        normal_pm = _build_colored_bookmark_pixmap(self, color_hex="#38bdf8", size=24)
        hover_pm = _build_colored_bookmark_pixmap(self, color_hex="#f87171", size=24)
        self.remove_btn = SavedBookmarkRemoveButton(normal_pm, hover_pm, self)
        self.remove_btn.clicked.connect(self._request_remove_animated)
        top_row.addWidget(self.remove_btn)
        right_col.addLayout(top_row)

        # Middle: Title
        right_col.addWidget(self.title_label)

        # Price + Rating count detail row
        price_meta_row = QHBoxLayout()
        price_meta_row.setContentsMargins(0, 0, 0, 0)
        price_meta_row.setSpacing(6)
        price_meta_row.addWidget(self.price_label)
        price_meta_row.addWidget(self.rating_count_label)
        price_meta_row.addStretch()
        right_col.addLayout(price_meta_row)

        # Bottom mini-row: Rating + Open button
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 2, 0, 0)
        bottom_row.setSpacing(5)
        bottom_row.addWidget(self.rating_label)
        bottom_row.addStretch()
        bottom_row.addWidget(self.action_button)
        right_col.addLayout(bottom_row)

        new_layout.addLayout(right_col, 1)

    def _setup_animations(self):
        self._opacity = QGraphicsOpacityEffect(self)
        self._opacity.setOpacity(0.0)
        self.setGraphicsEffect(self._opacity)

        self._fade_in_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade_in_anim.setDuration(240)
        self._fade_in_anim.setStartValue(0.0)
        self._fade_in_anim.setEndValue(1.0)
        self._fade_in_anim.setEasingCurve(QEasingCurve.OutCubic)

        self._slide_in_anim = QPropertyAnimation(self, b"pos", self)
        self._slide_in_anim.setDuration(240)
        self._slide_in_anim.setEasingCurve(QEasingCurve.OutCubic)

        self._enter_group = QParallelAnimationGroup(self)
        self._enter_group.addAnimation(self._fade_in_anim)
        self._enter_group.addAnimation(self._slide_in_anim)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._is_removing and self._fade_in_anim.state() != QPropertyAnimation.Running:
            start_pos = self.pos() + QPoint(14, 0)
            self._slide_in_anim.setStartValue(start_pos)
            self._slide_in_anim.setEndValue(self.pos())
            self._enter_group.start()

    def _request_remove_animated(self):
        """Closes/removes the saved card with a smooth fade-out animation."""
        if self._is_removing:
            return
        self._is_removing = True

        self._fade_out_anim = QPropertyAnimation(self._opacity, b"opacity", self)
        self._fade_out_anim.setDuration(180)
        self._fade_out_anim.setStartValue(self._opacity.opacity())
        self._fade_out_anim.setEndValue(0.0)
        self._fade_out_anim.setEasingCurve(QEasingCurve.InCubic)
        self._fade_out_anim.finished.connect(lambda: self.removed.emit(self.button_url))
        self._fade_out_anim.start()

    def _on_image_downloaded(self):
        """Override image scaling so the downloaded photo fits the 74x74 sidebar thumbnail."""
        reply, self.reply = self.reply, None
        if reply is None:
            return

        if reply.error() == QNetworkReply.NetworkError.NoError:
            pixmap = QPixmap()
            if pixmap.loadFromData(reply.readAll()) and not pixmap.isNull():
                self.image_label.setPixmap(
                    pixmap.scaled(68, 68, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                return
        self._show_no_image()