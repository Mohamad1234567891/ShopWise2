# Contribution Report — Abdulmalik Mahmoud

**Student Name:** ABDULMALIK MAHMOUD  
**Student ID:** 2609115237  
**GitHub Username:** [abdulmalik108](https://github.com/abdulmalik108)  
**Project:** ShopWise2  
**Role:** **Team Member** — User Interface (Left Sidebar)

---
 
## 1. Understanding the Existing UI
 
- **Studied the structure of the GUI package** (`src/gui/components/` and `src/gui/core/`) to see how the app is built with **PySide6 (Qt)**.
- Used the existing **`RightSidebar`** component as a reference, so the left sidebar would follow the same conventions as the rest of the interface (a `QFrame` with an object name, a stylesheet, and a vertical layout).
- Studied `window.py` to understand how the main window is laid out (a horizontal root layout holding the main content and the right sidebar) and where the new panel had to go.
 
---
 
## 2. The Left Sidebar Component — `src/gui/components/left_sidebar.py`
 
I created the `LeftSidebar` class as a new, self-contained component:
 
| Part | What it does |
| ---- | ------------ |
| **`QFrame` with object name `LeftSidebar`** | Lets the stylesheet target only this panel, without affecting other widgets. |
| **Fixed width (200 px by default)** | Keeps the sidebar the same size when the window is resized; the width can be changed through the constructor. |
| **Stylesheet** | Dark slate background (`#0f172a`) and a thin right border (`#334155`), the same colors used by the right sidebar and the legend box. |
| **Vertical layout with a stretch** | Keeps every item added to the sidebar pushed to the top. |
| **`add_widget(widget)`** | Inserts a new widget above the stretch, so items stack from top to bottom in the order they are added. |
 
- **Designed for teamwork**: the sidebar is intentionally empty. Other members add their buttons and lists with a single call (`self.left_sidebar.add_widget(...)`) instead of changing the component itself, which avoids merge conflicts in the same file.
 
---
 
## 3. Integration into the Main Window — `src/gui/core/window.py`
 
- **Imported** the new component next to the other GUI components.
- **Added the sidebar to the root layout before the main content**, so it appears on the **left** side of the window (a `QHBoxLayout` places its widgets from left to right in the order they are added), with the search area and results to its right and the right sidebar unchanged.
- Kept the change minimal (three lines) so it does not interfere with the logic the team leader connects to the window.
