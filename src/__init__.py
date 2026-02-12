"""
Goodreads Scraper Modern - A Python library for scraping book data from Goodreads.

This package provides tools for:
- Scraping book metadata from Goodreads
- Downloading book covers from Open Library and Google Books
- Fetching book data via APIs
- Exporting data to JSON and CSV formats

Example:
    >>> from src.scraper import GoodreadsScraper
    >>> scraper = GoodreadsScraper()
    >>> book = scraper.scrape_book(1934)
    >>> print(book['title'])
"""

__version__ = "2.0.0"
__author__ = "Goodreads Scraper Team"
__license__ = "MIT"

from .scraper import GoodreadsScraper
from .cover_downloader import CoverDownloader
from .api_client import OpenLibraryClient, GoogleBooksClient
from .utils import save_json, save_csv, validate_isbn, clean_text

__all__ = [
    "GoodreadsScraper",
    "CoverDownloader",
    "OpenLibraryClient",
    "GoogleBooksClient",
    "save_json",
    "save_csv",
    "validate_isbn",
    "clean_text",
]
