"""Base classes for book scraping."""
import asyncio
import logging
import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

import aiohttp
from aiohttp import ClientTimeout, TCPConnector

logger = logging.getLogger(__name__)


class SearchStrategy(Enum):
    """Search strategies in order of preference."""
    ISBN_DIRECT = "isbn_direct"      # Direct ISBN lookup (most reliable)
    API_QUERY = "api_query"          # Search via API
    SCRAPE_SEARCH = "scrape_search"  # Scrape search results
    GOOGLE_FALLBACK = "google_fallback"  # Google Books as universal fallback


@dataclass
class ScrapingResult:
    """Result of a scraping operation."""
    success: bool
    data: dict[str, Any] | None = None
    error: str | None = None
    source: str = ""
    strategy_used: SearchStrategy | None = None
    confidence: float = 0.0  # 0.0-1.0 confidence score
    raw_response: Any = field(default=None, repr=False)  # Debug info


@dataclass
class BookMetadata:
    """Standardized book metadata."""
    title: str = ""
    author: str = ""
    isbn: str = ""
    isbn13: str = ""
    isbn10: str = ""
    description: str = ""
    cover_url: str = ""
    publication_year: int | None = None
    page_count: int | None = None
    genre: str = ""
    language: str = ""
    publisher: str = ""
    average_rating: float | None = None
    ratings_count: int | None = None
    source: str = ""
    source_url: str = ""
    source_id: str = ""
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            k: v for k, v in {
                "title": self.title,
                "author": self.author,
                "isbn": self.isbn or self.isbn13 or self.isbn10,
                "isbn13": self.isbn13,
                "isbn10": self.isbn10,
                "description": self.description,
                "cover_url": self.cover_url,
                "publication_year": self.publication_year,
                "page_count": self.page_count,
                "genre": self.genre,
                "language": self.language,
                "publisher": self.publisher,
                "average_rating": self.average_rating,
                "ratings_count": self.ratings_count,
                "source": self.source,
                "source_url": self.source_url,
                "source_id": self.source_id,
            }.items() if v is not None and v != ""
        }


