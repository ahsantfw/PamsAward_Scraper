# PAMS Awards Scraper

Playwright-based web scraper for DOE PAMS (Portfolio Analysis and Management System) award listings and details.

## Features

- **Task 1**: Scrape all award listings from the search page across pagination
- **Task 2**: Scrape detailed information from each award's Public Abstract page
- **Robust URL extraction**: Handles both direct links and menu-hidden links
- **Resumability**: Can stop and restart without losing progress
- **Concurrent scraping**: Configurable concurrency for detail pages
- **Comprehensive logging**: Debug artifacts saved on failures

## Installation

1. Install dependencies:
```bash
cd /Users/ahsanaftab/Dmitri/scraper
source .venv/bin/activate
uv pip install -e .
```

2. Install Playwright browsers:
```bash
playwright install chromium
```

## Usage

### Scrape listings only (Task 1)
```bash
pams-scrape listing --out data/awards.csv
```

### Scrape details only (Task 2)
```bash
pams-scrape details --input data/awards.csv --out data/award_details.csv
```

### Scrape both listings and details
```bash
pams-scrape all
```

### Resume from checkpoint
```bash
pams-scrape listing --resume
pams-scrape details --resume
```

### Run with visible browser (for debugging)
```bash
pams-scrape listing --headed
```

### Adjust concurrency for details
```bash
pams-scrape details --concurrency 5
```

### Enable verbose logging
```bash
pams-scrape all -v
```

## Output Files

- `data/awards.csv` - Award listings with columns:
  - award_number
  - title
  - institution
  - pi
  - action_type
  - public_abstract_url

- `data/award_details.csv` - Detailed award information with columns:
  - award_number
  - title
  - award_status
  - institution
  - uei
  - duns
  - most_recent_award_date
  - num_support_periods
  - pm
  - current_budget_period
  - current_project_period
  - pi
  - supplement_budget_period
  - public_abstract
  - public_abstract_url

- `data/checkpoint.json` - Resume checkpoint
- `logs/run.log` - Execution logs

## Architecture

```
src/pams_scraper/
├── __init__.py          # Package initialization
├── cli.py               # Command-line interface
├── config.py            # Configuration and constants
├── listing.py           # Task 1: Listings scraper
├── details.py           # Task 2: Details scraper
├── url_parse.py         # URL extraction from JavaScript
└── csv_io.py            # CSV and checkpoint I/O
```

## How It Works

### Task 1 - Listings
1. Navigate to the PAMS award search page
2. Click the Search button
3. For each page:
   - Extract award number, title, institution, PI, action type from table rows
   - Extract Public Abstract URL by parsing JavaScript `OpenPopupWithMenuBar(...)` calls
   - Handle both direct links and menu-hidden links
4. Click "Next Page" and wait for page to update (deterministic wait)
5. Continue until no more pages
6. Save checkpoint after each page

### Task 2 - Details
1. Read URLs from listings CSV
2. Process URLs in concurrent batches (default: 8 concurrent pages)
3. For each URL:
   - Navigate to Public Abstract page
   - Expand full title if truncated
   - Extract all detail fields from list items and content
   - Clean and normalize text
4. Save incrementally to allow resumption
5. Retry failures up to 3 times
6. Save error screenshots for debugging

## Why URLs Were "Randomly Missing"

The PAMS site uses ASP.NET WebForms with JavaScript-based pagination and popup links:
- Some awards show a direct "View Abstract" link with `href="javascript:OpenPopupWithMenuBar(...)"`
- Many awards hide the link behind a "View more options" menu
- The URL is embedded in the JavaScript, not as a normal href

**Solution**: Parse the JavaScript to extract the actual URL path, URL-decode it, and normalize it to an absolute URL. Open menus when needed to access hidden links.

## Notes

- The scraper respects server load with configurable delays and concurrency
- Headless mode is default; use `--headed` for debugging
- Checkpoints enable resumption after interruptions
- Error screenshots saved to `logs/` directory
- Currently targets ~3,774 active awards across ~252 pages
