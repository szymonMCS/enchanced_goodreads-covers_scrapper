"""Goodreads Scraper Modern - Async book scraping library.

This package provides async tools for:
- Scraping book metadata from multiple sources (Goodreads, LubimyCzytac.pl)
- Unified search with automatic fallback across sources
- Downloading book covers from Open Library and Google Books
- Fetching book data via APIs

Example:
    >>> import asyncio
    >>> from src.async_scrapers import UnifiedBookSearch
    >>> async def search():
    ...     async with UnifiedBookSearch() as search:
    ...         result = await search.search_by_isbn("9780743273565")
    ...         print(result.data['title'])
    >>> asyncio.run(search())
"""

__version__ = "3.0.0"
__author__ = "Goodreads Scraper Team"
__license__ = "MIT"

# Async scrapers (new)
from .async_scrapers import (
    BaseScraper,
    ScrapingResult,
    BookMetadata,
    SearchStrategy,
    GoodreadsScraper,
    LubimyCzytacScraper,
    GoogleBooksScraper,
    OpenLibraryScraper,
    UnifiedBookSearch,
    BookSearchResult,
    CoverDownloader,
)

# Utils
from .utils import save_json, save_csv, validate_isbn, clean_text

__all__ = [
    # Async scrapers
    "BaseScraper",
    "ScrapingResult",
    "BookMetadata",
    "SearchStrategy",
    "GoodreadsScraper",
    "LubimyCzytacScraper",
    "GoogleBooksScraper",
    "OpenLibraryScraper",
    "UnifiedBookSearch",
    "BookSearchResult",
    "CoverDownloader",
    # Utils
    "save_json",
    "save_csv",
    "validate_isbn",
    "clean_text",
]