class BaseScraper(ABC):
    """Base class for all book scrapers.
    
    Provides:
    - Session management with rotation
    - Exponential backoff retry logic
    - Rate limiting
    - User-Agent rotation
    - Timeout handling
    """
    
    # Configuration
    REQUEST_DELAY_MIN: float = 0.5
    REQUEST_DELAY_MAX: float = 2.0
    MAX_RETRIES: int = 3
    BACKOFF_BASE: float = 2.0
    TIMEOUT_CONNECT: int = 10
    TIMEOUT_READ: int = 30
    
    # User-Agent rotation
    USER_AGENTS = [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2.1 Safari/605.1.15",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    ]
    
    # Optional proxy list for bypassing rate limits
    # Format: "http://user:pass@proxy:port" or "http://proxy:port"
    PROXY_LIST: list[str] | None = None
    
    def __init__(
        self,
        session: aiohttp.ClientSession | None = None,
        proxy_list: list[str] | None = None,
        use_cookies: bool = True,
    ):
        self._external_session = session is not None
        self._session = session
        self._last_request_time: float = 0
        self._lock = asyncio.Lock()
        self._logger = logging.getLogger(self.__class__.__name__)
        self._proxy_list = proxy_list or self.PROXY_LIST
        self._use_cookies = use_cookies
        self._cookie_jar: aiohttp.CookieJar | None = None
        # CookieJar will be created lazily in _get_session
        self._current_proxy: str | None = None
    
    @property
    @abstractmethod
    def source_name(self) -> str:
        """Name of the source (e.g., 'lubimyczytac', 'goodreads')."""
        pass
    
    def _get_random_user_agent(self) -> str:
        """Get random User-Agent."""
        return random.choice(self.USER_AGENTS)
    
    def _get_headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        """Get default headers with random User-Agent."""
        headers = {
            "User-Agent": self._get_random_user_agent(),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "pl-PL,pl;q=0.9,en-US;q=0.8,en;q=0.7",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "none",
            "Cache-Control": "max-age=0",
        }
        if extra:
            headers.update(extra)
        return headers
    
    def _get_random_proxy(self) -> str | None:
        """Get random proxy from the list."""
        if self._proxy_list:
            return random.choice(self._proxy_list)
        return None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session with optional proxy and cookies."""
        if self._session is None or self._session.closed:
            timeout = ClientTimeout(
                connect=self.TIMEOUT_CONNECT,
                total=self.TIMEOUT_READ
            )
            
            # Use proxy if available
            proxy = self._get_random_proxy()
            if proxy:
                self._current_proxy = proxy
                self._logger.debug(f"Using proxy: {proxy}")
            
            connector = TCPConnector(
                limit=10,
                limit_per_host=5,
                enable_cleanup_closed=True,
                force_close=True,
            )
            
            session_kwargs: dict[str, Any] = {
                "connector": connector,
                "timeout": timeout,
                "headers": self._get_headers(),
            }
            
            # Add cookie jar if enabled (create lazily when event loop is available)
            if self._use_cookies:
                if self._cookie_jar is None:
                    self._cookie_jar = aiohttp.CookieJar()
                session_kwargs["cookie_jar"] = self._cookie_jar
            
            self._session = aiohttp.ClientSession(**session_kwargs)
        
        return self._session
    
    async def _make_request(
        self,
        url: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        **kwargs: Any
    ) -> aiohttp.ClientResponse:
        """Make HTTP request with optional proxy."""
        session = await self._get_session()
        request_headers = self._get_headers()
        if headers:
            request_headers.update(headers)
        
        # Use proxy if configured
        proxy = self._current_proxy or self._get_random_proxy()
        if proxy:
            kwargs["proxy"] = proxy
        
        return await session.request(method, url, headers=request_headers, **kwargs)
    
    async def _rate_limited_request(
        self,
        url: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        **kwargs: Any
    ) -> aiohttp.ClientResponse:
        """Make rate-limited request with jitter and proxy support."""
        async with self._lock:
            # Calculate delay with jitter
            delay = random.uniform(self.REQUEST_DELAY_MIN, self.REQUEST_DELAY_MAX)
            await asyncio.sleep(delay)
        
        self._logger.debug(f"{method} {url}")
        return await self._make_request(url, method, headers, **kwargs)
    
    def _rotate_proxy(self) -> None:
        """Rotate to a different proxy for the next request."""
        if self._proxy_list:
            old_proxy = self._current_proxy
            self._current_proxy = self._get_random_proxy()
            if old_proxy != self._current_proxy:
                self._logger.info(f"Rotated proxy: {old_proxy} -> {self._current_proxy}")
    
    async def _fetch_with_retry(
        self,
        url: str,
        method: str = "GET",
        headers: dict[str, str] | None = None,
        acceptable_statuses: tuple[int, ...] = (200,),
        rotate_proxy_on_403: bool = True,
        **kwargs: Any
    ) -> ScrapingResult:
        """Fetch URL with exponential backoff retry and proxy rotation.
        
        Args:
            url: URL to fetch
            method: HTTP method
            headers: Additional headers
            acceptable_statuses: Status codes considered successful
            rotate_proxy_on_403: Whether to rotate proxy on rate limit
            **kwargs: Additional aiohttp arguments
            
        Returns:
            ScrapingResult with response or error
        """
        last_error: Exception | None = None
        
        for attempt in range(self.MAX_RETRIES):
            try:
                response = await self._rate_limited_request(
                    url, method, headers, **kwargs
                )
                
                if response.status in acceptable_statuses:
                    return ScrapingResult(
                        success=True,
                        raw_response=response,
                        source=self.source_name
                    )
                
                # If 403/429, might be blocked - retry with backoff and proxy rotation
                if response.status in (403, 429):
                    wait_time = self.BACKOFF_BASE ** attempt + random.uniform(0, 1)
                    self._logger.warning(
                        f"Rate limited (attempt {attempt + 1}), waiting {wait_time:.1f}s"
                    )
                    
                    # Rotate proxy for next attempt
                    if rotate_proxy_on_403 and self._proxy_list:
                        self._rotate_proxy()
                    
                    await asyncio.sleep(wait_time)
                    continue
                
                # Other error - return immediately
                return ScrapingResult(
                    success=False,
                    error=f"HTTP {response.status}",
                    source=self.source_name,
                    raw_response=response
                )
                
            except asyncio.TimeoutError as e:
                last_error = e
                wait_time = self.BACKOFF_BASE ** attempt
                self._logger.warning(f"Timeout (attempt {attempt + 1}), retrying in {wait_time:.1f}s")
                await asyncio.sleep(wait_time)
                
            except aiohttp.ClientError as e:
                last_error = e
                wait_time = self.BACKOFF_BASE ** attempt
                self._logger.warning(f"Client error (attempt {attempt + 1}): {e}")
                # Rotate proxy on connection errors
                if self._proxy_list:
                    self._rotate_proxy()
                await asyncio.sleep(wait_time)
        
        return ScrapingResult(
            success=False,
            error=f"Failed after {self.MAX_RETRIES} attempts: {last_error}",
            source=self.source_name
        )
    
    @abstractmethod
    async def search_by_isbn(self, isbn: str) -> ScrapingResult:
        """Search book by ISBN.
        
        Args:
            isbn: ISBN-10 or ISBN-13
            
        Returns:
            ScrapingResult with BookMetadata
        """
        pass
    
    @abstractmethod
    async def search_by_title(self, title: str, author: str | None = None) -> ScrapingResult:
        """Search book by title and optional author.
        
        Args:
            title: Book title
            author: Optional author name
            
        Returns:
            ScrapingResult with list of BookMetadata
        """
        pass
    
    async def close(self) -> None:
        """Close the HTTP session."""
        if not self._external_session and self._session and not self._session.closed:
            await self._session.close()
            self._session = None
    
    async def __aenter__(self) -> "BaseScraper":
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.close()


class APIClientMixin:
    """Mixin for API-based scrapers (like Google Books, OpenLibrary)."""
    
    async def _api_get(
        self,
        url: str,
        params: dict[str, Any] | None = None,
        headers: dict[str, str] | None = None
    ) -> ScrapingResult:
        """Make API GET request with error handling."""
        if not hasattr(self, '_session') or self._session is None or self._session.closed:
            session = await self._get_session()  # type: ignore
        else:
            session = self._session
        
        try:
            async with session.get(url, params=params, headers=headers) as response:
                if response.status == 200:
                    try:
                        data = await response.json()
                        return ScrapingResult(
                            success=True,
                            data=data,
                            source=self.source_name  # type: ignore
                        )
                    except Exception as e:
                        return ScrapingResult(
                            success=False,
                            error=f"JSON parse error: {e}",
                            source=self.source_name  # type: ignore
                        )
                else:
                    return ScrapingResult(
                        success=False,
                        error=f"HTTP {response.status}",
                        source=self.source_name  # type: ignore
                    )
        except Exception as e:
            return ScrapingResult(
                success=False,
                error=str(e),
                source=self.source_name  # type: ignore
            )
