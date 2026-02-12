#!/usr/bin/env python3
"""
Basic usage example for Goodreads Scraper (Async).

This example demonstrates how to:
1. Scrape a single book's metadata using async scraper
2. Download its cover
3. Save the data to JSON
"""

import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.async_scrapers import UnifiedBookSearch, CoverDownloader
from src.utils import save_json, setup_logger

logger = setup_logger(__name__)


async def main():
    """Run basic scraping example."""
    # ISBN for "The Great Gatsby"
    isbn = "9780743273565"
    
    logger.info("=== Basic Scraping Example (Async) ===")
    logger.info(f"Searching for ISBN: {isbn}")
    
    # Use UnifiedBookSearch for automatic fallback
    async with UnifiedBookSearch() as search:
        result = await search.search_by_isbn(isbn)
        
        if not result.success:
            logger.error(f"Failed to find book: {result.error}")
            return
        
        book = result.data
        book["scraped_at"] = __import__('datetime').datetime.now().isoformat()
        
        # Display scraped data
        logger.info(f"\nScraped Data:")
        logger.info(f"  Title: {book.get('title')}")
        logger.info(f"  Author: {book.get('author')}")
        logger.info(f"  Source: {result.source}")
        logger.info(f"  ISBN: {book.get('isbn', 'N/A')}")
        logger.info(f"  ISBN-13: {book.get('isbn13', 'N/A')}")
        
        # Save to JSON
        output_file = Path(__file__).parent / f"book_{isbn}.json"
        save_json(book, output_file)
        logger.info(f"\nSaved to: {output_file}")
        
        # Download cover if ISBN available
        cover_isbn = book.get('isbn13') or book.get('isbn')
        if cover_isbn:
            logger.info(f"\nDownloading cover for ISBN: {cover_isbn}")
            async with CoverDownloader(delay=1.0) as downloader:
                cover_path = await downloader.download_cover(cover_isbn, size='L')
                
                if cover_path:
                    logger.info(f"Cover saved to: {cover_path}")
                else:
                    logger.warning("Failed to download cover")
        else:
            logger.warning("No ISBN available for cover download")
    
    logger.info("\n=== Example Complete ===")


if __name__ == "__main__":
    asyncio.run(main())
