"""Configuration settings for the PAMS scraper."""

import logging
from pathlib import Path

# URLs
BASE_URL = "https://pamspublic.science.energy.gov"
SEARCH_URL = f"{BASE_URL}/WebPAMSExternal/Interface/Awards/AwardSearchExternal.aspx"

# Timeouts (milliseconds)
NAVIGATION_TIMEOUT = 60_000  # 60s for page navigation
PAGE_WAIT_TIMEOUT = 60_000   # 60s for waiting for page changes during pagination
DEFAULT_TIMEOUT = 30_000     # 30s default for most operations

# Pagination
MAX_RETRIES = 3              # Number of retries for failed operations
RETRY_DELAY = 2.0            # Seconds to wait before retrying

# Task 2 (details) settings
DETAIL_CONCURRENCY = 8       # Number of concurrent detail page scrapes
DETAIL_DELAY_MIN = 0.5       # Min delay between detail requests (seconds)
DETAIL_DELAY_MAX = 1.5       # Max delay between detail requests (seconds)

# File paths
PROJECT_ROOT = Path(__file__).parent.parent.parent
DATA_DIR = PROJECT_ROOT / "data"
LOGS_DIR = PROJECT_ROOT / "logs"

# Output files
AWARDS_CSV = DATA_DIR / "awards.csv"
DETAILS_CSV = DATA_DIR / "award_details.csv"
CHECKPOINT_FILE = DATA_DIR / "checkpoint.json"

# Logging
LOG_FILE = LOGS_DIR / "run.log"
LOG_LEVEL = logging.INFO
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"

# Selectors (CSS/XPath)
SELECTORS = {
    "search_button": "input[id*='btnSearch']",
    "grid_table": "table[id*='grdAwardsList']",
    "grid_rows": "table[id*='grdAwardsList'] tbody tr[id*='grdAwardsList']",
    "next_button": "input[value='Next Page']",
    "first_row_award": "table[id*='grdAwardsList'] tbody tr[id*='grdAwardsList']:first-child td:nth-child(2)",
    "view_abstract_link": "a[href*='ViewPublicAbstract']",
    "view_more_options": "a[title='View more options']",
    "abstract_title": "h3",
    "abstract_status": "div:has-text('Award Status')",
    "abstract_content": "table",
}

# Ensure directories exist
DATA_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)
