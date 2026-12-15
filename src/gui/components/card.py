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

import webbrowser
from pathlib import Path

from PySide6.QtCore import (
    QByteArray,
    QEasingCurve,
    QEvent,
    QParallelAnimationGroup,
    QPoint,
    QPropertyAnimation,
    QSequentialAnimationGroup,
    QSize,
    Qt,
    QUrl,
    Signal,
)
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from src.operations import string_operations


class ProductCard(QFrame):
    """Product card for the results grid: store, image, title, price, rating, review
    count, warning badges and a 'View Offer' button, themed with the color assigned by
    the scoring legend."""

    # Emitted when the user clicks the bookmark button: True = bookmarked.
    bookmark_toggled = Signal(bool)

    # One network manager shared by all cards (instead of one per card)
    _network_manager = None

    @classmethod
    def _get_manager(cls):
        if cls._network_manager is None:
            cls._network_manager = QNetworkAccessManager(QApplication.instance())
            cls._network_manager.setRedirectPolicy(
                QNetworkRequest.RedirectPolicy.NoLessSafeRedirectPolicy
            )
        return cls._network_manager

    @staticmethod
    def create_bookmark_icon(svg_path, color):
        svg_data = Path(svg_path).read_text(encoding="utf-8")
        svg_data = svg_data.replace("#e3e3e3", color)

        renderer = QSvgRenderer(QByteArray(svg_data.encode("utf-8")))

        pixmap = QPixmap(48, 48)
        pixmap.fill(Qt.transparent)

        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()

        return QIcon(pixmap)

    def __init__(
        self,
        store_name: str,
        product_name: str,
        image_url: str,
        price: str,
        rating: float,
        rating_amount: str = "N/A",
        button_text: str = "View Offer",
        button_url: str = "",
        color: str = "white",
        parent=None,
    ):
        super().__init__(parent)
        self.button_url = button_url
        self.color_theme = str(color or "white").lower()
        self.reply = None
        self.setFixedSize(280, 450)

        # Base card styling & glow colors based on theme
        if self.color_theme == "blue":
            self.setStyleSheet("""
                ProductCard {
                    background-color: #bfdbfe;
                    border: 2px solid #3b82f6;
                    border-radius: 18px;
                }
            """)
            self.title_color = "#1e293b"
            self.store_color = "#475569"
            self.price_color = "#0f172a"
            self.base_glow_color = QColor(59, 130, 246, 60)
            self.hover_glow_color = QColor(59, 130, 246, 170)
        elif self.color_theme == "gold":
            self.setStyleSheet("""
                ProductCard {
                    background-color: #fef9c3;
                    border: 2px solid #eab308;
                    border-radius: 18px;
                }
            """)
            self.title_color = "#713f12"
            self.store_color = "#854d0e"
            self.price_color = "#713f12"
            self.base_glow_color = QColor(234, 179, 8, 60)
            self.hover_glow_color = QColor(234, 179, 8, 170)
        elif self.color_theme == "red":
            self.setStyleSheet("""
                ProductCard {
                    background-color: #fee2e2;
                    border: 2px solid #ef4444;
                    border-radius: 18px;
                }
            """)
            self.title_color = "#7f1d1d"
            self.store_color = "#991b1b"
            self.price_color = "#7f1d1d"
            self.base_glow_color = QColor(239, 68, 68, 60)
            self.hover_glow_color = QColor(239, 68, 68, 170)
        else:
            self.setStyleSheet("""
                ProductCard {
                    background-color: #ffffff;
                    border: 1px solid #e2e8f0;
                    border-radius: 18px;
                }
            """)
            self.title_color = "#0f172a"
            self.store_color = "#64748b"
            self.price_color = "#0f172a"
            self.base_glow_color = QColor(255, 255, 255, 25)
            self.hover_glow_color = QColor(255, 255, 255, 140)

        # Ambient Glow Effect
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(15)
        self.shadow.setXOffset(0)
        self.shadow.setYOffset(0)
        self.shadow.setColor(self.base_glow_color)
        self.setGraphicsEffect(self.shadow)

        # Layout
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(14, 14, 14, 14)
        self.main_layout.setSpacing(8)

        # Product Image Container
        self.image_label = QLabel()
        self.image_label.setFixedHeight(150)
        self.image_label.setAlignment(Qt.AlignCenter)
        self.image_label.setStyleSheet("""
            QLabel {
                background-color: #0f172a;
                border-radius: 12px;
            }
        """)
        self.main_layout.addWidget(self.image_label)

        self._load_image(str(image_url or ""))

        # Store Name
        self.store_label = QLabel(str(store_name or "").upper())
        self.store_label.setStyleSheet(f"""
            QLabel {{
                color: {self.store_color};
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.5px;
                background: transparent;
            }}
        """)
        self.main_layout.addWidget(self.store_label)

        # Product Title
        self.title_label = QLabel(str(product_name or ""))
        self.title_label.setWordWrap(True)
        self.title_label.setFixedHeight(36)
        self.title_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.title_label.setStyleSheet(f"""
            QLabel {{
                color: {self.title_color};
                font-size: 13px;
                font-weight: 700;
                line-height: 1.2;
                background: transparent;
            }}
        """)
        self.main_layout.addWidget(self.title_label)

        # Bookmark button
        self.bookmark_btn = QPushButton()
        self.bookmark_btn.setFixedSize(32, 32)
        self.bookmark_btn.setCursor(Qt.PointingHandCursor)

        assets_path = Path(__file__).resolve().parents[2] / "assets"

        empty_svg = assets_path / "bookmark_24dp_E3E3E3_FILL0_wght400_GRAD0_opsz24.svg"
        filled_svg = assets_path / "bookmark_24dp_E3E3E3_FILL1_wght400_GRAD0_opsz24.svg"

        self.bookmark_empty_icon = self.create_bookmark_icon(empty_svg, "#000000")
        self.bookmark_empty_hover_icon = self.create_bookmark_icon(empty_svg, "#60A5FA")

        self.bookmark_filled_icon = self.create_bookmark_icon(filled_svg, "#2563EB")
        self.bookmark_filled_hover_icon = self.create_bookmark_icon(filled_svg, "#EF4444")

        self.bookmark_btn.setIcon(self.bookmark_empty_icon)
        self.is_bookmarked = False
        self.bookmark_btn.installEventFilter(self)
        self.bookmark_hovered = False
        self.bookmark_btn.setIconSize(QSize(24, 24))

        self.bookmark_btn.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
            }
            QPushButton:hover {
                background-color: rgba(37, 99, 235, 0.10);
                border-radius: 8px;
            }
        """)

        self.main_layout.addWidget(
            self.bookmark_btn, alignment=Qt.AlignRight
        )

        if self.__class__.__name__ == "SidebarProductCard":
            self.bookmark_btn.hide()

        self.bookmark_btn.clicked.connect(self.bookmark_click)

        # Rating Count (right under the product name)
        self.rating_count_label = QLabel(ProductCard.format_rating_count(rating_amount))
        self.rating_count_label.setStyleSheet(f"""
            QLabel {{
                color: {self.store_color};
                font-size: 10px;
                font-weight: 600;
                background: transparent;
            }}
        """)
        self.main_layout.addWidget(self.rating_count_label)

        # Warnings / Badges Layout (Stacked Vertically)
        self.tags_layout = QVBoxLayout()
        self.tags_layout.setContentsMargins(0, 2, 0, 2)
        self.tags_layout.setSpacing(4)
        self.tags_layout.setAlignment(Qt.AlignLeft)
        self.main_layout.addLayout(self.tags_layout)

        self.main_layout.addStretch()

        # Bottom Row: Price, Rating, Action Button
        bottom_row = QHBoxLayout()
        bottom_row.setContentsMargins(0, 0, 0, 0)
        bottom_row.setSpacing(8)

        self.price_label = QLabel(str(price) if price not in (None, "") else "-")
        self.price_label.setStyleSheet(f"""
            QLabel {{
                color: {self.price_color};
                font-size: 14px;
                font-weight: 800;
                background: transparent;
            }}
        """)
        bottom_row.addWidget(self.price_label)

        rating_value = string_operations.to_float(rating)
        self.rating_label = QLabel(
            f"★ {rating_value:.1f}" if rating_value is not None else "★ N/A"
        )
        self.rating_label.setStyleSheet("""
            QLabel {
                background-color: #2563eb;
                color: #ffffff;
                font-size: 11px;
                font-weight: 700;
                padding: 3px 6px;
                border-radius: 6px;
            }
        """)
        bottom_row.addWidget(self.rating_label)

        bottom_row.addStretch()

        self.action_button = QPushButton(button_text)
        self.action_button.setFixedHeight(32)
        self.action_button.setCursor(Qt.PointingHandCursor)
        self.action_button.setStyleSheet("""
            QPushButton {
                background-color: #1e293b;
                color: #ffffff;
                font-size: 11px;
                font-weight: 700;
                padding: 0 12px;
                border: none;
                border-radius: 8px;
            }
            QPushButton:hover {
                background-color: #334155;
            }
            QPushButton:pressed {
                background-color: #0f172a;
            }
        """)
        self.action_button.clicked.connect(self._open_url)
        bottom_row.addWidget(self.action_button)

        self.main_layout.addLayout(bottom_row)

    # --- Mouse Hover Glow Events ---
    def enterEvent(self, event):
        """Intensifies color glow and spreads blur on hover."""
        super().enterEvent(event)
        self._set_glow(35, self.hover_glow_color)

    def leaveEvent(self, event):
        """Restores default ambient glow when mouse leaves."""
        super().leaveEvent(event)
        self._set_glow(15, self.base_glow_color)

    def _set_glow(self, blur_radius, color):
        # A card can replace its glow with another graphics effect (the sidebar card
        # uses a fade animation instead); Qt then deletes the shadow, so it must not
        # be touched anymore.
        shadow = getattr(self, "shadow", None)
        if shadow is None or self.graphicsEffect() is not shadow:
            return
        shadow.setBlurRadius(blur_radius)
        shadow.setColor(color)

    def update_bookmark_icon(self):
        if self.is_bookmarked:
            if self.bookmark_hovered:
                icon = self.bookmark_filled_hover_icon
            else:
                icon = self.bookmark_filled_icon
        else:
            if self.bookmark_hovered:
                icon = self.bookmark_empty_hover_icon
            else:
                icon = self.bookmark_empty_icon

        self.bookmark_btn.setIcon(icon)

    def animate_bookmark_click(self):
        if hasattr(self, "bookmark_animation"):
            self.bookmark_animation.stop()

        self.bookmark_animation = QSequentialAnimationGroup(self)

        first = QPropertyAnimation(self.bookmark_btn, b"iconSize")
        first.setDuration(110)
        first.setStartValue(self.bookmark_btn.iconSize())
        first.setEndValue(QSize(30, 30))
        first.setEasingCurve(QEasingCurve.OutBack)

        second = QPropertyAnimation(self.bookmark_btn, b"iconSize")
        second.setDuration(140)
        second.setStartValue(QSize(30, 30))

        final_size = 27 if self.bookmark_hovered else 24
        second.setEndValue(QSize(final_size, final_size))
        second.setEasingCurve(QEasingCurve.OutCubic)

        self.bookmark_animation.addAnimation(first)
        self.bookmark_animation.addAnimation(second)
        self.bookmark_animation.start()


    def animate_bookmark_sparkle(self):
        """Blue sparkle particles appear around the bookmark when saved."""
        import math
        import random

        center = self.bookmark_btn.mapTo(
            self, self.bookmark_btn.rect().center()
        )

        for i in range(8):
            angle = math.radians(i * 45)
            distance = random.randint(25, 38)

            sparkle = QLabel("✦", self)
            sparkle.setStyleSheet("""
                color: #3B82F6;
                background: transparent;
                font-size: 13px;
                font-weight: bold;
            """)
            sparkle.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            sparkle.adjustSize()

            start_x = center.x() - sparkle.width() // 2
            start_y = center.y() - sparkle.height() // 2

            end_x = start_x + int(math.cos(angle) * distance)
            end_y = start_y + int(math.sin(angle) * distance)

            sparkle.move(start_x, start_y)
            sparkle.show()
            sparkle.raise_()

            opacity = QGraphicsOpacityEffect(sparkle)
            sparkle.setGraphicsEffect(opacity)

            group = QParallelAnimationGroup(self)

            move = QPropertyAnimation(sparkle, b"pos")
            move.setDuration(550)
            move.setStartValue(QPoint(start_x, start_y))
            move.setEndValue(QPoint(end_x, end_y))
            move.setEasingCurve(QEasingCurve.OutCubic)

            fade = QPropertyAnimation(opacity, b"opacity")
            fade.setDuration(550)
            fade.setStartValue(1.0)
            fade.setEndValue(0.0)

            group.addAnimation(move)
            group.addAnimation(fade)
            group.finished.connect(sparkle.deleteLater)
            group.finished.connect(group.deleteLater)
            group.start()

    def animate_bookmark_remove(self):
        """Shrink the blue bookmark, switch to empty, then restore its size."""

        # Stop any previous bookmark animation
        if hasattr(self, "bookmark_animation"):
            self.bookmark_animation.stop()

        if hasattr(self, "bookmark_remove_animation"):
            self.bookmark_remove_animation.stop()

        self.bookmark_remove_animation = QSequentialAnimationGroup(self)

        # Phase 1: Shrink the blue bookmark
        shrink = QPropertyAnimation(self.bookmark_btn, b"iconSize")
        shrink.setDuration(110)
        shrink.setStartValue(self.bookmark_btn.iconSize())
        shrink.setEndValue(QSize(17, 17))
        shrink.setEasingCurve(QEasingCurve.InCubic)

        # Phase 2: Restore the empty bookmark
        restore = QPropertyAnimation(self.bookmark_btn, b"iconSize")
        restore.setDuration(140)
        restore.setStartValue(QSize(17, 17))
        restore.setEndValue(QSize(24, 24))
        restore.setEasingCurve(QEasingCurve.OutBack)

        # Switch from blue filled to empty icon between the two phases
        shrink.finished.connect(self.update_bookmark_icon)

        self.bookmark_remove_animation.addAnimation(shrink)
        self.bookmark_remove_animation.addAnimation(restore)
        self.bookmark_remove_animation.start()

    def eventFilter(self, obj, event):
        if obj == self.bookmark_btn:
            if event.type() == QEvent.Enter:
                self.bookmark_hovered = True
                self.update_bookmark_icon()
                self.animate_bookmark_size(24, 27, 150)

            elif event.type() == QEvent.Leave:
                self.bookmark_hovered = False
                self.update_bookmark_icon()
                self.animate_bookmark_size(27, 24, 150)

        return super().eventFilter(obj, event)

    def animate_bookmark_size(self, start, end, duration):
        """Smoothly grows/shrinks the bookmark icon (used on hover)."""
        if hasattr(self, "bookmark_hover_animation"):
            self.bookmark_hover_animation.stop()

        self.bookmark_hover_animation = QPropertyAnimation(self.bookmark_btn, b"iconSize")
        self.bookmark_hover_animation.setDuration(duration)
        self.bookmark_hover_animation.setStartValue(self.bookmark_btn.iconSize())
        self.bookmark_hover_animation.setEndValue(QSize(end, end))
        self.bookmark_hover_animation.setEasingCurve(QEasingCurve.OutCubic)
        self.bookmark_hover_animation.start()

    def set_bookmarked(self, bookmarked: bool):
        """Sets the bookmark state without animation or signal (e.g. a result that is
        already bookmarked, or a bookmark removed from the sidebar)."""
        self.is_bookmarked = bool(bookmarked)
        self.update_bookmark_icon()

    def _open_url(self):
        if self.button_url:
            webbrowser.open(self.button_url)

    def bookmark_click(self):
        self.is_bookmarked = not self.is_bookmarked

        self.update_bookmark_icon()

        if self.is_bookmarked:
            if hasattr(self, "bookmark_remove_animation"):
                self.bookmark_remove_animation.stop()

            self.animate_bookmark_click()
            self.animate_bookmark_sparkle()

        else:
            self.animate_bookmark_remove()

        self.bookmark_toggled.emit(self.is_bookmarked)

    # --- Image loading ---
    def _show_no_image(self):
        self.image_label.setText("No Image")
        self.image_label.setStyleSheet(
            "color: #64748b; background-color: #0f172a; border-radius: 12px;"
        )

    def _load_image(self, url: str):
        self.reply = None
        qurl = QUrl(str(url or ""))
        if not qurl.isValid() or qurl.scheme() not in ("http", "https"):
            self._show_no_image()  # e.g. 'N/A' when the store page had no image
            return

        request = QNetworkRequest(qurl)
        request.setHeader(
            QNetworkRequest.KnownHeaders.UserAgentHeader,
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120 Safari/537.36",
        )
        request.setTransferTimeout(10000)  # 10 seconds

        self.reply = self._get_manager().get(request)
        self.reply.finished.connect(self._on_image_downloaded)
        self.reply.finished.connect(self.reply.deleteLater)

    def _on_image_downloaded(self):
        reply, self.reply = self.reply, None
        if reply is None:
            return

        if reply.error() == QNetworkReply.NetworkError.NoError:
            pixmap = QPixmap()
            if pixmap.loadFromData(reply.readAll()) and not pixmap.isNull():
                self.image_label.setPixmap(
                    pixmap.scaled(240, 140, Qt.KeepAspectRatio, Qt.SmoothTransformation)
                )
                return
        self._show_no_image()

    def cancel_image(self):
        """Abort a pending download. Call this before deleting the card."""
        reply, self.reply = self.reply, None
        if reply is not None:
            try:
                reply.finished.disconnect(self._on_image_downloaded)
                if reply.isRunning():
                    reply.abort()
            except (TypeError, RuntimeError):
                pass  # the reply already finished and was deleted

    # --- Badge Helper ---
    @staticmethod
    def format_rating_count(value):
        """'1234' -> '1,234 ratings', 'N/A' -> 'No ratings'."""
        text = str(value if value not in (None, "") else "")
        count = 0
        try:
            count = int(float(text.replace(".", "").replace(",", "")))
        except ValueError:
            count = 0
        if count > 0:
            return f"{count:,} ratings"
        return "No ratings"

    def _add_tag(self, text: str, bg_color: str, text_color: str, tooltip: str = ""):
        tag = QLabel(text)
        if tooltip:
            tag.setToolTip(tooltip)
        tag.setStyleSheet(f"""
            QLabel {{
                background-color: {bg_color};
                color: {text_color};
                font-size: 10px;
                font-weight: 700;
                padding: 3px 8px;
                border-radius: 4px;
                border: 1px solid {text_color}40;
            }}
        """)
        self.tags_layout.addWidget(tag)

    # --- Warning Methods ---
    def broken_product(self):
        self._add_tag(
            "Broken Product",
            "rgba(239, 68, 68, 0.15)",
            "#ef4444",
            "Damaged reports on delivery.",
        )

    def low_price(self):
        self._add_tag(
            "Suspicious Low Price",
            "rgba(234, 88, 12, 0.18)",
            "#ea580c",
            "Abnormally low price. Potential scam.",
        )

    def low_rating(self):
        self._add_tag(
            "Low Rating",
            "rgba(234, 179, 8, 0.18)",
            "#ca8a04",
            "Customer rating is critically low.",
        )

    def problem_product(self):
        self._add_tag(
            "Problem Product",
            "rgba(225, 29, 72, 0.18)",
            "#e11d48",
            "Frequent buyer complaints.",
        )





