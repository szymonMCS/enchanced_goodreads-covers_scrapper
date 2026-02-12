#!/usr/bin/env python3
"""
Basic usage example for Goodreads Scraper.

This example demonstrates how to:
1. Scrape a single book's metadata
2. Download its cover
3. Save the data to JSON
"""

import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.scraper import GoodreadsScraper
from src.cover_downloader import CoverDownloader
from src.utils import save_json, setup_logger

logger = setup_logger(__name__)


def main():
    """Run basic scraping example."""
    # Book ID for "The Great Gatsby" on Goodreads
    book_id = 1934
    
    logger.info(f"=== Basic Scraping Example ===")
    logger.info(f"Scraping book ID: {book_id}")
    
    # Initialize scraper with 2-second delay
    scraper = GoodreadsScraper(delay=2.0)
    
    # Scrape book metadata
    book = scraper.scrape_book(book_id)
    
    if not book:
        logger.error("Failed to scrape book!")
        return
    
    # Display scraped data
    logger.info(f"\nScraped Data:")
    logger.info(f"  Title: {book['title']}")
    logger.info(f"  Author: {book['author']}")
    logger.info(f"  Rating: {book['rating']}")
    logger.info(f"  ISBN: {book.get('isbn', 'N/A')}")
    logger.info(f"  ISBN-13: {book.get('isbn13', 'N/A')}")
    logger.info(f"  Genres: {', '.join(book.get('genres', [])[:3])}")
    
    # Save to JSON
    output_file = Path(__file__).parent / f"book_{book_id}.json"
    save_json(book, output_file)
    logger.info(f"\nSaved to: {output_file}")
    
    # Download cover if ISBN available
    isbn = book.get('isbn13') or book.get('isbn')
    if isbn:
        logger.info(f"\nDownloading cover for ISBN: {isbn}")
        downloader = CoverDownloader(delay=1.0)
        cover_path = downloader.download_cover(isbn, size='L')
        
        if cover_path:
            logger.info(f"Cover saved to: {cover_path}")
        else:
            logger.warning("Failed to download cover")
    else:
        logger.warning("No ISBN available for cover download")
    
    logger.info("\n=== Example Complete ===")


if __name__ == "__main__":
    main()
