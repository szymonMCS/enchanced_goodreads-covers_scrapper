"""
Configuration file for Goodreads Scraper.

Contains constants, API endpoints, user agents, and default settings.
"""

import os
from pathlib import Path

# Base paths
BASE_DIR = Path(__file__).parent.resolve()
DATA_DIR = BASE_DIR / "data"
COVERS_DIR = BASE_DIR / "covers"

# Create directories if they don't exist
DATA_DIR.mkdir(exist_ok=True)
COVERS_DIR.mkdir(exist_ok=True)

# API Endpoints
OPEN_LIBRARY_COVER_URL = "https://covers.openlibrary.org/b/isbn/{isbn}-{size}.jpg"
OPEN_LIBRARY_API_URL = "https://openlibrary.org/api/books"
OPEN_LIBRARY_WORKS_URL = "https://openlibrary.org/works"
GOOGLE_BOOKS_API_URL = "https://www.googleapis.com/books/v1/volumes"
GOODREADS_BASE_URL = "https://www.goodreads.com"
LUBIMYCZYTAC_BASE_URL = "https://lubimyczytac.pl"

# User Agents for rotation
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
]

# Request settings
DEFAULT_DELAY = 0.5  # seconds between requests (async is faster)
MAX_RETRIES = 3
BACKOFF_FACTOR = 2.0  # exponential backoff multiplier
REQUEST_TIMEOUT = 30  # seconds

# Cover download settings
COVER_SIZES = {
    "S": "S",  # Small ~100px
    "M": "M",  # Medium ~200px
    "L": "L",  # Large ~400px
}
DEFAULT_COVER_SIZE = "L"

# Source priority for unified search
DEFAULT_SOURCE_PRIORITY = [
    "google_books",
    "openlibrary",
    "lubimyczytac",
    "goodreads",
]

# Output formats
SUPPORTED_FORMATS = ["json", "csv"]
DEFAULT_FORMAT = "json"

# Logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
LOG_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
LOG_FILE = BASE_DIR / "scraper.log"

# Rate limiting
RATE_LIMIT_REQUESTS = 30  # requests per minute
RATE_LIMIT_WINDOW = 60  # seconds

# Async settings
ASYNC_MAX_CONCURRENT = 5  # max concurrent downloads
