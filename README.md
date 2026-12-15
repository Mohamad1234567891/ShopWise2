# 🛒 ShopWise2

> **Search a product once. Compare it across every major store in your region — prices, ratings and reviews, ranked for you. Then let ShopWise2 keep watching it for you.**

ShopWise2 is a cross-store product comparison engine that finds a product on the web, scrapes its details and customer reviews from many online stores at the same time, then scores and ranks every offer so you can instantly see where the best deal is.

ShopWise2 extends the original ShopWise with **continuous searches** that keep re-searching in the background and **notify you** when a cheaper product or a better deal appears, **bookmarks** for the products you have your eye on, an **SQL cache** that shows repeated searches instantly, and **editable settings** — all saved in an SQLite database and available in both the GUI and the CLI.

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)
![Status](https://img.shields.io/badge/Status-University%20Project-important)

---

## Table of Contents

- [Overview](#overview)
- [What's New in ShopWise2](#whats-new-in-shopwise2)
- [Features](#features)
- [How It Works](#how-it-works)
- [Continuous Searches & Notifications](#continuous-searches--notifications)
- [The Database](#the-database)
- [Tech Stack](#tech-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Automatic Setup (Recommended)](#automatic-setup-recommended)
- [Manual Setup](#manual-setup)
- [Usage](#usage)
  - [Running ShopWise2](#running-shopwise2)
  - [Using the GUI](#using-the-gui)
  - [Using the CLI](#using-the-cli)
  - [Command-Line Reference](#command-line-reference)
  - [Examples](#examples)
- [Settings](#settings)
- [How Products Are Scored](#how-products-are-scored)
- [Supported Regions & Stores](#supported-regions--stores)
- [Team](#team)
- [License](#license)

---

## Overview

ShopWise2 automates the entire product-research workflow:

1. It **detects your country** automatically and picks a curated list of popular online stores for that region.
2. It **maps every regional store** to its own search page using built-in templates and finds the product on each one.
3. It **scrapes every listing and product page** concurrently, extracting the product name, price, rating, review count, image and customer reviews.
4. It **analyzes the results** — translating reviews to English, scoring their sentiment, and combining price, rating and review data into a single ranking.
5. It **presents a ranked comparison** in a beautiful terminal table (or a graphical interface), with the best overall value first.
6. It **remembers** — every search is cached, bookmarks and continuous searches are saved, and a background service keeps re-searching the products you are watching.

---

## What's New in ShopWise2

| Feature | What it does |
| ------- | ------------ |
| 🔁 **Continues Search** | After a search, click **Continues Search** (GUI) or type `c` (CLI). The search is added to the left sidebar and a background service re-runs it **every hour** — even while ShopWise2 is closed and after a restart. |
| 🔔 **Deal notifications** | When a re-search discovers a **new** product that is **cheaper than the current cheapest** or that becomes the **new best deal**, you get a desktop notification (and a blue dot on the search in the left sidebar). |
| 🔖 **Bookmarks** | Bookmark any product with its bookmark icon (GUI) or `b <number>` (CLI). Bookmarks live in the right sidebar and are never lost. |
| ⚡ **Search cache** | Every search's results are stored in the database. Searching the same thing again shows the results **instantly**, without scraping. A normal search's cache expires after **24 hours** to avoid outdated results; a continuous search's cache is kept and refreshed every hour. |
| 🔗 **Product linking** | Every product is linked to its original store page (its normalized URL), so a re-search never reports a product it has already seen as a new discovery — it only updates its price and details. |
| ⚙️ **Settings panel** | Edit every value of `settings.py` from a **Settings** panel (GUI) or menu (CLI), with **Save** and **Cancel**. Saved settings are loaded every time the app starts; never-edited settings use the defaults. |
| 🗄️ **SQL database** | Continuous Searches, Bookmarks, Caches and Settings are stored in an SQLite database, divided into those four parts. |
| 🖥️ **Same features in the GUI and the CLI** | Everything above works in both interfaces. |
| 🐍 **Pure Python** | All of the project's code is Python — including the browser actions and the desktop notifications. |

---

## Features

- 🌍 **Region-aware store discovery** — auto-detects your country (IP geolocation) and hits a curated list of 150+ store domains across 35+ regions directly through their own search pages, with no search engine in between.
- ⚡ **Dual fetching engine** — ultra-fast HTTP requests that impersonate Google Chrome (`curl_cffi`), with automatic fallback to a stealth headless browser (Playwright/Chromium) whenever a store's anti-bot protection blocks plain requests.
- 🧲 **Deep product extraction** — pulls structured data from JSON-LD, microdata, embedded JSON and DOM heuristics, so it works even on stores without consistent markup.
- 💬 **Review intelligence** — crawls paginated reviews, clicks "show more" buttons in the browser, **learns each store's internal review API** and reuses it for the remaining products, translates reviews to English, and scores their sentiment.
- 🏆 **Smart ranking** — every product earns a continuous **value score** (`rating quality ÷ price ratio − review penalty`), then gets color-coded: **gold** (best value), **blue** (cheapest), **red** (lowest scores) and white.
- 🔁 **Continuous searches** — searches that keep running in the background every hour and notify you about cheaper products and better deals.
- 🔖 **Bookmarks** — save the products you are interested in; they stay in the right sidebar (GUI) and the bookmarks menu (CLI).
- 🗄️ **Instant repeated searches** — an SQL cache with a 24-hour lifetime for normal searches.
- ⚙️ **Editable, persistent settings** — a Settings panel / menu backed by the database.
- 🖥️ **Interactive CLI** — a rich, colorized results table; type a product's number to open its store page, `b <number>` to bookmark it, or `c` to keep searching it in the background.
- 🎨 **Modern GUI** — a polished PySide6 desktop interface with a live search bar, product cards, a continuous-searches sidebar, a bookmarks sidebar, a settings panel, loading states, emoji-based icons and smooth scrolling, powered by the same scraping engine as the CLI.
- 🧵 **Concurrency & rate control** — per-store request slots, browser-tab limits, priority-based task scheduling and per-request/per-product timeouts keep scraping fast while staying polite to the stores.
- 🛡️ **Anti-bot resilience** — Chrome fingerprinting, realistic user agents, hidden automation flags (`navigator.webdriver`), referer spoofing, cookie sharing between the browser and HTTP sessions, and automatic block detection.

---

## How It Works

```
CLI arguments / GUI search ──► Cache lookup ──(cached & fresh)──► Instant results
                                    │
                                    ▼ (not cached)
                         Region auto-detection ──► Store search pages (built-in templates)
                                                            │
                                                            ▼
   Ranked results ◄── Scoring & sentiment analysis ◄── Review collection
        │                                                   ▲
        ▼                                                   │
   Saved to the cache            Product pages ◄── Listing scraping (HTTP first, browser fallback)
```

1. **Parse arguments** — the product name, limits and timeouts are read from the command line (entering `GUI` as the name opens the graphical interface instead). The settings saved in the database are applied first.
2. **Check the cache** — if the same search was made in the last 24 hours (or it is a continuous search), its results are shown instantly.
3. **Detect region** — the user's country code is resolved via `ipapi.co` and mapped to a regional store list.
4. **Resolve stores** — every regional store is mapped instantly to its search-results URL using the built-in templates.
5. **Scrape listings** — each listing page is fetched (fast HTTP first, headless Chromium fallback), lazy-loaded content is scrolled in, and all product links are extracted.
6. **Process products** — every product page is fetched concurrently; name, price, rating, review count, image and reviews are extracted and merged from every available source.
7. **Collect reviews** — review tabs are clicked, "load more" buttons are pressed, review pages are paginated, and store review APIs are learned and reused.
8. **Analyze** — reviews are translated to English (Argos Translate), scored with VADER sentiment analysis, and combined with price/rating statistics into points.
9. **Rank, display & cache** — results are sorted by score, rendered in an interactive table (CLI) or cards (GUI), and saved to the cache.

---

## Continuous Searches & Notifications

```
Continues Search clicked ──► saved in the database ──► background service started
                                                              │  (every hour)
                                                              ▼
              Re-search the stores ──► compare with what this search has already seen
                                                              │
                     ┌────────────────────────────────────────┼─────────────────────────────┐
                     ▼                                        ▼                             ▼
     Known product: update its price       New product cheaper than the        New product is the
     and details in the cache (no alert)   current cheapest ──► notify 🔔      new best deal ──► notify 🔔
```

- **Background service** — continuous searches are run by a separate background process (`src/services/background_service.py`). It is started automatically by the GUI and the CLI, keeps running after the app is closed, and is registered to **start when you log in**, so searches continue after a restart:
  - **Linux** — an XDG autostart entry in `~/.config/autostart/`
  - **macOS** — a LaunchAgent in `~/Library/LaunchAgents/`
  - **Windows** — a value in the per-user `Run` registry key

  Only one background service runs at a time. It exits by itself (and removes the login entry) when no continuous search is left.
- **Tray icon** — on desktops with a system tray, the service shows a 🛒 tray icon with **Open ShopWise2** and **Stop background search**.
- **Notifications** — sent with Qt's tray notifications (Windows toast, macOS notification, Linux desktop notification); on Linux desktops without a tray they go through the XDG desktop portal (D-Bus). Every alert is also stored in the database and shown as a **blue dot** on the search in the left sidebar (GUI) or in the continuous-searches menu (CLI) until you open it.
- **What counts as new** — each product is linked to its original store page by its normalized URL (no `http`/`https`, no `www.`, no tracking parameters, sorted query). A product that a continuous search has already seen is never reported as new, even if it disappears from a store for a while and comes back.
- **Interval** — every hour by default; change it in the [settings](#settings) (`Continues search interval`).
- **Service log** — the background service writes its activity to `background_service.log` in the [data folder](#the-database).

---

## The Database

ShopWise2 stores its data in a single **SQLite** database file (`shopwise2.db`, Python's built-in `sqlite3`), divided into four parts:

| Part | Tables | Contents |
| ---- | ------ | -------- |
| **Continuous Searches** | `continuous_searches`, `continuous_search_known_products`, `continuous_search_notifications` | The searches in the left sidebar, their schedule, current cheapest product and best deal, every product each search has already seen, and their alerts |
| **Bookmarks** | `bookmarks` | The products in the right sidebar |
| **Caches** | `cached_searches`, `cached_products` | Every search's results, refreshed or expired as described above |
| **Settings** | `settings` | The values edited in the Settings panel / menu (only edited values are stored) |

The database lives in a per-user data folder, outside the project:

| OS | Data folder |
| -- | ----------- |
| Linux | `~/.local/share/ShopWise2/` |
| macOS | `~/Library/Application Support/ShopWise2/` |
| Windows | `%APPDATA%\ShopWise2\` |

> Set the `SHOPWISE2_DATA_DIR` environment variable to use another folder.

---

## Tech Stack

| Layer            | Technology |
| ---------------- | ---------- |
| Language         | Python 3.10+ (`asyncio`, `multiprocessing`, `argparse`, `threading`) |
| Fast HTTP        | `curl_cffi` (Chrome impersonation), `httpx`, `requests` |
| Browser fallback | `Playwright` (headless Chromium, stealth flags, Python page actions) |
| Store discovery  | Direct store search-page templates (no search engine) |
| HTML parsing     | `lxml`, `bs4` (BeautifulSoup) |
| CLI rendering    | `rich` |
| GUI              | `PySide6` (Qt for Python) |
| Database         | `sqlite3` (SQLite, built into Python) |
| Background service & notifications | `PySide6` (tray icon, notifications, QtDBus), `winreg` / `plistlib` (login items) |
| Sentiment        | `nltk` (VADER) |
| Translation      | `argostranslate`, `langdetect` |

---

## Project Structure

```
ShopWise2/
├── src/
│   ├── cli.py                              # Entry point — orchestrates the full pipeline (CLI and GUI)
│   ├── assets/                             # Bookmark icons used by the GUI
│   ├── constants/
│   │   ├── constants.py                    # Regional store lists & priority constants
│   │   ├── regex_constants.py              # Price/review/block-detection regexes
│   │   ├── string_constants.py             # Multilingual semantic word sets
│   │   └── url_constants.py                # URL-related constants
│   ├── core/
│   │   ├── arguments_parser.py             # Command-line argument parsing
│   │   ├── cli_renderer.py                 # Rich terminal table & interactive picker (open, bookmark, continuous search)
│   │   ├── cli_menus.py                    # CLI menus: bookmarks, continuous searches & alerts, settings
│   │   ├── settings.py                     # Runtime tunables, their defaults and their descriptions
│   │   ├── data_acquisition/
│   │   │   ├── async_session.py            # Chrome-impersonating HTTP session factory
│   │   │   ├── async_slots_manager.py      # Priority-based concurrency slot limiter
│   │   │   ├── page_actions.py             # Browser page actions in Python (scrolling, review tabs, load-more)
│   │   │   ├── processing_and_extracting/
│   │   │   │   ├── fetcher.py              # HTTP-first fetching with browser fallback
│   │   │   │   ├── data_processing.py      # Price/review/listings extraction heuristics
│   │   │   │   ├── product_page.py         # Product data extraction & review pagination
│   │   │   │   └── product_review_extractor.py # Learns & reuses store review APIs
│   │   │   └── scraping/
│   │   │       ├── find_region.py          # Region detection & store search-page templates
│   │   │       └── scraper.py              # Scraping pipeline shared by the CLI, the GUI and the background service
│   │   └── data_analysis/
│   │       ├── relevance_analysis.py       # Query-aware product-name matching
│   │       ├── sentiment_analysis.py       # VADER-based review sentiment scoring
│   │       ├── statistical_analysis.py     # Scoring, ranking & color-coding
│   │       └── translator.py               # Detects & translates reviews to English
│   ├── database/
│   │   ├── database.py                     # SQLite connection, schema, data folder & product linking
│   │   ├── continuous_searches.py          # Continuous Searches part
│   │   ├── bookmarks.py                    # Bookmarks part
│   │   ├── caches.py                       # Caches part (24-hour expiry)
│   │   └── user_settings.py                # Settings part
│   ├── services/
│   │   ├── background_service.py           # Background process re-running continuous searches (tray icon)
│   │   ├── continuous_search_runner.py     # Re-runs one search and decides what to notify
│   │   ├── notifier.py                     # Desktop notifications & tray icon (Qt)
│   │   ├── autostart.py                    # Start-at-login entry (Linux, macOS, Windows)
│   │   ├── launcher.py                     # Starts the background service / GUI as detached processes
│   │   └── app_services.py                 # Actions shared by the GUI and the CLI
│   ├── gui/
│   │   ├── components/
│   │   │   ├── button.py                   # "View Offer" button that opens product URLs
│   │   │   ├── card.py                     # Product card (image, price, rating, badges, bookmark button)
│   │   │   ├── emoji_icon.py               # Draws emojis into QIcons for the UI
│   │   │   ├── left_sidebar.py             # ShopWise2 title, continuous searches & Settings button
│   │   │   ├── loading.py                  # Animated loading indicator
│   │   │   ├── right_sidebar.py            # Collapsible bookmarks sidebar
│   │   │   ├── saved_card.py               # Compact bookmarked-product card
│   │   │   ├── scroll.py                   # Scrollable results container
│   │   │   ├── search_bar.py               # Search bar, Search & Continues Search buttons
│   │   │   ├── settings_dialog.py          # Settings panel (Save / Cancel / Restore defaults)
│   │   │   ├── sidebar_history_card.py     # One continuous search in the left sidebar (with alert dot)
│   │   │   └── sidebar_history_container.py # Scrollable list of continuous searches
│   │   └── core/
│   │       ├── window.py                   # Main application window & GUI entry point (PySide6)
│   │       └── gui_scrape_worker.py        # Background thread running the scraping engine for the GUI
│   ├── helpers/
│   │   └── http_helper.py                  # Anti-bot / block-page detection
│   └── operations/
│       ├── dictionary_operations.py        # Dictionary helper functions
│       ├── html_operations.py              # HTML parsing, semantics & microdata
│       ├── json_operations.py              # Embedded JSON & JSON-LD extraction
│       ├── math_operations.py              # Rating conversion to a 0-5 scale
│       ├── string_operations.py            # Text cleaning, numbers, reviews & names
│       ├── thread_operations.py            # Worker pools & async dispatch
│       └── url_operations.py               # URL cleaning, IDs & link patterns
├── setup.py                                # One-command, cross-platform setup script
├── requirements.txt                        # Python dependencies
├── LICENSE                                 # MPL-2.0 + Additional Attribution Terms
├── .gitignore
└── README.md
```

> Generated folders such as `.venv/`, `__pycache__/` and `.idea/` are git-ignored and intentionally not shown.

---

## Prerequisites

- **Python 3.10 or newer** ([python.org](https://www.python.org/downloads/))
- **Git** ([git-scm.com](https://git-scm.com/downloads))
- An **internet connection** (the first run also downloads NLTK language resources automatically)

---

## Automatic Setup (Recommended)

The fastest way to get ShopWise2 running is the bundled [`setup.py`](setup.py) script. It performs the entire setup for you and **prints everything that is happening** to the terminal as it runs. It is **cross-platform** (Windows, macOS and Linux) and uses **only Python's standard library**, so nothing needs to be installed to run it.

After cloning the repository, simply run:

```bash
cd ShopWise2
python3 setup.py
```

> On Windows, use `python setup.py` (or `py setup.py`).

The script will:

1. Pick a suitable Python interpreter (3.10 or newer).
2. Create the virtual environment `.venv`.
3. Upgrade `pip` inside the environment.
4. Install all dependencies from `requirements.txt`.
5. Install the Playwright **Chromium** browser used by the scraper.
6. Download the NLTK language resources used by the sentiment analysis.
7. Ask whether to install the optional **Argos Translate** language models for review translation (default: **yes** — just press Enter). Installing Translations would give better results, because it translates people's product reviews for analysis which would then be used in ranking the product.
8. Verify that every dependency imports correctly.

You can also control step 7 from the command line:

```bash
python3 setup.py --install-translations   # install them without asking
python3 setup.py --skip-translations      # skip them without asking
```

When the script finishes, the setup is complete — activate the environment and run ShopWise2 as described in [Running ShopWise2](#running-shopwise2).

> ✋ **Prefer to do everything by hand?** You can skip this section entirely and follow the [manual setup instructions](#manual-setup) below — `setup.py` simply automates those same steps.

> ⚠️ **Seeing a `ModuleNotFoundError: No module named ...` when running ShopWise2?**
>
> If, after the setup, you try to run ShopWise2 with something like `python -m src.cli "iphone 17"` and get an error like this (any "No module named ..." dependency, for example `requests`, `PySide6`, or `curl_cffi`):
>
> ```
> Traceback (most recent call last):
>   File "<frozen runpy>", line 203, in _run_module_as_main
>   File "<frozen runpy>", line 88, in _run_code
>   File ".../ShopWise2/src/cli.py", line 29, in <module>
>     from src.core import arguments_parser, cli_menus, cli_renderer, settings
>   ...
> ModuleNotFoundError: No module named 'requests'
> ```
>
> it means the virtual environment is **not active** — the packages were installed inside `.venv`, so Python must run from inside it. Activate the environment first, depending on your operating system and terminal:
>
> **Linux — bash / zsh**
>
> ```bash
> source .venv/bin/activate
> ```
>
> **Linux — fish**
>
> ```fish
> source .venv/bin/activate.fish
> ```
>
> **macOS — bash / zsh (default terminal)**
>
> ```bash
> source .venv/bin/activate
> ```
>
> **macOS — fish**
>
> ```fish
> source .venv/bin/activate.fish
> ```
>
> **Windows — Command Prompt (cmd)**
>
> ```cmd
> .venv\Scripts\activate
> ```
>
> **Windows — PowerShell**
>
> ```powershell
> .venv\Scripts\Activate.ps1
> ```

---

## Manual Setup

If you prefer to run every step yourself (or want to know exactly what `setup.py` does), follow the instructions below.

### 1. Clone the repository

```bash
git clone https://github.com/Mohamad1234567891/ShopWise2.git
cd ShopWise2
```

### 2. Create a virtual environment

> If the `python` command is not found, use `python3` (Linux/macOS) or `py` (Windows) instead.

```bash
python -m venv .venv
```

### 3. Activate the virtual environment

Choose the instructions that match **your operating system and terminal**.

#### 🐧 Linux — bash / zsh

```bash
source .venv/bin/activate
```

#### 🐧 Linux — fish

```fish
source .venv/bin/activate.fish
```

#### 🍎 macOS — bash / zsh (default terminal)

```bash
source .venv/bin/activate
```

#### 🍎 macOS — fish

```fish
source .venv/bin/activate.fish
```

#### 🪟 Windows — Command Prompt (cmd)

```cmd
.venv\Scripts\activate
```

#### 🪟 Windows — PowerShell

```powershell
.venv\Scripts\Activate.ps1
```

> **Note:** if PowerShell blocks the activation script, allow it once with:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

When the environment is active, your prompt is prefixed with `(.venv)`. To leave it at any time, run `deactivate`.

### 4. Install the Python dependencies

```bash
pip install -r requirements.txt
```

### 5. Install the browser used by the scraper

```bash
playwright install
```

> ShopWise2 only drives **Chromium**, so installing just that browser is enough and faster:
> `playwright install chromium`
>
> On Linux, if Chromium cannot start because of missing system libraries, install them with:
> `sudo .venv/bin/playwright install-deps chromium`

### 6. (Optional) Install translation models

ShopWise2 translates product reviews to English before analyzing them. To enable translation for the languages of your region's stores, install the matching Argos Translate packages, for example:

```bash
argospm update
argospm install translate-tr_en translate-de_en translate-es_en
```

Skip this step if you don't need review translation — reviews are still collected and displayed in their original language.

---

## Usage

### Running ShopWise2

Make sure the virtual environment is **active** and you are in the repository root, then run:

```bash
python -m src.cli <productName>          # runs in the terminal (CLI mode)
python -m src.cli GUI                    # opens the graphical user interface
```

or, on systems where Python 3 is invoked as `python3`:

```bash
python3 -m src.cli <productName>         # runs in the terminal (CLI mode)
python3 -m src.cli GUI                   # opens the graphical user interface
```

| Command | What it does |
| ------- | ------------ |
| `python -m src.cli <productName>` | Searches for the product (or shows its cached results) in an interactive terminal table (CLI mode) |
| `python -m src.cli GUI` | Opens the graphical user interface (desktop application window) |
| `python -m src.cli --bookmarks` | Shows your bookmarks (open or remove them) |
| `python -m src.cli --continuous-searches` | Shows your continuous searches, their new alerts and latest results (view or remove them) |
| `python -m src.cli --settings` | Opens the settings menu (edit, save or cancel) |

> `GUI` is the keyword that launches the interface, and it is case-insensitive — `gui`, `Gui` and `GUI` all work.

> 💡 **Tip — be specific for accurate results.** To get the most out of ShopWise2, always be as specific as possible with the product name. Instead of something generic like `iphone`, `samsung` or `phone`, search for the exact model — for example `samsung s24` or `iphone 17`. ShopWise2 scores offers by comparing the **same product** across different sellers and stores; a vague name can make it compare different products against each other, which leads to misleading results.

---

### Using the GUI

| Area | What you can do |
| ---- | --------------- |
| **Search bar** | Type a product and press **Search** (or Enter). A search made in the last 24 hours shows its cached results instantly. |
| **Continues Search** button | Enabled while search results are shown: adds the displayed search to the left sidebar and starts searching it in the background every hour. |
| **Result cards** | **View Offer** opens the product's store page; the **bookmark icon** bookmarks / un-bookmarks the product. |
| **Left sidebar** | The **ShopWise2** title, your **continuous searches** — click one to see its latest results, `×` removes it; a blue dot marks a search that found a cheaper product or a better deal — and the **⚙ Settings** button. |
| **Right sidebar** | Your **bookmarks** (collapsible with its bookmark button): **Open** opens the store page, the bookmark icon removes it. |
| **⚙ Settings** | Opens the [Settings](#settings) panel. |

---

### Using the CLI

After a search, the results table marks bookmarked products with a ★ and the prompt accepts:

| Input | Action |
| ----- | ------ |
| `<number>` | Open that product's store page in your browser |
| `b <number>` | Bookmark / un-bookmark that product |
| `c` | Make this search a continuous search (re-searched in the background every hour) |
| `s` | Search for another product |
| `q` | Quit |

Inside the menus:

| Menu | Inputs |
| ---- | ------ |
| `--bookmarks` | `<number>` open the store page · `r <number>` remove the bookmark · `q` back |
| `--continuous-searches` | `<number>` show its latest results · `r <number>` remove the search · `q` back |
| `--settings` | `<number> <value>` change a setting (e.g. `1 20`, `3 no`, `4 none`) · `d` restore defaults · `s` save · `c` cancel |

When the background service has found something new, every CLI run starts with a line telling you how many new alerts are waiting.

---

### Command-Line Reference

```
usage: python -m src.cli [-h] [--max-products N] [--max-search N] [-g] [--max-pages N] [--http-per-store N] [-b N] [-r SECONDS] [-p SECONDS] [-v]
                         [-c FACTOR] [--min-factor FACTOR] [--max-factor FACTOR] [--bookmarks] [--continuous-searches] [--settings]
                         [PRODUCT_NAME ...]

ShopWise2 - search a product across stores and compare results.

positional arguments:
  PRODUCT_NAME          name of the product to search for (quotes are optional for multiple words); use the keyword GUI instead to open the
                        graphical interface

options:
  -h, --help            show this help message and exit
  --max-products N      maximum number of products to return
  --max-search N        maximum number of search results to consider
  -g, --get-reviews     also fetch product reviews
  --max-pages N         maximum number of result pages to scan per store
  --http-per-store N    number of concurrent HTTP requests per store
  -b, --browser-tabs N  number of browser tabs to use
  -r, --request-timeout SECONDS
                        timeout for each request, in seconds
  -p, --product-time-limit SECONDS
                        time limit for processing a single product, in seconds
  -v, --verbose         enable verbose output
  -c, --cluster FACTOR  price gap (x) that starts a new price cluster (default: 1.5)
  --min-factor FACTOR   keep clusters priced above this x the main cluster median (default: 0.45)
  --max-factor FACTOR   keep clusters priced below this x the main cluster median (default: 2.2)

ShopWise2 menus:
  --bookmarks           show the bookmarked products (open or remove them)
  --continuous-searches
                        show the continues searches and their alerts (view, remove)
  --settings            edit the settings (saved in the database, used by the GUI too)
```

> A product name is required unless one of the ShopWise2 menus is opened. Options given on the command line apply to that run only and take priority over the saved settings.

### Examples

```bash
# Search for an iPhone 15 in the terminal (CLI mode)
python -m src.cli iphone 15

# Open the graphical user interface (case-insensitive keyword)
python -m src.cli GUI

# Get up to 10 products per store and fetch their reviews (CLI mode)
python -m src.cli "gaming mouse" --max-products 10 -g

# Scan up to 3 pages per store with 4 browser tabs and a 20s request timeout
python -m src.cli laptop --max-pages 3 -b 4 -r 20 -v

# Tune the price-cluster logic (gap factor, min/max keep factors)
python -m src.cli "huawei matepad 12x" -c 2.0 --min-factor 0.5 --max-factor 3.0

# ShopWise2 menus
python -m src.cli --bookmarks
python -m src.cli --continuous-searches
python -m src.cli --settings
```

> Product names with spaces can be written with or without quotes — `iphone 15` and `"iphone 15"` are equivalent.

---

## Settings

Every value of [`src/core/settings.py`](src/core/settings.py) can be edited from the **⚙ Settings** panel (GUI) or `python -m src.cli --settings` (CLI). **Save** stores your edits in the Settings part of the database and applies them immediately; **Cancel** discards them; **Restore defaults** fills in the default values (still needs Save). On every start, ShopWise2 loads the saved settings — a setting that was never edited uses its default.

| Setting | Default | Description |
| ------- | ------- | ----------- |
| Products per store | 30 | Maximum products read from each store (no limit = every product found on the listing page) |
| Search results | 7 | Maximum results taken from a search engine query |
| Read reviews | yes | Read customer reviews (turn off for the fastest searches) |
| Review pages per product | 3 | Review pages read per product (no limit = all of them) |
| Downloads per store | 6 | Downloads at the same time on one store |
| Browser tabs | 4 | Browser tabs running at the same time |
| Request timeout | 20 s | Seconds allowed for one download |
| Review time per product | 20 s | Seconds allowed for reading one product's reviews |
| Search time limit | 240 s | Seconds allowed for a whole search before the results collected so far are shown |
| Verbose output | no | Print every product and step while searching |
| Price cluster gap | 1.5 | A price jump larger than this factor starts a new price cluster |
| Keep clusters above (x median) | 0.45 | Cheaper price clusters are removed (accessories) |
| Keep clusters below (x median) | 2.2 | Pricier price clusters are removed |
| Continues search interval | 3600 s | How often the background service re-runs every continuous search (every hour) |
| Cache lifetime | 86400 s | How long a search that is not a continuous search stays cached (24 hours) |
| GUI refresh interval | 30 s | How often the open app picks up the results and alerts of the background service |

---

## How Products Are Scored

Every product that survives the relevance and price-cluster filters earns a continuous **value score**:

1. **Price ratio** — the product's price divided by the cheapest offer in the dominant price cluster (1.0 = cheapest). Offers from nearby clusters (other storage sizes or variants) are treated as twice the price, so they cannot outrank the real product.
2. **Rating quality** — a **Wilson lower-bound** score of the star rating. This is the standard way to rank rated items: a 5.0★ with 1 review scores far below a 4.7★ with 5000 reviews, so unreliable ratings can never win. Products without a rating get a neutral quality floor and are then ranked purely by price.
3. **Review sentiment penalty** — reviews are translated to English and each one is classified (positive / neutral / mildly negative / severely negative); the average severity subtracts a small penalty from the value.

The final score is `value = rating quality ÷ price ratio − review penalty`, and the results are sorted from the highest value to the lowest.

The colors: 🥇 **gold** = best value, 🔵 **blue** = cheapest offer, 🔴 **red** = the five lowest scores, ⚪ white = everything in between.

For continuous searches, the **best deal** is the product with the highest value score and the **cheapest** is the product with the lowest price; a newly discovered product that beats either one triggers a notification.

---

## Supported Regions & Stores

ShopWise2 auto-detects your region and searches the major stores for it — including the US, Canada, Mexico, Brazil, the UK, Germany, France, Italy, Spain, the Netherlands, Turkey, Japan, China, South Korea, India, Australia, Saudi Arabia and many more (35+ regions, 150+ store domains in total).

The complete mapping lives in [`src/constants/constants.py`](src/constants/constants.py). If you want to add or remove stores for your region, edit the `STORES_BY_REGION` dictionary there.

---

## Team

| Member | Contribution |
| ------ | ------------ |
| **Muhammed Bekiroğlu** *(team lead)* | Project organization & task distribution; scraping and filtering engine (`constants`, `helpers`, `operations`, `data_acquisition`), settings system; ShopWise2 logic: database, continuous searches, background service & notifications, caching, bookmarks, settings panel and CLI features |
| **Ömer Ağaoğlu** | GUI architecture and components (PySide6), visual styling & UX; ShopWise2 saved (bookmark) sidebar cards and bookmark states |
| **Abdulrab Almusali** | Product rating algorithms; review translation utility; ShopWise2 Continues Search button and bookmark interactions |
| **Y.H.Y.M Bakr Raiyan** | Sentiment analysis (NLTK/VADER); project presentation; ShopWise2 sidebar history cards |
| **Bashir Alzoubi** | Presentation animations |
| **Abdulmalik Mahmoud Ahmed** | ShopWise2 left sidebar |

---

## License

ShopWise2 is licensed under the **Mozilla Public License 2.0** together with the **Additional Attribution Terms** set out in the [`LICENSE`](LICENSE) file. In short: you may use, modify, and distribute ShopWise2 — including in commercial products — but changes to ShopWise2's own files must be shared under the same license, and any software built on ShopWise2 must display the following credit:

> **Built on the open-source ShopWise2 project — Copyright (c) 2026 Muhammed Bekiroğlu and the ShopWise2 contributors.**
>
> **Original ShopWise2 repository:** [https://github.com/Mohamad1234567891/ShopWise2](https://github.com/Mohamad1234567891/ShopWise2)
>
> **Muhammed Bekiroğlu (ShopWise2 team leader and top contributor) YouTube channel:** [https://www.youtube.com/@ALShajaraComputerScienceInstit](https://www.youtube.com/@ALShajaraComputerScienceInstit)

See the [`LICENSE`](LICENSE) file for the full terms, including where these credits must appear (every README/documentation file, a credits or about screen in GUIs, and on every run of CLI applications) and how they apply to modified ShopWise2 files.
