"""Task 2: Scrape detailed award information from Public Abstract pages."""

import asyncio
import logging
import random
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from playwright.async_api import Page, async_playwright

from .config import (
    CHECKPOINT_FILE,
    DETAIL_CONCURRENCY,
    DETAIL_DELAY_MAX,
    DETAIL_DELAY_MIN,
    LOGS_DIR,
    MAX_RETRIES,
    NAVIGATION_TIMEOUT,
    RETRY_DELAY,
)
from .csv_io import load_checkpoint, save_checkpoint, write_details_csv

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """Clean and normalize text."""
    if not text:
        return ""
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


async def expand_title_if_needed(page: Page) -> None:
    """
    Click '+ View More' if present to expand the full award title.
    
    Args:
        page: Playwright page object
    """
    try:
        view_more = page.locator("a:has-text('+ View More')")
        if await view_more.count() > 0:
            await view_more.first.click(timeout=5000)
            # Wait for expansion
            await page.wait_for_timeout(500)
            logger.debug("Expanded title")
    except Exception as e:
        logger.debug(f"No title expansion needed or failed: {e}")


async def extract_detail_fields(page: Page, url: str) -> Dict[str, Any]:
    """
    Extract all detail fields from a Public Abstract page.
    
    Args:
        page: Playwright page object
        url: The page URL
        
    Returns:
        Dictionary with extracted fields
    """
    data = {
        "award_number": "",
        "title": "",
        "award_status": "",
        "institution": "",
        "uei": "",
        "duns": "",
        "most_recent_award_date": "",
        "num_support_periods": "",
        "pm": "",
        "current_budget_period": "",
        "current_project_period": "",
        "pi": "",
        "supplement_budget_period": "",
        "public_abstract": "",
        "public_abstract_url": url,
    }
    
    try:
        # Expand title if truncated
        await expand_title_if_needed(page)
        
        # Extract award number and title from heading
        heading = page.locator("h3").first
        if await heading.count() > 0:
            heading_text = await heading.inner_text()
            heading_text = clean_text(heading_text)
            
            # Format: "DE-SC0025817: Collaboration to Introduce..."
            if ":" in heading_text:
                parts = heading_text.split(":", 1)
                data["award_number"] = clean_text(parts[0])
                data["title"] = clean_text(parts[1])
            else:
                data["title"] = heading_text
        
        # Extract award status - it's in a generic div after the heading
        # The format is: <div>Award Status: Active</div>
        # Look for text content containing "Award Status:"
        page_content = await page.content()
        import re
        status_match = re.search(r'Award Status:\s*([^\n<]+)', page_content)
        if status_match:
            data["award_status"] = clean_text(status_match.group(1))
        
        # Extract list items (institution, dates, PM, PI, etc.)
        list_items = page.locator("ul li, li")
        for i in range(await list_items.count()):
            item = list_items.nth(i)
            item_text = await item.inner_text()
            item_text = clean_text(item_text)
            
            # Parse based on prefix
            if item_text.startswith("Institution:"):
                data["institution"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("UEI:"):
                data["uei"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("DUNS:"):
                data["duns"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("Most Recent Award Date:"):
                data["most_recent_award_date"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("Number of Support Periods:"):
                data["num_support_periods"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("PM:"):
                data["pm"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("Current Budget Period:"):
                data["current_budget_period"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("Current Project Period:"):
                data["current_project_period"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("PI:"):
                data["pi"] = clean_text(item_text.split(":", 1)[1])
            elif item_text.startswith("Supplement Budget Period:"):
                data["supplement_budget_period"] = clean_text(item_text.split(":", 1)[1])
        
        # Extract public abstract text
        # Look for the "Public Abstract" heading, then get the following table/content
        abstract_heading = page.locator("h2:has-text('Public Abstract')")
        if await abstract_heading.count() > 0:
            # The abstract content is in a table following the heading
            # Get all text after the heading
            abstract_container = page.locator("table").last
            if await abstract_container.count() > 0:
                abstract_text = await abstract_container.inner_text()
                data["public_abstract"] = clean_text(abstract_text)
        
    except Exception as e:
        logger.error(f"Error extracting fields from {url}: {e}")
    
    return data


async def scrape_detail_page(
    url: str,
    browser,
    retry_count: int = 0,
) -> Optional[Dict[str, Any]]:
    """
    Scrape a single Public Abstract detail page.
    
    Args:
        url: The page URL
        browser: Playwright browser instance
        retry_count: Current retry attempt
        
    Returns:
        Dictionary with detail fields or None on failure
    """
    if not url:
        return None
    
    page = None
    try:
        page = await browser.new_page()
        
        logger.debug(f"Navigating to {url}")
        await page.goto(url, timeout=NAVIGATION_TIMEOUT, wait_until="domcontentloaded")
        
        # Wait for main content
        await page.wait_for_selector("h3", timeout=10000)
        
        # Extract data
        data = await extract_detail_fields(page, url)
        
        logger.info(f"Scraped details for {data.get('award_number', 'unknown')}")
        
        return data
        
    except Exception as e:
        logger.error(f"Error scraping {url}: {e}")
        
        # Save debug artifacts on failure
        if page:
            try:
                screenshot_path = LOGS_DIR / f"error_{retry_count}_{hash(url) % 10000}.png"
                await page.screenshot(path=screenshot_path)
                logger.info(f"Saved error screenshot to {screenshot_path}")
            except:
                pass
        
        # Retry if not exhausted
        if retry_count < MAX_RETRIES:
            logger.info(f"Retrying {url} (attempt {retry_count + 1}/{MAX_RETRIES})")
            await asyncio.sleep(RETRY_DELAY)
            return await scrape_detail_page(url, browser, retry_count + 1)
        
        return None
        
    finally:
        if page:
            await page.close()


async def scrape_details_batch(
    urls: List[str],
    headless: bool = True,
    concurrency: int = DETAIL_CONCURRENCY,
) -> List[Dict[str, Any]]:
    """
    Scrape multiple detail pages with controlled concurrency.
    
    Args:
        urls: List of URLs to scrape
        headless: Whether to run browser in headless mode
        concurrency: Maximum concurrent pages
        
    Returns:
        List of detail dictionaries
    """
    all_details = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        
        try:
            # Process in batches
            for i in range(0, len(urls), concurrency):
                batch = urls[i:i + concurrency]
                logger.info(f"Processing batch {i // concurrency + 1} ({len(batch)} pages)")
                
                # Create tasks for this batch
                tasks = []
                for url in batch:
                    # Add jittered delay
                    delay = random.uniform(DETAIL_DELAY_MIN, DETAIL_DELAY_MAX)
                    await asyncio.sleep(delay)
                    
                    task = scrape_detail_page(url, browser)
                    tasks.append(task)
                
                # Wait for all tasks in batch
                results = await asyncio.gather(*tasks, return_exceptions=True)
                
                # Collect successful results
                for result in results:
                    if isinstance(result, dict):
                        all_details.append(result)
                    elif isinstance(result, Exception):
                        logger.error(f"Task failed with exception: {result}")
                
                logger.info(f"Batch complete. Total details: {len(all_details)}")
            
        finally:
            await browser.close()
    
    return all_details


async def scrape_all_details(
    awards: List[Dict[str, str]],
    headless: bool = True,
    concurrency: int = DETAIL_CONCURRENCY,
    resume: bool = False,
    output_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Scrape details for all awards with resumability.
    
    Args:
        awards: List of award dictionaries with 'public_abstract_url'
        headless: Whether to run browser in headless mode
        concurrency: Maximum concurrent pages
        resume: Whether to resume from checkpoint
        output_path: Path to output CSV file
        
    Returns:
        List of all detail dictionaries
    """
    # Filter out awards without URLs
    valid_awards = [a for a in awards if a.get("public_abstract_url")]
    logger.info(f"Found {len(valid_awards)} awards with URLs (out of {len(awards)} total)")
    
    # Track completed URLs if resuming
    completed_urls = set()
    if resume and output_path and output_path.exists():
        # Read already processed details
        from .csv_io import read_awards_csv
        # Note: We don't have a read_details_csv, but we can use the generic CSV reader
        import csv
        with output_path.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                if row.get("public_abstract_url"):
                    completed_urls.add(row["public_abstract_url"])
        logger.info(f"Resuming: skipping {len(completed_urls)} already processed URLs")
    
    # Filter to only unprocessed URLs
    urls_to_process = [
        a["public_abstract_url"]
        for a in valid_awards
        if a["public_abstract_url"] not in completed_urls
    ]
    
    logger.info(f"Processing {len(urls_to_process)} detail pages")
    
    # Process in batches to enable incremental saving
    all_details = []
    batch_size = concurrency * 10  # Process 10 concurrent batches at a time
    
    for i in range(0, len(urls_to_process), batch_size):
        batch_urls = urls_to_process[i:i + batch_size]
        logger.info(f"Processing chunk {i // batch_size + 1} ({len(batch_urls)} URLs)")
        
        batch_details = await scrape_details_batch(batch_urls, headless, concurrency)
        all_details.extend(batch_details)
        
        # Write intermediate results
        if output_path and batch_details:
            append = i > 0 or (resume and completed_urls)
            write_details_csv(batch_details, output_path, append=append)
            logger.info(f"Saved {len(batch_details)} details to {output_path}")
    
    logger.info(f"Details scraping complete. Total: {len(all_details)}")
    return all_details
