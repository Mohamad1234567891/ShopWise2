# Contribution Report — Ömer Ağaoğlu

**Student Name:** ÖMER AĞAOĞLU  
**Student ID:** 2509115344  
**GitHub Username:** [omraga000](https://github.com/omraga000)  
**Project:** ShopWise2  
**Role:** **Frontend / PySide6 GUI Developer** — Right Sidebar Panel, Saved Product Cards, Bookmark Controls & Main Window Layout Integration

---

## Overview

As part of the ShopWise2 development team, I designed and implemented the **Right Sidebar (`RightSidebar`)** and the **Saved Product Card (`SidebarProductCard`)** components in PySide6, along with their interactive bookmark toggle and removal controls, animations, and layout integration into the main application window.

My work focused on giving users a dedicated, responsive, and visually cohesive space to view, manage, and quickly open their bookmarked products alongside the main search results grid—while preserving full compatibility with ShopWise2's existing card architecture, color themes, and backend bookmark persistence.

---

## 1. Collapsible Right Sidebar Panel — `src/gui/components/right_sidebar.py`

I built the collapsible right-hand panel (`RightSidebar`) that houses the saved products list and adapts cleanly to the main window layout:

- **Smooth Expand & Collapse Animation**:
  - Implemented `QPropertyAnimation` on `maximumWidth` with `QEasingCurve.InOutCubic` (240 ms duration) synchronized dynamically with `minimumWidth` via `_sync_min_width`, transitioning smoothly between expanded (`290px`) and collapsed (`56px`) states.
  - Managed child widget visibility (`title_label`, `divider`, `content_area`) during collapse and expansion transitions so text and cards never clip or distort mid-animation.
- **Custom Vector Bookmark Toggle Button (`BookmarkToggleButton`)**:
  - Built a custom-painted `QPushButton` using `QPainter` and `QPainterPath` with antialiasing to render a crisp bookmark icon centered inside the header button.
  - Reflected panel state visually: **filled cyan (`#38bdf8`)** when expanded and **outlined slate (`#e2e8f0`)** when collapsed, complete with hover/pressed states and dynamic tooltips (`Collapse panel` / `Expand panel`).
- **Dark-Theme Visual Styling & Layout Structure**:
  - Styled `RightSidebar` with a dark slate vertical gradient (`#0f172a` to `#1e293b`), left border divider (`#334155`), uppercase header typography (`SidebarTitle`), horizontal divider (`SidebarDivider`), and an expanding vertical `content_area` (`add_widget(widget, stretch=...)`) ready to host scrollable saved items.

---

## 2. Compact Saved Product Card — `src/gui/components/saved_card.py`

I designed and implemented `SidebarProductCard`, inheriting directly from `ProductCard` so that all product metadata, asynchronous network image downloading, deal color themes, and external store URL opening work seamlessly without duplicating core logic:

- **Horizontal Compact Layout (`_rebuild_sidebar_view`)**:
  - Detached the inherited vertical `ProductCard` layout and rebuilt a space-efficient horizontal card (`124px` fixed height, expanding width) tailored for the narrow sidebar column.
  - **Left Column**: `74×74` rounded product thumbnail container (`#020617` background, `#1e293b` border) with overridden `_on_image_downloaded` scaling (`68×68`, `KeepAspectRatio`, `SmoothTransformation`) and graceful fallback (`_show_no_image()`).
  - **Right Column**:
    - **Top Row**: Uppercase store name (`store_label`) paired with the bookmark remove control.
    - **Middle Row**: Two-line product title (`title_label`) styled for high legibility on dark surfaces.
    - **Price & Meta Row**: Highlighted price (`#38bdf8`) alongside total rating count (`rating_count_label`).
    - **Bottom Row**: Star rating badge (`rating_label`) and a compact **Open** action button (`46×22`) wired to open the product URL.
- **Theme & Effect Compatibility**:
  - Mapped inherited `color_theme` values (`blue`, `gold`, `red`, and default slate) to matching accent borders so deal highlights remain consistent between the main grid and the saved sidebar.
  - Cleared inherited `QGraphicsDropShadowEffect` cleanly during layout reconstruction to prevent Qt C++ effect conflicts inside the sidebar scroll container.

---

## 3. Borderless Bookmark Remove Control & Card Animations — `src/gui/components/saved_card.py`

- **Custom Icon Button (`SavedBookmarkRemoveButton`)**:
  - Built a borderless, transparent `QPushButton` (`28×28`) with custom `paintEvent` rendering and high-DPI (`2x`) `QPixmap` scaling.
  - Loaded the project's filled bookmark SVG from `src/assets/` via portable relative path resolution (`_find_filled_bookmark_svg`) and recolored it dynamically using `QPainter.CompositionMode_SourceIn` (`#38bdf8` normal state, `#f87171` red hover state to indicate removal), with a standard Qt icon fallback if assets are absent.
- **Entry & Removal Animations**:
  - Added smooth `QGraphicsOpacityEffect` fade-in (`220 ms`, `OutCubic`) when a card appears in the sidebar and fade-out (`170 ms`, `InCubic`) when removed, emitting the `removed(str)` signal with the product URL only after the animation finishes so the backend and main grid stay synchronized.

---

## 4. Main Window Integration & Saved List Management — `src/gui/core/window.py`

I integrated `RightSidebar` and `SidebarProductCard` into the main `Window` layout and connected the UI state management:

- **Main Window Split Layout**:
  - Structured `central_widget` as a horizontal split (`QHBoxLayout` with zero margins/spacing) placing `main_content_widget` (`stretch=1`) on the left and `RightSidebar` on the right.
- **Scrollable Saved Items Area (`_init_saved_cards_area`)**:
  - Added a live counter header (`SAVED (N)`) updated automatically via `_refresh_saved_counter()`.
  - Built a custom-styled vertical `QScrollArea` (`saved_scroll_area`) with a sleek 6 px scrollbar, hidden horizontal scrollbar, and top-aligned `QVBoxLayout` (`saved_cards_layout` with bottom stretch) so saved cards stack cleanly without overlapping or compressing.
- **Add & Remove Lifecycle (`add_saved_card` / `remove_saved_card`)**:
  - Prevented duplicate entries using product URL/name keys in `self._saved_cards`.
  - Connected `SidebarProductCard.removed` to `remove_saved_card`, cancelling pending image network requests (`cancel_image()`), detaching and deleting the widget cleanly (`deleteLater()`), and updating the saved counter.

---

## 5. Quality Assurance & Cross-Environment Portability

- **Portable Asset Resolution**: Replaced hardcoded file paths with `Path(__file__).resolve().parents[3] / "src" / "assets"` in both `right_sidebar.py` and `saved_card.py` so icons load reliably across Windows, Linux, and macOS setups.
- **Layout & Scroll Stability**: Verified card height constraints, opacity transitions, and scroll area resizing with multiple saved items so cards never overlap, clip, or squash when adding, scrolling, or removing bookmarks.

---

*This report describes the work I personally designed, implemented, and integrated during the development of ShopWise2.*