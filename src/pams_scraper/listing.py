"""Task 1: Scrape award listings from the PAMS search page."""

import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.async_api import Page, async_playwright

from .config import (
    CHECKPOINT_FILE,
    MAX_RETRIES,
    NAVIGATION_TIMEOUT,
    PAGE_WAIT_TIMEOUT,
    RETRY_DELAY,
    SEARCH_URL,
    SELECTORS,
)
from .csv_io import load_checkpoint, save_checkpoint, write_awards_csv
from .url_parse import extract_url_from_onclick

logger = logging.getLogger(__name__)


async def extract_row_data(page: Page, row_locator) -> Optional[Dict[str, Any]]:
    """
    Extract data from a single table row.
    
    Args:
        page: Playwright page object
        row_locator: Locator for the row element
        
    Returns:
        Dictionary with award data or None on failure
    """
    try:
        cells = row_locator.locator("td")
        cell_count = await cells.count()
        
        if cell_count < 6:
            logger.warning(f"Row has only {cell_count} cells, skipping")
            return None
        
        # Extract basic fields from cells
        # Cell 0: Expand/Collapse button
        # Cell 1: Award Number
        # Cell 2: Title
        # Cell 3: Institution
        # Cell 4: PI
        # Cell 5: Action Type
        # Cell 6: Options (contains View Abstract link or menu)
        
        award_number = await cells.nth(1).inner_text()
        award_number = award_number.strip()
        
        title = await cells.nth(2).inner_text()
        title = title.strip()
        
        institution = await cells.nth(3).inner_text()
        institution = institution.strip()
        
        pi = await cells.nth(4).inner_text()
        pi = pi.strip()
        
        action_type = await cells.nth(5).inner_text()
        action_type = action_type.strip()
        
        # Extract Public Abstract URL from Options cell
        options_cell = cells.nth(6)
        public_abstract_url = await extract_abstract_url(page, options_cell)
        
        if not public_abstract_url:
            logger.warning(f"No abstract URL found for award {award_number}")
        
        return {
            "award_number": award_number,
            "title": title,
            "institution": institution,
            "pi": pi,
            "action_type": action_type,
            "public_abstract_url": public_abstract_url or "",
        }
    except Exception as e:
        logger.error(f"Error extracting row data: {e}")
        return None


async def extract_abstract_url(page: Page, options_cell) -> Optional[str]:
    """
    Extract the Public Abstract URL from the Options cell.
    
    Tries two paths:
    1. Direct "View Abstract" link in the cell
    2. "View more options" menu that reveals the link
    
    Args:
        page: Playwright page object
        options_cell: Locator for the options cell
        
    Returns:
        Normalized abstract URL or None
    """
    # Fast path: check for direct "View Abstract" link
    view_abstract_links = options_cell.locator(SELECTORS["view_abstract_link"])
    if await view_abstract_links.count() > 0:
        href = await view_abstract_links.first.get_attribute("href")
        if href:
            url = extract_url_from_onclick(href)
            if url:
                return url
    
    # Menu path: click "View more options" to reveal the link
    view_more_links = options_cell.locator(SELECTORS["view_more_options"])
    if await view_more_links.count() > 0:
        try:
            # Click the menu trigger
            await view_more_links.first.click(timeout=5000)
            
            # Wait a bit for menu to appear
            await page.wait_for_timeout(500)
            
            # Look for the View Abstract link in the now-visible menu
            # The menu items appear as child elements
            menu_abstract_links = options_cell.locator(SELECTORS["view_abstract_link"])
            if await menu_abstract_links.count() > 0:
                href = await menu_abstract_links.first.get_attribute("href")
                # Close menu by pressing Escape
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(200)
                
                if href:
                    url = extract_url_from_onclick(href)
                    if url:
                        return url
            else:
                # Close menu
                await page.keyboard.press("Escape")
                await page.wait_for_timeout(200)
        except Exception as e:
            logger.debug(f"Error extracting from menu: {e}")
            # Try to close menu anyway
            try:
                await page.keyboard.press("Escape")
            except:
                pass
    
    return None


async def scrape_current_page(page: Page) -> List[Dict[str, Any]]:
    """
    Scrape all rows from the current page.
    
    Args:
        page: Playwright page object
        
    Returns:
        List of award dictionaries
    """
    awards = []
    
    # Wait for grid to be visible
    await page.wait_for_selector(SELECTORS["grid_table"], timeout=PAGE_WAIT_TIMEOUT)
    
    # Get all data rows (excluding header and filter rows)
    rows = page.locator(SELECTORS["grid_rows"])
    row_count = await rows.count()
    
    logger.info(f"Found {row_count} rows on current page")
    
    for i in range(row_count):
        row = rows.nth(i)
        award_data = await extract_row_data(page, row)
        if award_data:
            awards.append(award_data)
            logger.debug(f"Extracted: {award_data['award_number']}")
    
    return awards


