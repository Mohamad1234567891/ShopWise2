# Contribution Report — Muhammed Bekiroğlu

**Student Name:** MUHAMMED BEKİROĞLU  
**Student ID:** 2509115185  
**GitHub Username:** [mohamad1234567891](https://github.com/mohamad1234567891)  
**Project:** ShopWise2  
**Role:** **Team Leader** — Core Logic, Database, Background Service, CLI & UI Integration

---

## Overview

As the team leader of ShopWise2, I was responsible for organizing the team, distributing work according to each member's capabilities, assigning daily tasks, and mentoring teammates whenever they needed help.

On the technical side, **I built all of the core logic of ShopWise2 and every one of its new features, and I wired that logic up with the user interface.** ShopWise2 extends ShopWise, whose web-scraping and data-cleaning engine I had already designed and implemented. On top of it I designed and implemented:

- the **SQLite database** and its four parts (Continuous Searches, Bookmarks, Caches, Settings);
- **continuous searches**: a background service that keeps re-searching every hour, even when the app is closed, and **notifies** the user about cheaper products and better deals;
- the **search cache** with its 24-hour expiry;
- **bookmarks**;
- the **settings system** with its Settings panel;
- **all of these features in the command-line interface** as well;
- making the whole project **pure Python** and **cross-platform** (Linux, macOS and Windows).

---

## 1. Project Leadership & Team Coordination

- **Organized the team and distributed the work** among members according to each member's strengths and capabilities.
- **Planned and assigned the everyday tasks** for every member, tracked their progress, and made sure the work stayed on schedule.
- **Mentored and supported teammates**: debugging their code, explaining parts of the codebase, and reviewing their work before it was merged.
- **Designed project's architecture**: designed the new `database/` and `services/` packages, the module boundaries, and how the GUI, the CLI and the background service share one database.
- Coordinated the team.

---

## 2. Project Setup & Code Standards

- **Created the ShopWise2 repository** and imported the ShopWise codebase as its base.
- **Restructured the entire codebase to follow the standard Python conventions (PEP 8)**:
  - snake_case packages and modules (`src/core/data_acquisition/...`), each with an `__init__.py`;
  - snake_case functions, methods, arguments and variables (over 300 identifiers renamed);
  - full module names instead of uppercase import aliases;
  - kebab-case command-line flags (`--max-products`);
  - consistent formatting and sorted imports.
- Verified after the restructuring that every module imports and that the application gives identical results to the original on live searches.

---

## 3. The Database — `src/database/`

I designed the SQL schema and implemented the whole data layer. The database is a single SQLite file divided into **four parts**, one module per part:

| Part | Module | Tables |
| ---- | ------ | ------ |
| **Continuous Searches** | `continuous_searches.py` | `continuous_searches`, `continuous_search_known_products`, `continuous_search_notifications` |
| **Bookmarks** | `bookmarks.py` | `bookmarks` |
| **Caches** | `caches.py` | `cached_searches`, `cached_products` |
| **Settings** | `user_settings.py` | `settings` |

- **`database.py`**: the schema, the connection manager (commit/rollback/close, foreign keys on, **WAL mode** so the GUI and the background service can use the database at the same time), the per-user data folder on every OS, query normalization and price parsing.
- **Linking every result to its original store page**: each product gets a **product key**, its store URL normalized (no `http`/`https`, no `www.`, no tracking parameters, sorted query). The same store page always gets the same key, so a re-search updates a known product instead of reporting it as newly discovered.
- **Constraints and integrity**: `UNIQUE` query keys, composite primary keys `(search_id, product_key)`, foreign keys with `ON DELETE CASCADE`, and upserts (`INSERT ... ON CONFLICT DO UPDATE`) that update a product's price and details in place.

---

## 4. Search Cache — `src/database/caches.py`

- Every search's results are saved to the database, so **searching the same thing again shows the results instantly**, without scraping the stores again.
- A normal search's cache **expires after 24 hours** to avoid outdated results. A search that is also a continuous search **keeps its cache**, because the background service refreshes it every hour.
- Each refresh updates the existing products in place and removes the ones that are no longer found, so the cache always mirrors the latest search.
- Empty results are never cached, so a failed search can never block a real one.

---

## 5. Continuous Searches, Background Service & Notifications — `src/services/`

### `continuous_searches.py` & `continuous_search_runner.py`: the deal-watching logic
- When a search is made a continuous search, its current results become the **baseline**: the current cheapest product, the current best deal, and every product key already seen.
- On every re-run, the user is notified **only** about a product that was **never seen before** and that is either **cheaper than the current cheapest** or **the new best deal**. Price changes of known products just update the cache.
- Failed runs keep the previous results and retry at the next interval.

### `background_service.py`: re-searching even when the app is closed
- A separate background process that re-runs every due continuous search **every hour**, refreshes its cache, deletes expired caches, and **exits by itself** when no continuous search is left.
- An **OS-level single-instance lock** (`fcntl` / `msvcrt`), so only one service ever runs.
- A **tray icon** with "Open ShopWise2" and "Stop background search"; the searches run in a worker thread while the tray stays responsive.
- Picks up settings edited in the app without a restart.

### `autostart.py` & `launcher.py`: starting at login on every OS
- Registers the service to **start when the user logs in**: an XDG autostart entry on Linux, a LaunchAgent on macOS, and the per-user `Run` registry key on Windows (`winreg`).
- Launches the service as a **detached process**, so closing the GUI or the terminal does not stop it.

### `notifier.py`: desktop notifications
- Desktop notifications through **Qt's tray notifications** (Windows toast, macOS notification, Linux desktop notification), with the **XDG desktop portal over D-Bus** as the fallback on Linux desktops without a tray.
- Every alert is also stored in the database and shown in the app, so it is never lost.

---

## 6. Bookmarks — `src/database/bookmarks.py`

- Bookmarked products are saved in the database, keyed by their product key, and **reloaded into the right sidebar every time the app opens**.
- A product bookmarked in one search stays marked as bookmarked whenever it appears again in any other search.

---

## 7. Settings System

- **`settings.py`**: described every setting once (label, type, range and description), kept the defaults, and added validation, so the GUI and the CLI edit the settings the same way.
- **`user_settings.py`**: the **Settings part of the database**. Only edited values are stored, a never-edited setting always uses its default, and the saved settings are loaded at every start of the GUI, the CLI and the background service.
- **`settings_dialog.py`**: the **Settings panel** in the GUI, with a field for every setting and **Save**, **Cancel** and **Restore defaults** buttons.

---

## 8. Wiring the Logic to the User Interface

I connected every new feature to the user interface:

- **`window.py`**, the main window:
  - loads the bookmarks and continuous searches from the database at startup;
  - serves repeated searches from the cache instantly and saves every new result;
  - connects the bookmark buttons, both sidebars and the Settings panel to the logic;
  - starts the background service;
  - refreshes itself periodically to show the results and alerts found in the background.
- **Search bar**: the "Continues Search" button adds the displayed search as a continuous search, and is only enabled while results are shown and the search is not already being watched.
- **Left sidebar**: the "ShopWise2" title, the list of continuous searches (click to see its latest results, remove with "×"), an alert dot when a search finds a cheaper product or a better deal, and the Settings button.
- **Right sidebar & product cards**: bookmarking from a card saves it to the database and adds it to the sidebar; removing it from the sidebar also clears the bookmark on its card.
- **Small UI fixes**:
  - the hover error `Internal C++ object (QGraphicsDropShadowEffect) already deleted` on bookmarked cards;
  - a missing method that broke the bookmark button's hover animation;
  - Qt network warnings for products without an image.

---

## 9. ShopWise2 Features in the Command-Line Interface

Original ShopWise could be used both from the CLI and the GUI, so I added **every ShopWise2 feature to the CLI** as well:

- **After a search**: `b <number>` bookmarks or un-bookmarks a product, `c` makes the search a continuous search, and bookmarked products are marked with ★.
- **Cache**: repeated searches are shown instantly from the cache.
- **New menus**:
  - **`--bookmarks`**: open or remove bookmarks;
  - **`--continuous-searches`**: list the continuous searches with their new alerts and latest results, or remove them;
  - **`--settings`**: edit, save or cancel the settings, like the GUI panel.
- Every run starts by reporting the new alerts found by the background service.

---

## 10. Pure Python & Cross-Platform

- **Rewrote the browser automation in Python.** The in-page JavaScript (scrolling, clicking review tabs and "more reviews" buttons, counting page elements) became `page_actions.py`, written with Playwright's Python API, so all of the project's code is Python.
- Built the notifications and the start-at-login entries with Python libraries only (Qt, `winreg`, `plistlib`).
- **Made the whole application work on Linux, macOS and Windows**. I built a test suite of 59 tests (database, cleaning rules, settings, GUI, CLI, background service, notifications, browser actions) and ran it on Linux, Windows and macOS with Python 3.12 and 3.14, together with the setup script and a live store search. Everything passed on every system.
- Fixed the setup problems that would have broken a fresh installation: `rich` was missing from `requirements.txt`, and the setup script verified a package that was never installed.

---

## 11. Code Reuse from ShopWise

Because we wrote **high-quality, modular code** in ShopWise, ShopWise2 reuses **the entire ShopWise engine that I built**: the fetching engine with its anti-bot techniques, the adaptive extraction that reads any store's pages, the relevance filtering, the price clustering and the value scoring. The same pipeline runs in the GUI, the CLI and the background service, which let us spend our time on the new features instead of rebuilding the basics.

---

## 12. Documentation & Presentation

- Wrote the project's **`README.md`** covering every feature, the database, the background service, the GUI, the CLI and the settings, and kept it in sync with the code.
- Added the **`LICENSE`** file and the **attribution headers** in every source file.
- Prepared the **project presentation**: the messy store data, the cleaning steps, the database organization and schema, and the notification system.

---

*This report describes the work I personally performed and led during the development of ShopWise2.*
