#!/usr/bin/env python3
"""
Batch scraping example for Goodreads Scraper.

This example demonstrates how to:
1. Scrape multiple books from a list
2. Download all covers
3. Save data to CSV format
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scraper import GoodreadsScraper
from src.cover_downloader import CoverDownloader
from src.utils import save_csv, setup_logger

logger = setup_logger(__name__)

# Sample book IDs (classic literature)
SAMPLE_BOOK_IDS = [
    1934,    # The Great Gatsby
    18135,   # Romeo and Juliet
    7624,    # Lord of the Flies
    14935,   # Sense and Sensibility
    5107,    # The Catcher in the Rye
]


def main():
    """Run batch scraping example."""
    logger.info("=== Batch Scraping Example ===")
    logger.info(f"Books to scrape: {len(SAMPLE_BOOK_IDS)}")
    
    # Initialize scraper and cover downloader
    scraper = GoodreadsScraper(delay=2.0)
    cover_downloader = CoverDownloader(delay=1.0)
    
    # Scrape all books
    books = []
    failed = []
    
    for i, book_id in enumerate(SAMPLE_BOOK_IDS, 1):
        logger.info(f"\n[{i}/{len(SAMPLE_BOOK_IDS)}] Scraping book ID: {book_id}")
        
        book = scraper.scrape_book(book_id)
        if book:
            books.append(book)
            logger.info(f"  ✓ {book['title']} by {book['author']}")
        else:
            failed.append(book_id)
            logger.warning(f"  ✗ Failed to scrape book {book_id}")
    
    # Summary
    logger.info(f"\n=== Scraping Summary ===")
    logger.info(f"Successful: {len(books)}/{len(SAMPLE_BOOK_IDS)}")
    logger.info(f"Failed: {len(failed)}")
    
    if failed:
        logger.info(f"Failed IDs: {failed}")
    
    # Save to CSV
    if books:
        output_file = Path(__file__).parent / "batch_results.csv"
        save_csv(books, output_file)
        logger.info(f"\nSaved results to: {output_file}")
    
    # Download covers
    logger.info("\n=== Downloading Covers ===")
    isbns = []
    for book in books:
        isbn = book.get('isbn13') or book.get('isbn')
        if isbn:
            isbns.append(isbn)
    
    if isbns:
        successful, failed_covers = cover_downloader.download_covers(
            isbns, 
            size='M',
            show_progress=True
        )
        logger.info(f"Downloaded {len(successful)}/{len(isbns)} covers")
    
    logger.info("\n=== Example Complete ===")


if __name__ == "__main__":
    main()
