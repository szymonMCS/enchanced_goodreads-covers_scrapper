#!/usr/bin/env python3
"""
Cover API example for Goodreads Scraper (Async).

This example demonstrates how to:
1. Use async CoverDownloader to find covers from multiple sources
2. Check cover availability
3. Download covers with fallback
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.async_scrapers import (
    GoogleBooksScraper,
    OpenLibraryScraper,
    CoverDownloader,
)
from src.utils import setup_logger

logger = setup_logger(__name__)

# Sample ISBNs
SAMPLE_ISBNS = [
    "9780140449136",  # The Odyssey
    "9780743273565",  # The Great Gatsby
    "9780451524935",  # 1984
    "9780061120084",  # To Kill a Mockingbird
]


async def main():
    """Run cover API example."""
    logger.info("=== Cover API Example (Async) ===\n")
    
    # Example 1: Get book data and covers from Google Books
    logger.info("1. Google Books API")
    logger.info("-" * 40)
    
    async with GoogleBooksScraper() as gb:
        for isbn in SAMPLE_ISBNS[:2]:
            result = await gb.search_by_isbn(isbn)
            if result.success:
                book = result.data
                logger.info(f"\nISBN: {isbn}")
                logger.info(f"  Title: {book.get('title')}")
                logger.info(f"  Cover: {book.get('cover_url', 'N/A')[:60]}..." if book.get('cover_url') else "  Cover: N/A")
    
    # Example 2: Get book data from Open Library
    logger.info("\n\n2. Open Library API")
    logger.info("-" * 40)
    
    async with OpenLibraryScraper() as ol:
        for isbn in SAMPLE_ISBNS[:2]:
            result = await ol.search_by_isbn(isbn)
            if result.success:
                book = result.data
                logger.info(f"\nISBN: {isbn}")
                logger.info(f"  Title: {book.get('title')}")
                logger.info(f"  Cover: {book.get('cover_url', 'N/A')[:60]}..." if book.get('cover_url') else "  Cover: N/A")
    
    # Example 3: Download covers concurrently
    logger.info("\n\n3. Downloading Covers")
    logger.info("-" * 40)
    
    async with CoverDownloader(delay=0.5) as downloader:
        successful, failed = await downloader.download_covers(
            SAMPLE_ISBNS,
            size='L',
            show_progress=True
        )
        
        logger.info(f"\nDownloaded: {len(successful)}")
        logger.info(f"Failed: {len(failed)}")
        
        # Show downloaded files
        for path in successful[:3]:
            logger.info(f"  - {path.name}")
    
    # Example 4: Get cover info
    logger.info("\n\n4. Cover Information")
    logger.info("-" * 40)
    
    async with CoverDownloader(delay=0.5) as downloader:
        for isbn in SAMPLE_ISBNS[:2]:
            # Get OpenLibrary cover URL
            ol = OpenLibraryScraper()
            cover_url = ol._get_cover_url(None, isbn)
            logger.info(f"\nISBN: {isbn}")
            logger.info(f"  OpenLibrary: {cover_url[:60]}..." if cover_url else "  OpenLibrary: N/A")
            await ol.close()
    
    logger.info("\n=== Example Complete ===")


if __name__ == "__main__":
    asyncio.run(main())
