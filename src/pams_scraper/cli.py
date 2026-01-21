"""Command-line interface for the PAMS scraper."""

import argparse
import asyncio
import logging
import sys
from pathlib import Path

from .config import (
    AWARDS_CSV,
    DETAIL_CONCURRENCY,
    DETAILS_CSV,
    LOG_FILE,
    LOG_FORMAT,
    LOG_LEVEL,
)
from .csv_io import read_awards_csv
from .details import scrape_all_details
from .listing import scrape_all_listings


def setup_logging(verbose: bool = False) -> None:
    """
    Configure logging for the application.
    
    Args:
        verbose: Whether to enable verbose (DEBUG) logging
    """
    level = logging.DEBUG if verbose else LOG_LEVEL
    
    # Create formatter
    formatter = logging.Formatter(LOG_FORMAT)
    
    # File handler
    file_handler = logging.FileHandler(LOG_FILE)
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(level)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    # Set playwright logger to WARNING to reduce noise
    logging.getLogger("playwright").setLevel(logging.WARNING)


def cmd_listing(args) -> int:
    """
    Run the listing scraper (Task 1).
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Exit code
    """
    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)
    
    output_path = Path(args.out)
    
    logger.info("=" * 60)
    logger.info("PAMS Listing Scraper - Task 1")
    logger.info("=" * 60)
    logger.info(f"Output: {output_path}")
    logger.info(f"Resume: {args.resume}")
    logger.info(f"Headless: {not args.headed}")
    logger.info("=" * 60)
    
    try:
        awards = asyncio.run(
            scrape_all_listings(
                headless=not args.headed,
                resume=args.resume,
                output_path=output_path,
            )
        )
        
        logger.info(f"Successfully scraped {len(awards)} awards")
        
        # QC check
        missing_urls = sum(1 for a in awards if not a.get("public_abstract_url"))
        if missing_urls > 0:
            logger.warning(f"{missing_urls} awards are missing public_abstract_url")
        else:
            logger.info("All awards have public_abstract_url ✓")
        
        return 0
        
    except Exception as e:
        logger.error(f"Scraping failed: {e}", exc_info=True)
        return 1


def cmd_details(args) -> int:
    """
    Run the details scraper (Task 2).
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Exit code
    """
    setup_logging(args.verbose)
    logger = logging.getLogger(__name__)
    
    input_path = Path(args.input)
    output_path = Path(args.out)
    
    if not input_path.exists():
        logger.error(f"Input file not found: {input_path}")
        return 1
    
    logger.info("=" * 60)
    logger.info("PAMS Details Scraper - Task 2")
    logger.info("=" * 60)
    logger.info(f"Input: {input_path}")
    logger.info(f"Output: {output_path}")
    logger.info(f"Resume: {args.resume}")
    logger.info(f"Concurrency: {args.concurrency}")
    logger.info(f"Headless: {not args.headed}")
    logger.info("=" * 60)
    
    try:
        # Read awards CSV
        awards = read_awards_csv(input_path)
        logger.info(f"Loaded {len(awards)} awards from {input_path}")
        
        # Scrape details
        details = asyncio.run(
            scrape_all_details(
                awards,
                headless=not args.headed,
                concurrency=args.concurrency,
                resume=args.resume,
                output_path=output_path,
            )
        )
        
        logger.info(f"Successfully scraped {len(details)} award details")
        
        return 0
        
    except Exception as e:
        logger.error(f"Scraping failed: {e}", exc_info=True)
        return 1


def cmd_all(args) -> int:
    """
    Run both listing and details scrapers.
    
    Args:
        args: Parsed command-line arguments
        
    Returns:
        Exit code
    """
    # Run listing first
    listing_args = argparse.Namespace(
        out=args.awards_out,
        resume=args.resume,
        headed=args.headed,
        verbose=args.verbose,
    )
    
    result = cmd_listing(listing_args)
    if result != 0:
        return result
    
    # Then run details
    details_args = argparse.Namespace(
        input=args.awards_out,
        out=args.details_out,
        resume=args.resume,
        concurrency=args.concurrency,
        headed=args.headed,
        verbose=args.verbose,
    )
    
    return cmd_details(details_args)


def main() -> None:
    """Main entry point for the CLI."""
    parser = argparse.ArgumentParser(
        description="PAMS Awards Scraper - Playwright-based scraper for DOE PAMS"
    )
    
    # Global options
    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose (DEBUG) logging",
    )
    parser.add_argument(
        "--headed",
        action="store_true",
        help="Run browser in headed mode (visible window)",
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Command to run")
    
    # Listing command
    listing_parser = subparsers.add_parser(
        "listing",
        help="Scrape award listings (Task 1)",
    )
    listing_parser.add_argument(
        "--out",
        default=str(AWARDS_CSV),
        help=f"Output CSV file (default: {AWARDS_CSV})",
    )
    listing_parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from checkpoint",
    )
    
    # Details command
    details_parser = subparsers.add_parser(
        "details",
        help="Scrape award details (Task 2)",
    )
    details_parser.add_argument(
        "--input",
        default=str(AWARDS_CSV),
        help=f"Input awards CSV file (default: {AWARDS_CSV})",
    )
    details_parser.add_argument(
        "--out",
        default=str(DETAILS_CSV),
        help=f"Output details CSV file (default: {DETAILS_CSV})",
    )
    details_parser.add_argument(
        "--concurrency",
        type=int,
        default=DETAIL_CONCURRENCY,
        help=f"Number of concurrent page scrapes (default: {DETAIL_CONCURRENCY})",
    )
    details_parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from checkpoint (skip already processed URLs)",
    )
    
    # All command
    all_parser = subparsers.add_parser(
        "all",
        help="Run both listing and details scrapers",
    )
    all_parser.add_argument(
        "--awards-out",
        default=str(AWARDS_CSV),
        help=f"Listings output CSV file (default: {AWARDS_CSV})",
    )
    all_parser.add_argument(
        "--details-out",
        default=str(DETAILS_CSV),
        help=f"Details output CSV file (default: {DETAILS_CSV})",
    )
    all_parser.add_argument(
        "--concurrency",
        type=int,
        default=DETAIL_CONCURRENCY,
        help=f"Number of concurrent page scrapes for details (default: {DETAIL_CONCURRENCY})",
    )
    all_parser.add_argument(
        "--resume",
        action="store_true",
        help="Resume from checkpoints",
    )
    
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    # Route to command handler
    if args.command == "listing":
        sys.exit(cmd_listing(args))
    elif args.command == "details":
        sys.exit(cmd_details(args))
    elif args.command == "all":
        sys.exit(cmd_all(args))


if __name__ == "__main__":
    main()
