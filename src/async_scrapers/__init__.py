"""Async book scrapers with multi-source support.

This package provides async book scraping across multiple sources:
- LubimyCzytac.pl (Polish books)
- Goodreads (English/international books)
- Google Books API (reliable fallback)
- OpenLibrary API (open data)
"""
from .base import BaseScraper, ScrapingResult, BookMetadata, SearchStrategy
from .lubimyczytac_scraper import LubimyCzytacScraper
from .goodreads_scraper import GoodreadsScraper
from .google_books_scraper import GoogleBooksScraper
from .openlibrary_scraper import OpenLibraryScraper
from .unified_search import UnifiedBookSearch, BookSearchResult
from .cover_downloader import CoverDownloader

__all__ = [
    "BaseScraper",
    "ScrapingResult",
    "BookMetadata",
    "SearchStrategy",
    "LubimyCzytacScraper",
    "GoodreadsScraper",
    "GoogleBooksScraper",
    "OpenLibraryScraper",
    "UnifiedBookSearch",
    "BookSearchResult",
    "CoverDownloader",
]
