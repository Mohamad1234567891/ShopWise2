"""
The fetching engine. Fetcher downloads pages with impersonated HTTP requests first and
falls back to a headless Playwright browser when a store blocks plain HTTP; per-store
and per-browser-tab concurrency is limited by slot managers, and safe_call bounds every
Playwright operation so a hung browser can never stall the run.
"""

import asyncio
import json
import sys
import time

from src.constants import constants, regex_constants
from src.core import settings
from src.core.data_acquisition import async_session, javascripts
from src.core.data_acquisition.async_slots_manager import AsyncSlotsManager
from src.helpers import http_helper
from src.operations import html_operations, url_operations

# Playwright's shutdown and launch can occasionally stall. Every close/launch
# below is bounded by these timeouts, so a stalled browser can never keep the
# app "loading" forever.
CLOSE_TIMEOUT = 10  # seconds allowed for closing the browser / HTTP session
BROWSER_START_TIMEOUT = 60  # seconds allowed for launching the browser
PAGE_CALL_TIMEOUT = (
    30  # seconds allowed for a single page operation (evaluate/content/new tab...)
)


async def safe_call(coro, timeout=PAGE_CALL_TIMEOUT):
    """Awaits a coroutine with a hard timeout and returns None on timeout/error.

    The installed Playwright version sends evaluate/content/new_page/close/
    cookies WITHOUT any default timeout, so a hung browser tab used to block
    the whole app forever. Every such call goes through here now."""
    try:
        return await asyncio.wait_for(coro, timeout=timeout)
    except Exception:
        return None


