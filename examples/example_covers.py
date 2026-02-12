#!/usr/bin/env python3
"""
Cover API example for Goodreads Scraper.

This example demonstrates how to:
1. Use the CoverAPI to find covers from multiple sources
2. Check cover availability
3. Download covers with fallback
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.api_client import CoverAPI, OpenLibraryClient, GoogleBooksClient
from src.cover_downloader import CoverDownloader
from src.utils import setup_logger

logger = setup_logger(__name__)

# Sample ISBNs
SAMPLE_ISBNS = [
    "9780140449136",  # The Odyssey
    "9780743273565",  # The Great Gatsby
    "9780451524935",  # 1984
    "9780061120084",  # To Kill a Mockingbird
]


def main():
    """Run cover API example."""
    logger.info("=== Cover API Example ===\n")
    
    # Example 1: Check cover availability
    logger.info("1. Checking Cover Availability")
    logger.info("-" * 40)
    
    cover_api = CoverAPI(delay=0.5)
    downloader = CoverDownloader(delay=1.0)
    
    for isbn in SAMPLE_ISBNS:
        logger.info(f"\nISBN: {isbn}")
        
        # Get cover info
        info = downloader.get_cover_info(isbn)
        
        # Show available sources
        for source, data in info.get('covers', {}).items():
            status = "✓" if data.get('exists') else "✗"
            logger.info(f"  {status} {source}: {data.get('url', 'N/A')[:60]}...")
    
    # Example 2: Get cover URL with fallback
    logger.info("\n\n2. Cover URL with Fallback")
    logger.info("-" * 40)
    
    for isbn in SAMPLE_ISBNS:
        url = cover_api.get_cover_url(isbn, size='L', prefer_source='open_library')
        if url:
            logger.info(f"{isbn}: {url[:70]}...")
        else:
            logger.info(f"{isbn}: No cover found")
    
    # Example 3: Download covers
    logger.info("\n\n3. Downloading Covers")
    logger.info("-" * 40)
    
    successful, failed = downloader.download_covers(
        SAMPLE_ISBNS,
        size='L',
        show_progress=True
    )
    
    logger.info(f"\nDownloaded: {len(successful)}")
    logger.info(f"Failed: {len(failed)}")
    
    # Example 4: Get book data from APIs
    logger.info("\n\n4. Book Data from APIs")
    logger.info("-" * 40)
    
    ol_client = OpenLibraryClient(delay=0.5)
    gb_client = GoogleBooksClient(delay=0.5)
    
    test_isbn = "9780140449136"
    
    # Open Library
    logger.info(f"\nOpen Library data for {test_isbn}:")
    ol_book = ol_client.get_book_by_isbn(test_isbn)
    if ol_book:
        logger.info(f"  Title: {ol_book.get('title')}")
        logger.info(f"  Authors: {', '.join(ol_book.get('authors', []))}")
        logger.info(f"  Pages: {ol_book.get('number_of_pages')}")
    
    # Google Books
    logger.info(f"\nGoogle Books data for {test_isbn}:")
    gb_book = gb_client.get_book_by_isbn(test_isbn)
    if gb_book:
        logger.info(f"  Title: {gb_book.get('title')}")
        logger.info(f"  Authors: {', '.join(gb_book.get('authors', []))}")
        logger.info(f"  Rating: {gb_book.get('average_rating')}")
    
    # Example 5: Get stats
    logger.info("\n\n5. Cover Statistics")
    logger.info("-" * 40)
    
    stats = downloader.get_stats()
    for key, value in stats.items():
        logger.info(f"  {key}: {value}")
    
    logger.info("\n=== Example Complete ===")


if __name__ == "__main__":
    main()
