"""Unified book search across multiple sources with automatic fallback."""
import asyncio
import logging
from dataclasses import dataclass
from typing import Any

import aiohttp

from .base import ScrapingResult, BookMetadata, SearchStrategy
from .google_books_scraper import GoogleBooksScraper
from .openlibrary_scraper import OpenLibraryScraper
from .lubimyczytac_scraper import LubimyCzytacScraper
from .goodreads_scraper import GoodreadsScraper

logger = logging.getLogger(__name__)


@dataclass
class BookSearchResult:
    """Result of unified book search."""
    success: bool
    data: dict[str, Any] | None = None
    results: list[dict[str, Any]] | None = None  # For multi-result searches
    sources_tried: list[str] = None
    source: str = ""
    confidence: float = 0.0
    error: str | None = None
    
    def __post_init__(self):
        if self.sources_tried is None:
            self.sources_tried = []


class UnifiedBookSearch:
    """Unified book search across multiple sources.
    
    Search order for ISBN:
    1. Google Books API (most reliable)
    2. OpenLibrary API (open data)
    3. LubimyCzytac.pl (Polish books)
    4. Goodreads (last resort, may be blocked)
    
    Search order for Title:
    1. Google Books API
    2. OpenLibrary API
    3. LubimyCzytac.pl
    4. Goodreads
    """
    
    def __init__(self, session: aiohttp.ClientSession | None = None):
        self._external_session = session is not None
        self._session = session
        self._scrapers: dict[str, Any] = {}
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(connect=10, total=30)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session
    
    async def _get_scraper(self, name: str) -> Any:
        """Get or create scraper instance."""
        if name not in self._scrapers:
            session = await self._get_session()
            if name == "google_books":
                self._scrapers[name] = GoogleBooksScraper(session)
            elif name == "openlibrary":
                self._scrapers[name] = OpenLibraryScraper(session)
            elif name == "lubimyczytac":
                self._scrapers[name] = LubimyCzytacScraper(session)
            elif name == "goodreads":
                self._scrapers[name] = GoodreadsScraper(session)
        return self._scrapers[name]
    
    async def search_by_isbn(
        self,
        isbn: str,
        preferred_sources: list[str] | None = None
    ) -> BookSearchResult:
        """Search book by ISBN across all sources.
        
        Tries sources in order until one succeeds.
        
        Args:
            isbn: ISBN-10 or ISBN-13
            preferred_sources: Optional list of preferred source names
                (e.g., ["lubimyczytac", "google_books"])
        
        Returns:
            BookSearchResult with book data
        """
        clean_isbn = isbn.replace("-", "").replace(" ", "").strip()
        
        # Default order: APIs first (reliable), then scrapers
        source_order = preferred_sources or [
            "google_books",
            "openlibrary",
            "lubimyczytac",
            "goodreads",
        ]
        
        sources_tried = []
        errors = []
        
        for source_name in source_order:
            try:
                logger.info(f"Trying {source_name} for ISBN: {clean_isbn}")
                scraper = await self._get_scraper(source_name)
                result: ScrapingResult = await scraper.search_by_isbn(clean_isbn)
                sources_tried.append(source_name)
                
                if result.success and result.data:
                    logger.info(f"Found book on {source_name}: {result.data.get('title', 'Unknown')}")
                    return BookSearchResult(
                        success=True,
                        data=result.data,
                        sources_tried=sources_tried,
                        source=source_name,
                        confidence=result.confidence
                    )
                else:
                    error_msg = result.error or "No data"
                    logger.debug(f"{source_name} failed: {error_msg}")
                    errors.append(f"{source_name}: {error_msg}")
                    
            except Exception as e:
                logger.error(f"Error with {source_name}: {e}")
                sources_tried.append(source_name)
                errors.append(f"{source_name}: {str(e)}")
        
        # All sources failed
        return BookSearchResult(
            success=False,
            sources_tried=sources_tried,
            error=f"Book not found in any source. Errors: {'; '.join(errors)}"
        )
    
    async def search_by_title(
        self,
        title: str,
        author: str | None = None,
        preferred_sources: list[str] | None = None
    ) -> BookSearchResult:
        """Search books by title across all sources.
        
        Tries sources in order and returns results from first successful source.
        
        Args:
            title: Book title
            author: Optional author name
            preferred_sources: Optional list of preferred source names
        
        Returns:
            BookSearchResult with list of books
        """
        source_order = preferred_sources or [
            "google_books",
            "openlibrary",
            "lubimyczytac",
            "goodreads",
        ]
        
        sources_tried = []
        errors = []
        
        for source_name in source_order:
            try:
                logger.info(f"Trying {source_name} for title: {title}")
                scraper = await self._get_scraper(source_name)
                result: ScrapingResult = await scraper.search_by_title(title, author)
                sources_tried.append(source_name)
                
                if result.success and result.data:
                    results = result.data.get("results", [])
                    count = result.data.get("count", len(results))
                    logger.info(f"Found {count} books on {source_name}")
                    return BookSearchResult(
                        success=True,
                        results=results,
                        sources_tried=sources_tried,
                        source=source_name,
                        confidence=result.confidence
                    )
                else:
                    error_msg = result.error or "No data"
                    logger.debug(f"{source_name} failed: {error_msg}")
                    errors.append(f"{source_name}: {error_msg}")
                    
            except Exception as e:
                logger.error(f"Error with {source_name}: {e}")
                sources_tried.append(source_name)
                errors.append(f"{source_name}: {str(e)}")
        
        # All sources failed
        return BookSearchResult(
            success=False,
            sources_tried=sources_tried,
            error=f"No books found in any source. Errors: {'; '.join(errors)}"
        )
    
    async def search_all_sources(
        self,
        isbn: str | None = None,
        title: str | None = None,
        author: str | None = None,
    ) -> dict[str, Any]:
        """Search all sources and return combined results.
        
        This runs all searches in parallel and returns combined results,
        useful for comparing data from multiple sources.
        
        Args:
            isbn: Optional ISBN to search
            title: Optional title to search
            author: Optional author name
        
        Returns:
            Dictionary with results from each source
        """
        results = {
            "isbn": isbn,
            "title": title,
            "author": author,
            "sources": {},
            "best_match": None,
        }
        
        async def try_source(name: str) -> tuple[str, ScrapingResult | None]:
            try:
                scraper = await self._get_scraper(name)
                if isbn:
                    result = await scraper.search_by_isbn(isbn)
                else:
                    result = await scraper.search_by_title(title or "", author)
                return name, result
            except Exception as e:
                logger.error(f"Error with {name}: {e}")
                return name, None
        
        # Run all searches in parallel
        tasks = [
            try_source("google_books"),
            try_source("openlibrary"),
            try_source("lubimyczytac"),
            try_source("goodreads"),
        ]
        
        source_results = await asyncio.gather(*tasks, return_exceptions=True)
        
        best_confidence = 0.0
        best_result = None
        
        for item in source_results:
            if isinstance(item, Exception):
                continue
            name, result = item
            if result:
                results["sources"][name] = {
                    "success": result.success,
                    "data": result.data,
                    "confidence": result.confidence,
                    "error": result.error,
                }
                
                # Track best match
                if result.success and result.confidence > best_confidence:
                    best_confidence = result.confidence
                    best_result = {
                        "source": name,
                        "data": result.data,
                        "confidence": result.confidence,
                    }
            else:
                results["sources"][name] = {"success": False, "error": "No response"}
        
        results["best_match"] = best_result
        return results
    
    async def enrich_book_data(
        self,
        base_data: dict[str, Any],
        sources: list[str] | None = None
    ) -> dict[str, Any]:
        """Enrich book data by fetching from multiple sources.
        
        Takes base data (e.g., from one source) and tries to fill in missing
        fields from other sources.
        
        Args:
            base_data: Base book data to enrich
            sources: Sources to try for enrichment
        
        Returns:
            Enriched book data
        """
        enriched = dict(base_data)
        isbn = base_data.get("isbn") or base_data.get("isbn13") or base_data.get("isbn10")
        
        if not isbn:
            logger.warning("Cannot enrich without ISBN")
            return enriched
        
        source_order = sources or ["openlibrary", "google_books", "lubimyczytac", "goodreads"]
        
        for source_name in source_order:
            # Skip if this is already the source of our base data
            if base_data.get("source") == source_name:
                continue
            
            try:
                scraper = await self._get_scraper(source_name)
                result = await scraper.search_by_isbn(isbn)
                
                if result.success and result.data:
                    # Merge missing fields
                    for key, value in result.data.items():
                        if not enriched.get(key) and value:
                            enriched[key] = value
                            enriched[f"{key}_source"] = source_name
                            
            except Exception as e:
                logger.debug(f"Failed to enrich from {source_name}: {e}")
                continue
        
        return enriched
    
    async def close(self) -> None:
        """Close all scrapers and session."""
        for scraper in self._scrapers.values():
            try:
                await scraper.close()
            except Exception:
                pass
        
        if not self._external_session and self._session and not self._session.closed:
            await self._session.close()
    
    async def __aenter__(self) -> "UnifiedBookSearch":
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Async context manager exit."""
        await self.close()
