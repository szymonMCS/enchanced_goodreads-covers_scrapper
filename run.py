#!/usr/bin/env python3
"""
Goodreads Scraper - Command Line Interface

Main entry point for the Goodreads scraper with support for:
- Scraping single or multiple books
- Downloading book covers
- Various output formats

Usage:
    python run.py --book-id 1934
    python run.py --book-id 1934 --with-covers
    python run.py --file books.txt
    python run.py --cover-only --isbn 9780140449136
"""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

import config
from src.scraper import GoodreadsScraper
from src.cover_downloader import CoverDownloader
from src.utils import setup_logger, save_json, save_csv, format_timestamp

logger = setup_logger(__name__)


def create_parser() -> argparse.ArgumentParser:
    """Create and configure argument parser."""
    parser = argparse.ArgumentParser(
        description="Goodreads Scraper - Extract book metadata and covers",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Scrape a single book
  python run.py --book-id 1934
  
  # Scrape with covers
  python run.py --book-id 1934 --with-covers
  
  # Scrape multiple books from file
  python run.py --file books.txt
  
  # Download cover only
  python run.py --cover-only --isbn 9780140449136
  
  # Custom output directory and format
  python run.py --file books.txt --output ./my_data --format csv
        """
    )
    
    # Input options
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--book-id", "-b",
        type=str,
        help="Goodreads book ID to scrape"
    )
    input_group.add_argument(
        "--file", "-f",
        type=str,
        help="File containing book IDs (one per line)"
    )
    input_group.add_argument(
        "--cover-only", "-c",
        action="store_true",
        help="Download cover only (requires --isbn)"
    )
    
    # Cover options
    parser.add_argument(
        "--isbn",
        type=str,
        help="ISBN for cover download"
    )
    parser.add_argument(
        "--with-covers", "-w",
        action="store_true",
        help="Also download book covers"
    )
    parser.add_argument(
        "--cover-size", "-s",
        type=str,
        choices=["S", "M", "L"],
        default=config.DEFAULT_COVER_SIZE,
        help=f"Cover size (default: {config.DEFAULT_COVER_SIZE})"
    )
    parser.add_argument(
        "--cover-source",
        type=str,
        choices=["open_library", "google_books"],
        default="open_library",
        help="Preferred cover source"
    )
    
    # Output options
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=str(config.DATA_DIR),
        help=f"Output directory (default: {config.DATA_DIR})"
    )
    parser.add_argument(
        "--format",
        type=str,
        choices=config.SUPPORTED_FORMATS,
        default=config.DEFAULT_FORMAT,
        help=f"Output format (default: {config.DEFAULT_FORMAT})"
    )
    parser.add_argument(
        "--covers-dir",
        type=str,
        default=str(config.COVERS_DIR),
        help=f"Covers directory (default: {config.COVERS_DIR})"
    )
    
    # Scraping options
    parser.add_argument(
        "--delay",
        type=float,
        default=config.DEFAULT_DELAY,
        help=f"Delay between requests in seconds (default: {config.DEFAULT_DELAY})"
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=config.MAX_RETRIES,
        help=f"Maximum retries for failed requests (default: {config.MAX_RETRIES})"
    )
    parser.add_argument(
        "--max-review-pages",
        type=int,
        default=config.DEFAULT_MAX_REVIEW_PAGES,
        help=f"Maximum review pages to scrape (default: {config.DEFAULT_MAX_REVIEW_PAGES})"
    )
    
    # Other options
    parser.add_argument(
        "--with-reviews",
        action="store_true",
        help="Also scrape reviews"
    )
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Suppress progress output"
    )
    parser.add_argument(
        "--version", "-v",
        action="version",
        version="%(prog)s 2.0.0"
    )
    
    return parser


def read_book_ids_from_file(filepath: str) -> List[str]:
    """
    Read book IDs from file.
    
    Args:
        filepath: Path to file with book IDs
    
    Returns:
        List of book IDs
    """
    path = Path(filepath)
    if not path.exists():
        logger.error(f"File not found: {filepath}")
        sys.exit(1)
    
    with open(path, 'r') as f:
        ids = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    
    logger.info(f"Read {len(ids)} book IDs from {filepath}")
    return ids


def scrape_single_book(args: argparse.Namespace) -> None:
    """Scrape a single book."""
    scraper = GoodreadsScraper(delay=args.delay, max_retries=args.max_retries)
    
    logger.info(f"Scraping book ID: {args.book_id}")
    book = scraper.scrape_book(args.book_id)
    
    if not book:
        logger.error(f"Failed to scrape book {args.book_id}")
        sys.exit(1)
    
    # Scrape reviews if requested
    if args.with_reviews:
        reviews = scraper.scrape_reviews(
            args.book_id, 
            max_pages=args.max_review_pages
        )
        book["reviews"] = reviews
    
    # Save book data
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    timestamp = format_timestamp()
    if args.format == "json":
        output_file = output_dir / f"book_{args.book_id}_{timestamp}.json"
        save_json(book, output_file)
    else:
        output_file = output_dir / f"book_{args.book_id}_{timestamp}.csv"
        save_csv([book], output_file)
    
    logger.info(f"Saved book data to {output_file}")
    
    # Download cover if requested
    if args.with_covers:
        isbn = book.get("isbn13") or book.get("isbn")
        if isbn:
            downloader = CoverDownloader(
                output_dir=args.covers_dir,
                delay=args.delay
            )
            cover_path = downloader.download_cover(
                isbn, 
                size=args.cover_size,
                prefer_source=args.cover_source
            )
            if cover_path:
                logger.info(f"Downloaded cover to {cover_path}")
            else:
                logger.warning("Failed to download cover")
        else:
            logger.warning("No ISBN available for cover download")


def scrape_multiple_books(args: argparse.Namespace) -> None:
    """Scrape multiple books from file."""
    book_ids = read_book_ids_from_file(args.file)
    
    if not book_ids:
        logger.error("No book IDs found in file")
        sys.exit(1)
    
    scraper = GoodreadsScraper(delay=args.delay, max_retries=args.max_retries)
    
    cover_downloader = None
    if args.with_covers:
        cover_downloader = CoverDownloader(
            output_dir=args.covers_dir,
            delay=args.delay
        )
    
    books = scraper.scrape_multiple_books(
        book_ids=book_ids,
        output_dir=args.output,
        output_format=args.format,
        with_covers=args.with_covers,
        cover_downloader=cover_downloader,
        show_progress=not args.quiet
    )
    
    logger.info(f"Successfully scraped {len(books)}/{len(book_ids)} books")


def download_cover_only(args: argparse.Namespace) -> None:
    """Download cover only."""
    if not args.isbn:
        logger.error("--isbn is required with --cover-only")
        sys.exit(1)
    
    downloader = CoverDownloader(
        output_dir=args.covers_dir,
        delay=args.delay
    )
    
    logger.info(f"Downloading cover for ISBN: {args.isbn}")
    cover_path = downloader.download_cover(
        args.isbn,
        size=args.cover_size,
        prefer_source=args.cover_source
    )
    
    if cover_path:
        logger.info(f"Downloaded cover to {cover_path}")
    else:
        logger.error("Failed to download cover")
        sys.exit(1)


def main() -> None:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()
    
    try:
        if args.cover_only:
            download_cover_only(args)
        elif args.book_id:
            scrape_single_book(args)
        elif args.file:
            scrape_multiple_books(args)
    except KeyboardInterrupt:
        logger.info("Operation cancelled by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