class Fetcher:
    """Fetches webpages from a URL using http requests, if an http request fails it
    launches a headless browser to try and fetch the webpage from, but it always tries
    http requests
    first as it is much faster.

    It always tries its best to hide that it is an automatic system and tries to trick
    anti-bots into making it think that this is a human"""

    def __init__(self):
        self.http_requestor = None
        self.playwright = self.browser = self.context = None
        # one Gate per store: HTTP_PER_STORE downloads at the same time
        self.store_slots_managers = {}
        self.tabs = AsyncSlotsManager(settings.BROWSER_TABS)
        self.browser_lock = asyncio.Lock()
        self.browser_failed = False
        self.browser_only = set()
        self.stats = {"http": 0, "browser": 0}

    async def __aenter__(self):
        session_class = async_session.get_async_session()
        if session_class is not None:
            # Trying to mimic google chrome's fingerprint, HTTP/2 headers, and
            # handshakes to trick anti-bots that this is a Chrome browser and that a
            # normal human is using it, preventing us from getting blocked
            self.http_requestor = session_class(
                impersonate="chrome", timeout=settings.REQUEST_TIMEOUT, max_clients=64
            )
        return self

    async def __aexit__(self, *exc):
        # Every close gets a hard timeout: a stalled shutdown must never
        # block the results from being shown.
        for closer in (self.context, self.browser):
            try:
                if closer:
                    await asyncio.wait_for(closer.close(), timeout=CLOSE_TIMEOUT)
            except Exception:
                pass
        if self.playwright:
            try:
                await asyncio.wait_for(self.playwright.stop(), timeout=CLOSE_TIMEOUT)
            except Exception:
                pass
        if self.http_requestor:
            try:
                await asyncio.wait_for(
                    self.http_requestor.close(), timeout=CLOSE_TIMEOUT
                )
            except Exception:
                pass

    def initiate_slot_manager_for_store(self, url):
        """Creates an AsyncSlotsManager Object for each url(store), if an object already
        exists for that url it will just return it"""

        domain = url_operations.get_domain_from_url(url)
        if domain not in self.store_slots_managers:
            self.store_slots_managers[domain] = AsyncSlotsManager(
                settings.HTTP_PER_STORE
            )
        return self.store_slots_managers[domain]

    async def get(self, url, referer=None, render_options=None, priority=constants.NOW):
        """Returns a webpage data from a URL like (html data, json data, etc.) as a
        dictionary, it uses the ultra-fast http requests to fetch the data, if the
           http request was blocked by an anti-bot, we would then proceed with mimicking
           Google Chrome using the 'curl_ciffi' library to bypass the anti-bot,
           this approach is slow, so we try http requests first.

        url: A string holding the url.

        referer: A string holding the URL of the previous page. In http header there is
            something that we call a 'referer' that holds a URL that tells the website
            the page
                 you where previously in before visiting this website. Many websites
                 including e-commerce websites checks the referer, if the referer was
                 empty some of them
                 assumes that this client is a bot and blocks it, so we can use it to
                 trick anti-bots into thinking this is a normal person.

        priority: An int value, we pass it to the use_slot function to start processing
            data when a slot is available.
        """

        domain = url_operations.get_domain_from_url(url)

        if self.http_requestor is None or domain in self.browser_only:
            return await self.fetch_data_through_browser(
                url, priority=priority, **(render_options or {})
            )  # fetching data using a browser (slow)

        page = await self.fetch_data_through_http_request(
            url, referer=referer, priority=priority
        )  # fetching data using an http request very fast

        dropped = page["status"] == 0 and "resolve host" not in (
            page.get("error") or ""
        )  # no successful connection happened, likely an anti-bot has blocked us
        if (page["blocked"] or dropped) and not self.browser_failed:
            if domain not in self.browser_only:
                if settings.VERBOSE:
                    print(
                        f"  [!] {domain} blocks plain HTTP requests -> using the browser for this store"
                    )
                # Adding this domain to the browser_only set so that the next time we
                # immediately use the browser
                self.browser_only.add(domain)

            data = await self.fetch_data_through_browser(
                url, priority=priority, **(render_options or {})
            )  # fetching data using a browser (slow)

            # if no html was returned(empty), we then return the page variable, because
            # page would hold an error like "403 forbidden" which is more useful than an
            # empty string
            return data if data["html"] else page

        return page

    async def fetch_data_through_http_request(
        self, url, referer=None, want_json=False, retries=1, priority=constants.NOW
    ):
        """Tries to fetch a webpage data using an http request, it returns a dictionary
        containing the webpage data of the dictionary it returns
        keys:{"html", "url", "status", "via", "json", "blocked", "error"}


        url: Holds the url of the webpage we want to fetch data from.

        referer: A string holding the URL of the previous page. In http header there is
            something that we call a 'referer' that holds a URL that tells the website
            the page
                 you where previously in before visiting this website. Many websites
                 including e-commerce websites checks the referer, if the referer was
                 empty some of them
                 assumes that this client is a bot and blocks it, so we can use it to
                 trick anti-bots into thinking this is a normal person.

        want_json: A boolean, determines whether the caller of this method wants json
            payloads or not.

        retries: Amount of times to retry the request if the first fails

        priority: the importance of this request, passed to the SlotsManager to know
            where to put it in the waiting list if it needs to.
        """

        headers = {"Accept-Language": "en-US,en;q=0.9"}

        if referer:
            headers["Referer"] = referer
        if want_json:
            headers["Accept"] = (
                "application/json, text/plain, */*"  # requests JSON Payloads rather
            )

        error = None
        for attempt in range(retries + 1):
            # The wait variable holds the amount of time we have to wait before retrying
            # to request, if you don't have a delay we risk being detected as a bot
            wait = 0.5 * (attempt + 1)

            # requesting a slot to start the fetching process, max is five slots, if no
            # slots available the fetching process will hold on, and it will get putten
            # in a waiting list
            async with self.initiate_slot_manager_for_store(url).use_slot(priority):
                try:
                    response = await self.http_requestor.get(
                        url, headers=headers, allow_redirects=True
                    )  # requesting the webpage and getting the response as a binary
                    self.stats["http"] += 1
                    html = html_operations.decode_body(
                        response.content, response.headers.get("content-type", "")
                    )  # decoding the binary into html

                    status = response.status_code
                    if (
                        status == 429 and attempt < retries
                    ):  # "too many requests": wait, then try again
                        retry_after = response.headers.get(
                            "retry-after", ""
                        )  # getting the time needed to wait
                        wait = (
                            min(float(retry_after), 10)
                            if retry_after.isdigit()
                            else 2 * (attempt + 1)
                        )

                    elif status < 500 or attempt == retries:
                        # If the code was less than 500 then that means that the request
                        # has either successfully returned the data of the webpage(code
                        # 200) or that, something wrong happened like the code 403 which
                        # means forbidden or 404 which means page not found etc. usually
                        # these indicates that an anti-bot is blocking us from accessing
                        # the webpage, but whether it the page data was given to us
                        # successfully or not we will return that data, and the caller
                        # of this function will deal with that data accordingly.

                        return {
                            "html": html,
                            "url": str(response.url),
                            "status": status,
                            "via": "http",
                            "json": [],
                            "blocked": http_helper.looks_blocked(status, html),
                        }

                except Exception as e:  # timeout, DNS, connection reset...
                    error = str(e)

                    # if the string 'resolve host' was in the error, this means that we
                    # could not find the DNS IP address, in that case thre is no point
                    # of trying again so we break out of the loop
                    if "resolve host" in error:
                        break

            await asyncio.sleep(wait)

        return {
            "html": "",
            "url": url,
            "status": 0,
            "via": "http",
            "json": [],
            "blocked": False,
            "error": error,
        }

    async def start_browser(self):
        """Starts a headless browser using parameters that would hide that this is an
        automatic system"""

        async with self.browser_lock:
            # Checks if there is already a browser(meaning a browser instance is already
            # running) or if a browser already failed before if one of these was true
            # then it would return True meaning an instance is already running, or false
            # meaning there is something wrong the browser instances are failing.
            if self.browser or self.browser_failed:
                return self.browser is not None
            try:
                if settings.VERBOSE:
                    print("[*] Starting the browser")
                from playwright.async_api import async_playwright

                self.playwright = await asyncio.wait_for(
                    async_playwright().start(), timeout=BROWSER_START_TIMEOUT
                )

                # Setting the flags for the browser so that it acts like a normal
                # browser to baypass anti-bots
                # --disable-blink-features=AutomationControlled -> hide all automation
                # flags.
                # --no-sandbox -> sometimes a sandbox causes a headless browser to
                # crash, therefore we disable it.
                # --disable-dev-shm-usage -> when the shared-memory is exhausted a
                # headless browser usually crashes, so we are telling it not to use
                # shared-memory to prevent any crashes.
                args = [
                    "--disable-blink-features=AutomationControlled",
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                ]

                # full Chromium in "new headless" mode looks like a normal browser to
                # websites
                try:
                    self.browser = await asyncio.wait_for(
                        self.playwright.chromium.launch(
                            headless=True, channel="chromium", args=args
                        ),
                        timeout=BROWSER_START_TIMEOUT,
                    )
                except Exception:
                    # if there is no chromium on the system, we run the bundled version
                    # with playwright
                    self.browser = await asyncio.wait_for(
                        self.playwright.chromium.launch(headless=True, args=args),
                        timeout=BROWSER_START_TIMEOUT,
                    )

                major = self.browser.version.split(".")[
                    0
                ]  # extracting the major version of the browser

                system = {
                    "darwin": "Macintosh; Intel Mac OS X 10_15_7",
                    "win32": "Windows NT 10.0; Win64; x64",
                }

                system_info = (
                    f"Mozilla/5.0 ({system.get(sys.platform, 'X11; Linux x86_64')}) AppleWebKit/537.36 "
                    f"(KHTML, like Gecko) Chrome/{major}.0.0.0 Safari/537.36"
                )

                self.context = await safe_call(
                    self.browser.new_context(
                        user_agent=system_info,
                        locale="en-US",
                        viewport={"width": 1366, "height": 900},
                    ),
                    BROWSER_START_TIMEOUT,
                )
                if self.context is None:
                    raise RuntimeError("creating the browser context timed out")

                # Injecting a javascript lambda function to the webpage before it loads,
                # that overwrites the navigator.webdriver and make it return undefined
                # instead of true. The navigator.webdriver detects automation software
                # and returns true when it detects that.
                await safe_call(
                    self.context.add_init_script(
                        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                    ),
                    10,
                )

                # Intercepting heavy media(videos, fonts, etc.), and tracker
                # software(Google Analytics, Facebook pixels, etc.), so that the page is
                # loaded faster
                await safe_call(
                    self.context.route(
                        regex_constants.HEAVY_RE, lambda route: route.abort()
                    ),
                    10,
                )
                await safe_call(
                    self.context.route(
                        regex_constants.TRACKER_RE, lambda route: route.abort()
                    ),
                    10,
                )
                return True

            except Exception as e:
                self.browser_failed = True
                print(
                    f"[!] The browser could not start ({e}). Run: playwright install chromium"
                )
                return False

    async def fetch_data_through_browser(
        self, url, navigate=True, open_reviews=False, priority=constants.NOW
    ):
        """Starts a headless browser, opens the page from the url, and extracts the page
        data. it returns a dictionary containing the webpage data of the dictionary it
        returns
        keys:{"html", "url", "status", "via", "json", "blocked", "error"}


        url: Holds the url of the webpage we want to fetch data from.

        navigate: A boolean variable that indicates we want navigation through the
            webpage

        open_reviews: A boolean variable that indicates if we want it to open the review
            section of a product

        priority: the importance of this request, passed to the SlotsManager to know
            where to put it in the waiting list if it needs to.
        """

        if not await self.start_browser():
            return {
                "html": "",
                "url": url,
                "status": 0,
                "via": "browser",
                "json": [],
                "blocked": False,
            }

        async with self.tabs.use_slot(priority):
            try:
                page = await safe_call(self.context.new_page(), PAGE_CALL_TIMEOUT)
                if page is None:
                    return {
                        "html": "",
                        "url": url,
                        "status": 0,
                        "via": "browser",
                        "json": [],
                        "blocked": False,
                        "error": "opening a browser tab timed out",
                    }
            except Exception as e:  # the browser crashed or was closed
                return {
                    "html": "",
                    "url": url,
                    "status": 0,
                    "via": "browser",
                    "json": [],
                    "blocked": False,
                    "error": str(e),
                }

            captured, pending, inflight = [], [], {}

            async def keep_json(response):
                try:
                    body = await response.text()
                    if 20 < len(body) < 10_000_000:
                        captured.append(
                            {
                                "url": response.url,
                                "method": response.request.method,
                                "data": json.loads(body),
                            }
                        )
                except Exception:
                    pass

            def on_response(response):
                if (
                    len(pending) < 150
                    and response.request.resource_type in ("xhr", "fetch")
                    and "json" in (response.headers.get("content-type") or "")
                ):
                    pending.append(
                        asyncio.ensure_future(keep_json(response))
                    )  # running the keep_json method

            def on_request(request):
                inflight[request] = time.perf_counter()

            page.on("response", on_response)
            page.on("request", on_request)
            page.on("requestfinished", lambda request: inflight.pop(request, None))
            page.on("requestfailed", lambda request: inflight.pop(request, None))

            try:
                response = await page.goto(
                    url,
                    wait_until="domcontentloaded",
                    timeout=(settings.REQUEST_TIMEOUT + 10) * 1000,
                )

                status = response.status if response else 0

                await self.load_all_page_elements(
                    page, inflight, navigate, open_reviews
                )
                html = await self.content(page)

                for _ in range(5):  # letting JavaScript challenges clear by themselves
                    if not http_helper.looks_blocked(status, html):
                        break
                    await page.wait_for_timeout(2000)
                    html = await self.content(page)
                    if not http_helper.looks_blocked(200, html):
                        status = 200
                        await self.load_all_page_elements(
                            page, inflight, navigate, open_reviews
                        )
                        html = await self.content(page)

                if pending:
                    await asyncio.wait(pending, timeout=3)
                self.stats["browser"] += 1

                if (
                    not http_helper.looks_blocked(status, html)
                    and self.http_requestor is not None
                ):
                    # we extract all cookies generated by the browser to share with the
                    # http request, so that future requests is done with http requests
                    # as it is faster
                    for cookie in await safe_call(self.context.cookies(), 10) or []:
                        self.http_requestor.cookies.set(
                            cookie["name"],
                            cookie["value"],
                            domain=cookie.get("domain", ""),
                            path=cookie.get("path", "/"),
                        )

                return {
                    "html": html,
                    "url": page.url,
                    "status": status,
                    "via": "browser",
                    "json": captured,
                    "blocked": http_helper.looks_blocked(status, html),
                }

            except Exception as e:
                return {
                    "html": "",
                    "url": url,
                    "status": 0,
                    "via": "browser",
                    "json": captured,
                    "blocked": False,
                    "error": str(e),
                }

            finally:
                await safe_call(page.close(), 10)

    @staticmethod
    async def wait_until_page_loads(page, inflight, max_seconds, quiet_seconds=0.5):
        """Makes the program wait for a page to load before attempting to do any
        processes on it, while taking the precautions not to wait forever, in case a
        page never loads.

        page: The page we want to wait for it to load

        inflight: A dictionary that tracks the currently active network requests that is
            in progress

        max_seconds: Maximum seconds we can wait for the page to load, before
            considering that something has gone wrong

        quiet_seconds: The required duration that the page has to stay stable in(network
            activity stops, and No Document Object Model(DOM) changes), to consider the
            page has loaded
                      successfully.
        """

        end, last, quiet_since, idle_since = (
            time.perf_counter() + max_seconds,
            -1,
            None,
            None,
        )
        while True:
            count = await safe_call(
                page.evaluate(javascripts.COUNT_JS), PAGE_CALL_TIMEOUT
            )
            if (
                count is None
            ):  # the page is navigating and changing (it is still loading)
                return

            now = time.perf_counter()

            busy = any(now - started < 4.0 for started in inflight.values())

            idle_since = None if busy else (idle_since or now)
            quiet_since = None if (busy or count != last) else (quiet_since or now)

            # if the page is quiet for a time peroid more that what is allowed, or the
            # time to process took more than what is allowed, or the page has been idle
            # for more than 1 second then we exit the function, because it is likely
            # that this will go on forever, as either we got blocked, lost internet
            # connection, or there is something wrong with the server
            if (
                (quiet_since and now - quiet_since >= quiet_seconds)
                or now >= end
                or (idle_since and now - idle_since >= 1.0)
            ):
                return

            last = count
            await asyncio.sleep(0.1)  # pausing for 100ms

    async def load_all_page_elements(self, page, inflight, scroll, open_reviews):
        """Loads everything in page including the lazy-loaded content, by scrolling down
        the page, and clicking teh more buttons

        page: The page we want to load its contents.

        inflight: A dictionary that tracks the currently active network requests that is
            in progress.

        scroll: A boolean that indicates whether we want to scroll through the page or
            not.

        open_reviews: A boolean that indicates whether we want to attempt to open the
            reviews section of the product webpage.
        """

        await self.wait_until_page_loads(page, inflight, 5.0)
        try:
            # Some websites do not load everything at once, it loads only parts of the
            # page, once you scroll it loads more, to we try to scroll through the page
            # to load everything
            if scroll:
                await safe_call(page.evaluate(javascripts.SCROLL_JS), PAGE_CALL_TIMEOUT)
                await self.wait_until_page_loads(
                    page, inflight, 3.0, 0.4
                )  # wait until everything loads(after scrolling)

            # Usually Reviews are not loaded with the page, they would load when a user
            # click on a 'see reviews' button or a similar button, here we try to load
            # the reviews
            if open_reviews and settings.GET_REVIEWS:
                clicked = await safe_call(
                    page.evaluate(
                        javascripts.CLICK_REVIEW_TAB_JS, javascripts.REVIEW_WORDS_JS
                    ),
                    PAGE_CALL_TIMEOUT,
                )

                if clicked:
                    await self.wait_until_page_loads(page, inflight, 4.0, 0.7)

                # Trying to find a more reviews button to click
                for _ in range(settings.MAX_REVIEW_PAGES or 30):
                    before_clicking = await safe_call(
                        page.evaluate(
                            javascripts.CLICK_MORE_REVIEWS_JS,
                            javascripts.REVIEW_WORDS_JS,
                        ),
                        PAGE_CALL_TIMEOUT,
                    )

                    if (
                        before_clicking is None or before_clicking < 0
                    ):  # no button to click, or the tab stopped responding
                        break

                    clicked = True
                    await self.wait_until_page_loads(page, inflight, 4.0, 0.6)

                    # if the page elements state was less than or equal to the
                    # before_clicking variable then that means that the button we
                    # clicked did nothing
                    current_count = await safe_call(
                        page.evaluate(javascripts.COUNT_JS), PAGE_CALL_TIMEOUT
                    )
                    if current_count is None or current_count <= before_clicking:
                        break

                if clicked:
                    # if the button is successffully clicked, we scroll to the button of
                    # the page to make sure that everything is loaded.
                    await safe_call(
                        page.evaluate(
                            "window.scrollTo(0, document.documentElement.scrollHeight)"
                        ),
                        PAGE_CALL_TIMEOUT,
                    )
                    await self.wait_until_page_loads(page, inflight, 2.0, 0.4)

        except Exception:
            pass

    @staticmethod
    async def content(page):
        """Outputs the Page content

        page: The page we want to output its content.
        """

        # if getting the page content fails we wait a little bit(5 seconds) for the page
        # to load and then retry, if it fails three times we return an empty string
        for _ in range(3):
            html = await safe_call(page.content(), PAGE_CALL_TIMEOUT)
            if html is not None:
                return html

            await safe_call(page.wait_for_load_state("domcontentloaded"), 10)

        return ""
