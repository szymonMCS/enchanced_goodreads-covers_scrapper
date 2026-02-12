"""Google Books API client - reliable fallback for all book searches."""
import logging
from typing import Any

from .base import BaseScraper, ScrapingResult, BookMetadata, SearchStrategy, APIClientMixin

logger = logging.getLogger(__name__)


class GoogleBooksScraper(BaseScraper, APIClientMixin):
    """Google Books API scraper.
    
    Google Books API is the most reliable fallback because:
    - It has official API with good rate limits
    - Supports ISBN, title, author searches
    - Returns structured JSON data
    - Has good coverage of international books
    """
    
    BASE_URL = "https://www.googleapis.com/books/v1/volumes"
    
    @property
    def source_name(self) -> str:
        return "google_books"
    
    def _parse_volume(self, item: dict[str, Any]) -> BookMetadata | None:
        """Parse Google Books volume into BookMetadata."""
        try:
            volume_info = item.get("volumeInfo", {})
            
            # Get ISBNs
            isbn13 = ""
            isbn10 = ""
            for identifier in volume_info.get("industryIdentifiers", []):
                if identifier.get("type") == "ISBN_13":
                    isbn13 = identifier.get("identifier", "")
                elif identifier.get("type") == "ISBN_10":
                    isbn10 = identifier.get("identifier", "")
            
            # Get cover image - prefer larger sizes
            cover_url = ""
            image_links = volume_info.get("imageLinks", {})
            for size in ["extraLarge", "large", "medium", "small", "thumbnail"]:
                if size in image_links:
                    cover_url = image_links[size]
                    break
            
            # Parse published date
            pub_year = None
            pub_date = volume_info.get("publishedDate", "")
            if pub_date:
                try:
                    pub_year = int(pub_date.split("-")[0])
                except (ValueError, IndexError):
                    pass
            
            # Get rating
            avg_rating = volume_info.get("averageRating")
            ratings_count = volume_info.get("ratingsCount")
            
            return BookMetadata(
                title=volume_info.get("title", ""),
                author=", ".join(volume_info.get("authors", [])) if volume_info.get("authors") else "",
                isbn=isbn13 or isbn10,
                isbn13=isbn13,
                isbn10=isbn10,
                description=volume_info.get("description", ""),
                cover_url=cover_url,
                publication_year=pub_year,
                page_count=volume_info.get("pageCount"),
                genre=volume_info.get("categories", [""])[0] if volume_info.get("categories") else "",
                language=volume_info.get("language", ""),
                publisher=volume_info.get("publisher", ""),
                average_rating=float(avg_rating) if avg_rating else None,
                ratings_count=int(ratings_count) if ratings_count else None,
                source="google_books",
                source_url=volume_info.get("infoLink", ""),
                source_id=item.get("id", ""),
            )
        except Exception as e:
            logger.error(f"Error parsing Google Books volume: {e}")
            return None
    
    async def search_by_isbn(self, isbn: str) -> ScrapingResult:
        """Search book by ISBN using Google Books API.
        
        Args:
            isbn: ISBN-10 or ISBN-13
            
        Returns:
            ScrapingResult with BookMetadata
        """
        clean_isbn = isbn.replace("-", "").replace(" ", "").strip()
        
        params = {
            "q": f"isbn:{clean_isbn}",
            "maxResults": 1,
            "projection": "full",
        }
        
        result = await self._api_get(self.BASE_URL, params=params)
        
        if not result.success:
            return ScrapingResult(
                success=False,
                error=f"Google Books API error: {result.error}",
                source=self.source_name,
                strategy_used=SearchStrategy.ISBN_DIRECT
            )
        
        data = result.data or {}
        items = data.get("items", [])
        
        if not items:
            return ScrapingResult(
                success=False,
                error=f"Book not found on Google Books for ISBN: {isbn}",
                source=self.source_name,
                strategy_used=SearchStrategy.ISBN_DIRECT
            )
        
        book = self._parse_volume(items[0])
        
        if not book or not book.title:
            return ScrapingResult(
                success=False,
                error="Failed to parse book data from Google Books",
                source=self.source_name,
                strategy_used=SearchStrategy.ISBN_DIRECT
            )
        
        return ScrapingResult(
            success=True,
            data=book.to_dict(),
            source=self.source_name,
            strategy_used=SearchStrategy.ISBN_DIRECT,
            confidence=0.95 if (book.isbn13 == clean_isbn or book.isbn10 == clean_isbn) else 0.8
        )
    
    async def search_by_title(self, title: str, author: str | None = None) -> ScrapingResult:
        """Search books by title and optional author.
        
        Args:
            title: Book title
            author: Optional author name
            
        Returns:
            ScrapingResult with list of BookMetadata
        """
        # Build search query
        query = title
        if author:
            query = f"{title} author:{author}"
        
        params = {
            "q": query,
            "maxResults": 10,
            "projection": "full",
            "orderBy": "relevance",
        }
        
        result = await self._api_get(self.BASE_URL, params=params)
        
        if not result.success:
            return ScrapingResult(
                success=False,
                error=f"Google Books API error: {result.error}",
                source=self.source_name,
                strategy_used=SearchStrategy.API_QUERY
            )
        
        data = result.data or {}
        items = data.get("items", [])
        
        if not items:
            return ScrapingResult(
                success=False,
                error=f"No books found for query: {query}",
                source=self.source_name,
                strategy_used=SearchStrategy.API_QUERY
            )
        
        books = []
        for item in items:
            book = self._parse_volume(item)
            if book and book.title:
                books.append(book.to_dict())
        
        return ScrapingResult(
            success=True,
            data={"results": books, "count": len(books)},
            source=self.source_name,
            strategy_used=SearchStrategy.API_QUERY,
            confidence=0.8 if books else 0.0
        )
