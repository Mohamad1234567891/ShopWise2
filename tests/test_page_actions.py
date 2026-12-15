"""The browser page actions (Python + Playwright) on a local test page."""

import asyncio
import unittest

from helpers import PROJECT_ROOT  # noqa: F401  (makes 'src' importable)

from src.core.data_acquisition import page_actions

# A long page with a closed reviews section and a "more reviews" link inside a
# review container. Plain HTML: the browser itself handles <details>.
PAGE = """
<html><body style="margin:0">
  <div style="height:5000px">product</div>
  <details id="reviews-section"><summary>Reviews (12)</summary>
    <div class="product-reviews"><p>Great cable</p>
      <a href="#page-2" id="more">Show more</a>
    </div>
  </details>
  <button>Write a review</button>
  <div id="bottom">end</div>
</body></html>
"""


async def run_actions():
    from playwright.async_api import async_playwright

    results = {}
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1000, "height": 800})
        await page.set_content(PAGE)

        results["count"] = await page_actions.count_elements(page)
        await page_actions.scroll_through(page)
        box = await page.locator("#bottom").bounding_box()
        results["bottom_visible"] = box is not None and box["y"] < 800

        results["opened"] = await page_actions.click_review_tab(page)
        results["open_attribute"] = await page.locator("#reviews-section").get_attribute(
            "open"
        )
        results["opened_again"] = await page_actions.click_review_tab(page)
        results["more"] = await page_actions.click_more_reviews(page)
        results["url"] = page.url
        await browser.close()
    return results


class PageActionTests(unittest.TestCase):
    def test_actions(self):
        results = asyncio.run(run_actions())
        self.assertGreater(results["count"], 5)
        self.assertTrue(results["bottom_visible"])
        self.assertTrue(results["opened"])
        self.assertIsNotNone(results["open_attribute"])
        self.assertFalse(results["opened_again"])  # already open: left alone
        self.assertGreater(results["more"], 0)  # element count before the click
        self.assertTrue(results["url"].endswith("#page-2"))


if __name__ == "__main__":
    unittest.main()
