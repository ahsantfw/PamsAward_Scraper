"""Quick integration test to verify the scraper works end-to-end."""

import asyncio
import logging
from pathlib import Path

from src.pams_scraper.listing import scrape_all_listings
from src.pams_scraper.details import scrape_detail_page
from src.pams_scraper.config import LOGS_DIR
from playwright.async_api import async_playwright

# Setup basic logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

async def test_listing_first_page():
    """Test scraping just the first page of listings."""
    logger.info("=" * 60)
    logger.info("Testing Task 1: First page of listings")
    logger.info("=" * 60)
    
    from playwright.async_api import async_playwright
    from src.pams_scraper.listing import scrape_current_page
    from src.pams_scraper.config import SEARCH_URL, SELECTORS, NAVIGATION_TIMEOUT, PAGE_WAIT_TIMEOUT
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page()
        
        try:
            # Navigate and search
            logger.info(f"Navigating to {SEARCH_URL}")
            await page.goto(SEARCH_URL, timeout=NAVIGATION_TIMEOUT, wait_until="networkidle")
            
            # Click search (don't wait for navigation as it's AJAX)
            search_button = page.locator(SELECTORS["search_button"])
            await search_button.click(timeout=10000, no_wait_after=True)
            logger.info("Clicked search button")
            
            # Wait for results
            await page.wait_for_selector(SELECTORS["grid_table"], timeout=PAGE_WAIT_TIMEOUT)
            logger.info("Results loaded")
            
            # Scrape first page
            awards = await scrape_current_page(page)
            
            logger.info(f"✓ Scraped {len(awards)} awards from first page")
            
            # Check results
            if len(awards) > 0:
                logger.info(f"Sample award: {awards[0]['award_number']} - {awards[0]['title'][:50]}...")
                
                # Check URL extraction
                urls_found = sum(1 for a in awards if a.get('public_abstract_url'))
                logger.info(f"✓ {urls_found}/{len(awards)} awards have public_abstract_url")
                
                if urls_found < len(awards):
                    logger.warning(f"Missing URLs for {len(awards) - urls_found} awards")
                    for award in awards:
                        if not award.get('public_abstract_url'):
                            logger.warning(f"  - {award['award_number']}: no URL")
                
                return awards[0] if awards[0].get('public_abstract_url') else None
            else:
                logger.error("✗ No awards scraped!")
                return None
                
        finally:
            await browser.close()

async def test_detail_page(sample_award):
    """Test scraping a detail page."""
    if not sample_award or not sample_award.get('public_abstract_url'):
        logger.error("No sample award with URL to test")
        return False
    
    logger.info("=" * 60)
    logger.info("Testing Task 2: Detail page scraping")
    logger.info("=" * 60)
    
    url = sample_award['public_abstract_url']
    logger.info(f"Testing with URL: {url}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        
        try:
            details = await scrape_detail_page(url, browser)
            
            if details:
                logger.info(f"✓ Scraped details for {details.get('award_number', 'unknown')}")
                logger.info(f"  Title: {details.get('title', '')[:60]}...")
                logger.info(f"  Status: {details.get('award_status', '')}")
                logger.info(f"  Institution: {details.get('institution', '')[:60]}...")
                logger.info(f"  PI: {details.get('pi', '')}")
                logger.info(f"  Abstract length: {len(details.get('public_abstract', ''))} chars")
                return True
            else:
                logger.error("✗ Failed to scrape details")
                return False
                
        finally:
            await browser.close()

async def main():
    """Run integration tests."""
    logger.info("PAMS Scraper Integration Test")
    logger.info("=" * 60)
    
    # Test 1: Scrape first page of listings
    sample_award = await test_listing_first_page()
    
    if not sample_award:
        logger.error("✗ Test 1 failed - cannot continue")
        return 1
    
    # Test 2: Scrape a detail page
    success = await test_detail_page(sample_award)
    
    if not success:
        logger.error("✗ Test 2 failed")
        return 1
    
    logger.info("=" * 60)
    logger.info("✓ All integration tests passed!")
    logger.info("=" * 60)
    logger.info("")
    logger.info("Ready to run full scrape:")
    logger.info("  pams-scrape listing     # Scrape all listings")
    logger.info("  pams-scrape details     # Scrape all details")
    logger.info("  pams-scrape all         # Run both")
    
    return 0

if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)
