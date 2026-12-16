# Contribution Report

**Name:** Abdulrab Almusali\
**Student ID:** 2409115801\
**Project:** ShopWise2

## Contribution Summary

I contributed to the ShopWise2 project by implementing user-interface
elements and interaction entry points for the search bar and product
cards.

## 1. Search Bar --- `search_bar.py`

-   Added a **Continue Search** button beside the search controls.
-   Connected the button to the `continuous_click()` callback.
-   Implemented the UI-side callback entry point for the
    continuous-search functionality.

## 2. Product Card --- `card.py`

-   Added a clickable bookmark control to product cards.
-   Implemented bookmark toggle behavior and visual states:
    -   Not bookmarked: black bookmark icon.
    -   Hover while not bookmarked: light-blue icon.
    -   Bookmarked: filled blue bookmark icon.
    -   Hover while bookmarked: red filled icon to indicate the remove
        action.
    -   Clicking again removes the bookmark and restores the
        unbookmarked state.
-   Added visual feedback animations:
    -   A sparkle effect when bookmarking a product.
    -   A shrink-and-restore animation when removing a bookmark.
    -   Hover and click size animations for the bookmark control.
-   Connected the bookmark interaction to the `bookmark_click()`
    callback.

## 3. Scope of My Work

My contribution focused on the UI components and their callback entry
points. It does not claim ownership of database persistence, background
search processing, notifications, or other backend functionality.

## Files Updated

-   `src/gui/components/search_bar.py`
-   `src/gui/components/card.py`

## Summary

My work adds the Continue Search button to the search bar and
interactive bookmark functionality to product cards, including the
requested visual states and animations.