async def has_next_page(page: Page) -> bool:
    """
    Check if there's a next page available.
    
    Args:
        page: Playwright page object
        
    Returns:
        True if next page button is enabled
    """
    next_buttons = page.locator(SELECTORS["next_button"])
    if await next_buttons.count() == 0:
        return False
    
    # Check if button is disabled
    is_disabled = await next_buttons.first.is_disabled()
    return not is_disabled


async def click_next_page(page: Page) -> bool:
    """
    Click the next page button and wait for the page to update.
    
    Args:
        page: Playwright page object
        
    Returns:
        True if successful, False otherwise
    """
    try:
        # Get the first row's award number before clicking
        first_row_award_before = None
        first_award_locator = page.locator(SELECTORS["first_row_award"])
        if await first_award_locator.count() > 0:
            first_row_award_before = await first_award_locator.first.inner_text()
            first_row_award_before = first_row_award_before.strip()
        
        # Click next
        next_button = page.locator(SELECTORS["next_button"]).first
        await next_button.click()
        
        # Wait for the page to change by checking if the first award number changed
        if first_row_award_before:
            for attempt in range(30):  # Up to 60 seconds (30 * 2s)
                await page.wait_for_timeout(2000)
                
                if await first_award_locator.count() > 0:
                    current_first = await first_award_locator.first.inner_text()
                    current_first = current_first.strip()
                    
                    if current_first != first_row_award_before:
                        logger.info(f"Page changed: {first_row_award_before} -> {current_first}")
                        return True
            
            logger.warning("Timeout waiting for page to change")
            return False
        else:
            # Fallback: just wait a bit
            await page.wait_for_timeout(3000)
            return True
            
    except Exception as e:
        logger.error(f"Error clicking next page: {e}")
        return False


async def scrape_all_listings(
    headless: bool = True,
    resume: bool = False,
    output_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Scrape all award listings across all pages.
    
    Args:
        headless: Whether to run browser in headless mode
        resume: Whether to resume from checkpoint
        output_path: Path to output CSV file
        
    Returns:
        List of all award dictionaries
    """
    all_awards = []
    start_page = 0
    
    # Load checkpoint if resuming
    if resume:
        checkpoint = load_checkpoint(CHECKPOINT_FILE)
        if checkpoint:
            start_page = checkpoint.get("last_page", 0)
            logger.info(f"Resuming from page {start_page}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()
        
        try:
            # Navigate to search page
            logger.info(f"Navigating to {SEARCH_URL}")
            await page.goto(SEARCH_URL, timeout=NAVIGATION_TIMEOUT, wait_until="networkidle")
            
            # Click search button (AJAX postback, don't wait for navigation)
            search_button = page.locator(SELECTORS["search_button"])
            await search_button.click(no_wait_after=True)
            logger.info("Clicked search button")
            
            # Wait for results to load
            await page.wait_for_selector(SELECTORS["grid_table"], timeout=PAGE_WAIT_TIMEOUT)
            logger.info("Results loaded")
            
            # Skip to start page if resuming
            for skip_page in range(start_page):
                logger.info(f"Skipping to page {skip_page + 1}...")
                if not await click_next_page(page):
                    logger.error("Failed to skip to resume page")
                    break
            
            # Scrape pages
            current_page = start_page
            while True:
                logger.info(f"Scraping page {current_page + 1}")
                
                page_awards = await scrape_current_page(page)
                all_awards.extend(page_awards)
                
                logger.info(f"Collected {len(page_awards)} awards from page {current_page + 1} (total: {len(all_awards)})")
                
                # Save checkpoint
                save_checkpoint({
                    "last_page": current_page,
                    "total_awards": len(all_awards),
                    "timestamp": time.time(),
                }, CHECKPOINT_FILE)
                
                # Write intermediate results if output path provided
                if output_path and page_awards:
                    append = current_page > 0 or resume
                    write_awards_csv(page_awards, output_path, append=append)
                
                # Check for next page
                if not await has_next_page(page):
                    logger.info("No more pages")
                    break
                
                # Click next and continue
                if not await click_next_page(page):
                    logger.warning("Failed to navigate to next page, stopping")
                    break
                
                current_page += 1
            
            logger.info(f"Scraping complete. Total awards collected: {len(all_awards)}")
            
        finally:
            await browser.close()
    
    return all_awards
