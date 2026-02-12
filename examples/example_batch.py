#!/usr/bin/env python3
"""
Batch scraping example for Goodreads Scraper (Async).

This example demonstrates how to:
1. Scrape multiple books from a list using async
2. Download all covers concurrently
3. Save data to CSV format
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.async_scrapers import UnifiedBookSearch, CoverDownloader
from src.utils import save_csv, setup_logger

logger = setup_logger(__name__)

# Sample ISBNs (classic literature)
SAMPLE_ISBNS = [
    "9780743273565",  # The Great Gatsby
    "9780141439846",  # Romeo and Juliet
    "9780571290581",  # Lord of the Flies
    "9780141439662",  # Sense and Sensibility
    "9780316769488",  # The Catcher in the Rye
]


async def main():
    """Run batch scraping example."""
    logger.info("=== Batch Scraping Example (Async) ===")
    logger.info(f"Books to search: {len(SAMPLE_ISBNS)}")
    
    books = []
    failed = []
    
    async with UnifiedBookSearch() as search:
        for i, isbn in enumerate(SAMPLE_ISBNS, 1):
            logger.info(f"\n[{i}/{len(SAMPLE_ISBNS)}] Searching ISBN: {isbn}")
            
            result = await search.search_by_isbn(isbn)
            if result.success:
                book = result.data
                book["search_isbn"] = isbn
                book["source"] = result.source
                books.append(book)
                logger.info(f"  Found: {book.get('title')} by {book.get('author')}")
            else:
                failed.append(isbn)
                logger.warning(f"  Failed: {result.error}")
    
    # Summary
    logger.info(f"\n=== Scraping Summary ===")
    logger.info(f"Successful: {len(books)}/{len(SAMPLE_ISBNS)}")
    logger.info(f"Failed: {len(failed)}")
    
    if failed:
        logger.info(f"Failed ISBNs: {failed}")
    
    # Save to CSV
    if books:
        output_file = Path(__file__).parent / "batch_results.csv"
        save_csv(books, output_file)
        logger.info(f"\nSaved results to: {output_file}")
    
    # Download covers concurrently
    logger.info("\n=== Downloading Covers ===")
    isbns_for_covers = [b.get('isbn13') or b.get('isbn') for b in books if b.get('isbn13') or b.get('isbn')]
    
    if isbns_for_covers:
        async with CoverDownloader(delay=0.5) as downloader:
            successful, failed_covers = await downloader.download_covers(
                isbns_for_covers,
                size='M',
                show_progress=True
            )
            logger.info(f"Downloaded {len(successful)}/{len(isbns_for_covers)} covers")
    
    logger.info("\n=== Example Complete ===")


if __name__ == "__main__":
    asyncio.run(main())
