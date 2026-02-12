"""
API clients for fetching book data from external sources.

Provides clients for:
- Open Library API (covers and book data)
- Google Books API (book data and covers)
"""

import time
import random
from typing import Dict, List, Optional, Any
from urllib.parse import urlencode

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

import config
from src.utils import setup_logger, validate_isbn, clean_isbn

logger = setup_logger(__name__)


class BaseAPIClient:
    """Base class for API clients with retry logic and rate limiting."""
    
    def __init__(self, delay: float = config.DEFAULT_DELAY):
        """
        Initialize base API client.
        
        Args:
            delay: Delay between requests in seconds
        """
        self.delay = delay
        self.session = requests.Session()
        self.last_request_time = 0
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=config.MAX_RETRIES,
            backoff_factor=config.BACKOFF_FACTOR,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
    
    def _rate_limit(self) -> None:
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.delay:
            sleep_time = self.delay - elapsed + random.uniform(0.1, 0.5)
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def _get(self, url: str, params: Optional[Dict] = None, headers: Optional[Dict] = None) -> Optional[requests.Response]:
        """
        Make GET request with rate limiting and retries.
        
        Args:
            url: Request URL
            params: Query parameters
            headers: Request headers
        
        Returns:
            Response object or None if failed
        """
        self._rate_limit()
        
        default_headers = {
            "User-Agent": random.choice(config.USER_AGENTS),
            "Accept": "application/json",
        }
        if headers:
            default_headers.update(headers)
        
        try:
            response = self.session.get(
                url,
                params=params,
                headers=default_headers,
                timeout=config.REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            return response
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed: {e}")
            return None


class OpenLibraryClient(BaseAPIClient):
    """Client for Open Library API."""
    
    def __init__(self, delay: float = config.DEFAULT_DELAY):
        """Initialize Open Library client."""
        super().__init__(delay)
        self.base_url = config.OPEN_LIBRARY_API_URL
        self.cover_url = config.OPEN_LIBRARY_COVER_URL
    
    def get_cover_url(self, isbn: str, size: str = config.DEFAULT_COVER_SIZE) -> Optional[str]:
        """
        Get cover image URL for ISBN.
        
        Args:
            isbn: Book ISBN
            size: Cover size (S, M, L)
        
        Returns:
            Cover URL or None
        """
        isbn_clean = clean_isbn(isbn)
        if not isbn_clean:
            logger.warning(f"Invalid ISBN: {isbn}")
            return None
        
        size = size.upper() if size.upper() in config.COVER_SIZES else config.DEFAULT_COVER_SIZE
        return self.cover_url.format(isbn=isbn_clean, size=size)
    
    def check_cover_exists(self, isbn: str, size: str = config.DEFAULT_COVER_SIZE) -> bool:
        """
        Check if cover exists for ISBN.
        
        Args:
            isbn: Book ISBN
            size: Cover size
        
        Returns:
            True if cover exists, False otherwise
        """
        url = self.get_cover_url(isbn, size)
        if not url:
            return False
        
        try:
            response = self._get(url)
            if response:
                # Open Library returns 1x1 pixel for missing covers
                content_type = response.headers.get('Content-Type', '')
                content_length = int(response.headers.get('Content-Length', 0))
                return content_type.startswith('image/') and content_length > 100
        except Exception as e:
            logger.debug(f"Cover check failed: {e}")
        
        return False
    
    def get_book_by_isbn(self, isbn: str) -> Optional[Dict[str, Any]]:
        """
        Fetch book data by ISBN.
        
        Args:
            isbn: Book ISBN
        
        Returns:
            Book data dictionary or None
        """
        isbn_clean = clean_isbn(isbn)
        if not isbn_clean:
            logger.warning(f"Invalid ISBN: {isbn}")
            return None
        
        params = {
            "bibkeys": f"ISBN:{isbn_clean}",
            "format": "json",
            "jscmd": "data",
        }
        
        response = self._get(self.base_url, params)
        if not response:
            return None
        
        try:
            data = response.json()
            key = f"ISBN:{isbn_clean}"
            if key in data:
                book_data = data[key]
                return self._normalize_book_data(book_data, isbn_clean)
        except Exception as e:
            logger.error(f"Failed to parse Open Library response: {e}")
        
        return None
    
    def _normalize_book_data(self, data: Dict, isbn: str) -> Dict[str, Any]:
        """
        Normalize Open Library book data to standard format.
        
        Args:
            data: Raw API response
            isbn: Book ISBN
        
        Returns:
            Normalized book data
        """
        authors = []
        if "authors" in data:
            authors = [a.get("name", "") for a in data["authors"]]
        
        publishers = []
        if "publishers" in data:
            publishers = [p.get("name", "") for p in data["publishers"]]
        
        return {
            "isbn": isbn,
            "title": data.get("title", ""),
            "subtitle": data.get("subtitle", ""),
            "authors": authors,
            "publishers": publishers,
            "publish_date": data.get("publish_date", ""),
            "number_of_pages": data.get("number_of_pages"),
            "cover_url": data.get("cover", {}).get("large") or data.get("cover", {}).get("medium"),
            "source": "open_library",
            "raw_data": data,
        }


class GoogleBooksClient(BaseAPIClient):
    """Client for Google Books API."""
    
    def __init__(self, api_key: Optional[str] = None, delay: float = config.DEFAULT_DELAY):
        """
        Initialize Google Books client.
        
        Args:
            api_key: Optional Google Books API key
            delay: Delay between requests
        """
        super().__init__(delay)
        self.base_url = config.GOOGLE_BOOKS_API_URL
        self.api_key = api_key
    
    def get_cover_url(self, isbn: str) -> Optional[str]:
        """
        Get cover image URL for ISBN.
        
        Args:
            isbn: Book ISBN
        
        Returns:
            Cover URL or None
        """
        book = self.get_book_by_isbn(isbn)
        if book and book.get("cover_url"):
            return book["cover_url"]
        return None
    
    def get_book_by_isbn(self, isbn: str) -> Optional[Dict[str, Any]]:
        """
        Fetch book data by ISBN.
        
        Args:
            isbn: Book ISBN
        
        Returns:
            Book data dictionary or None
        """
        isbn_clean = clean_isbn(isbn)
        if not isbn_clean:
            logger.warning(f"Invalid ISBN: {isbn}")
            return None
        
        params = {
            "q": f"isbn:{isbn_clean}",
        }
        if self.api_key:
            params["key"] = self.api_key
        
        response = self._get(self.base_url, params)
        if not response:
            return None
        
        try:
            data = response.json()
            if data.get("totalItems", 0) > 0 and "items" in data:
                book_data = data["items"][0]["volumeInfo"]
                return self._normalize_book_data(book_data, isbn_clean)
        except Exception as e:
            logger.error(f"Failed to parse Google Books response: {e}")
        
        return None
    
    def search_books(self, query: str, max_results: int = 10) -> List[Dict[str, Any]]:
        """
        Search for books by query.
        
        Args:
            query: Search query
            max_results: Maximum number of results
        
        Returns:
            List of book data dictionaries
        """
        params = {
            "q": query,
            "maxResults": min(max_results, 40),
        }
        if self.api_key:
            params["key"] = self.api_key
        
        response = self._get(self.base_url, params)
        if not response:
            return []
        
        try:
            data = response.json()
            books = []
            for item in data.get("items", []):
                book_data = item.get("volumeInfo", {})
                isbn = self._extract_isbn(book_data)
                books.append(self._normalize_book_data(book_data, isbn or ""))
            return books
        except Exception as e:
            logger.error(f"Failed to parse Google Books response: {e}")
        
        return []
    
    def _extract_isbn(self, data: Dict) -> Optional[str]:
        """Extract ISBN from book data."""
        identifiers = data.get("industryIdentifiers", [])
        for identifier in identifiers:
            if identifier.get("type") in ["ISBN_13", "ISBN_10"]:
                return identifier.get("identifier")
        return None
    
    def _normalize_book_data(self, data: Dict, isbn: str) -> Dict[str, Any]:
        """
        Normalize Google Books data to standard format.
        
        Args:
            data: Raw API response
            isbn: Book ISBN
        
        Returns:
            Normalized book data
        """
        # Get best available cover image
        cover_url = None
        image_links = data.get("imageLinks", {})
        for size in ["extraLarge", "large", "medium", "small", "thumbnail", "smallThumbnail"]:
            if size in image_links:
                cover_url = image_links[size]
                break
        
        return {
            "isbn": isbn,
            "title": data.get("title", ""),
            "subtitle": data.get("subtitle", ""),
            "authors": data.get("authors", []),
            "publishers": [data.get("publisher", "")] if data.get("publisher") else [],
            "publish_date": data.get("publishedDate", ""),
            "number_of_pages": data.get("pageCount"),
            "description": data.get("description", ""),
            "categories": data.get("categories", []),
            "average_rating": data.get("averageRating"),
            "ratings_count": data.get("ratingsCount"),
            "cover_url": cover_url,
            "source": "google_books",
            "raw_data": data,
        }


class CoverAPI:
    """Unified cover API with fallback support."""
    
    def __init__(self, delay: float = config.DEFAULT_DELAY):
        """
        Initialize cover API with both sources.
        
        Args:
            delay: Delay between requests
        """
        self.open_library = OpenLibraryClient(delay)
        self.google_books = GoogleBooksClient(delay=delay)
        self.logger = setup_logger(__name__)
    
    def get_cover_url(self, isbn: str, size: str = config.DEFAULT_COVER_SIZE, 
                      prefer_source: str = "open_library") -> Optional[str]:
        """
        Get cover URL with fallback support.
        
        Args:
            isbn: Book ISBN
            size: Cover size (for Open Library)
            prefer_source: Preferred source ('open_library' or 'google_books')
        
        Returns:
            Cover URL or None
        """
        isbn_clean = clean_isbn(isbn)
        if not isbn_clean:
            self.logger.warning(f"Invalid ISBN: {isbn}")
            return None
        
        sources = []
        if prefer_source == "open_library":
            sources = [
                ("open_library", lambda: self.open_library.get_cover_url(isbn_clean, size)),
                ("google_books", lambda: self.google_books.get_cover_url(isbn_clean)),
            ]
        else:
            sources = [
                ("google_books", lambda: self.google_books.get_cover_url(isbn_clean)),
                ("open_library", lambda: self.open_library.get_cover_url(isbn_clean, size)),
            ]
        
        for source_name, get_url in sources:
            try:
                url = get_url()
                if url:
                    self.logger.debug(f"Found cover from {source_name}: {url}")
                    return url
            except Exception as e:
                self.logger.debug(f"Failed to get cover from {source_name}: {e}")
        
        self.logger.warning(f"No cover found for ISBN: {isbn}")
        return None
    
    def get_book_data(self, isbn: str) -> Optional[Dict[str, Any]]:
        """
        Get book data from available sources.
        
        Args:
            isbn: Book ISBN
        
        Returns:
            Book data or None
        """
        isbn_clean = clean_isbn(isbn)
        if not isbn_clean:
            return None
        
        # Try Open Library first
        book = self.open_library.get_book_by_isbn(isbn_clean)
        if book:
            return book
        
        # Fallback to Google Books
        book = self.google_books.get_book_by_isbn(isbn_clean)
        if book:
            return book
        
        return None
