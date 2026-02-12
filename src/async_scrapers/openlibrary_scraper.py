"""OpenLibrary API client - open data book search."""
import logging
import re
from typing import Any

from .base import BaseScraper, ScrapingResult, BookMetadata, SearchStrategy, APIClientMixin

logger = logging.getLogger(__name__)


class OpenLibraryScraper(BaseScraper, APIClientMixin):
    """OpenLibrary API scraper.
    
    OpenLibrary provides open bibliographic data.
    Good as a secondary fallback when Google Books doesn't have the book.
    """
    
    BASE_URL = "https://openlibrary.org"
    COVERS_URL = "https://covers.openlibrary.org"
    
    @property
    def source_name(self) -> str:
        return "openlibrary"
    
    def _get_cover_url(self, cover_id: int | None, isbn: str | None = None) -> str:
        """Get cover URL from OpenLibrary.
        
        Args:
            cover_id: OpenLibrary cover ID
            isbn: ISBN for fallback
            
        Returns:
            Cover URL or empty string
        """
        if cover_id:
            return f"{self.COVERS_URL}/b/id/{cover_id}-L.jpg"
        if isbn:
            return f"{self.COVERS_URL}/b/isbn/{isbn}-L.jpg"
        return ""
    
    def _parse_book(self, data: dict[str, Any], isbn: str | None = None) -> BookMetadata | None:
        """Parse OpenLibrary book data into BookMetadata."""
        try:
            # Get authors
            authors = []
            for author in data.get("authors", []):
                if isinstance(author, dict):
                    author_name = author.get("name", "")
                    if not author_name and "key" in author:
                        # Author is a reference, we'll use empty for now
                        pass
                    if author_name:
                        authors.append(author_name)
            
            # Get ISBNs
            isbn13 = ""
            isbn10 = ""
            if isbn:
                if len(isbn) == 13:
                    isbn13 = isbn
                else:
                    isbn10 = isbn
            
            # Get cover
            cover_id = data.get("covers", [None])[0] if data.get("covers") else None
            cover_url = self._get_cover_url(cover_id, isbn13 or isbn10 or isbn)
            
            # Parse publish year
            pub_year = None
            if data.get("publish_date"):
                year_match = re.search(r'(\d{4})', data["publish_date"])
                if year_match:
                    try:
                        pub_year = int(year_match.group(1))
                    except ValueError:
                        pass
            elif data.get("first_publish_year"):
                try:
                    pub_year = int(data["first_publish_year"])
                except ValueError:
                    pass
            
            return BookMetadata(
                title=data.get("title", ""),
                author=", ".join(authors),
                isbn=isbn13 or isbn10 or isbn or "",
                isbn13=isbn13,
                isbn10=isbn10,
                description=data.get("description", {}).get("value", "") if isinstance(data.get("description"), dict) else data.get("description", ""),
                cover_url=cover_url,
                publication_year=pub_year,
                page_count=data.get("number_of_pages"),
                genre=data.get("subjects", [""])[0] if data.get("subjects") else "",
                publisher=data.get("publishers", [""])[0] if data.get("publishers") else "",
                source="openlibrary",
                source_url=f"{self.BASE_URL}{data.get('key', '')}",
                source_id=data.get("key", "").replace("/books/", ""),
            )
        except Exception as e:
            logger.error(f"Error parsing OpenLibrary book: {e}")
            return None
    
    async def search_by_isbn(self, isbn: str) -> ScrapingResult:
        """Search book by ISBN using OpenLibrary API.
        
        Args:
            isbn: ISBN-10 or ISBN-13
            
        Returns:
            ScrapingResult with BookMetadata
        """
        clean_isbn = isbn.replace("-", "").replace(" ", "").strip()
        
        # Try ISBN-13 format first
        url = f"{self.BASE_URL}/isbn/{clean_isbn}.json"
        
        result = await self._api_get(url)
        
        if not result.success:
            return ScrapingResult(
                success=False,
                error=f"OpenLibrary API error: {result.error}",
                source=self.source_name,
                strategy_used=SearchStrategy.ISBN_DIRECT
            )
        
        data = result.data
        if not data or not data.get("title"):
            return ScrapingResult(
                success=False,
                error=f"Book not found on OpenLibrary for ISBN: {isbn}",
                source=self.source_name,
                strategy_used=SearchStrategy.ISBN_DIRECT
            )
        
        book = self._parse_book(data, clean_isbn)
        
        if not book:
            return ScrapingResult(
                success=False,
                error="Failed to parse book data from OpenLibrary",
                source=self.source_name,
                strategy_used=SearchStrategy.ISBN_DIRECT
            )
        
        return ScrapingResult(
            success=True,
            data=book.to_dict(),
            source=self.source_name,
            strategy_used=SearchStrategy.ISBN_DIRECT,
            confidence=0.9
        )
    
    async def search_by_title(self, title: str, author: str | None = None) -> ScrapingResult:
        """Search books by title using OpenLibrary search API.
        
        Args:
            title: Book title
            author: Optional author name
            
        Returns:
            ScrapingResult with list of BookMetadata
        """
        # Build search query
        query = title
        if author:
            query = f"{title} author:({author})"
        
        url = f"{self.BASE_URL}/search.json"
        params = {
            "q": query,
            "limit": 10,
            "fields": "key,title,author_name,first_publish_year,cover_i,isbn,number_of_pages_median,publisher,subject",
        }
        
        result = await self._api_get(url, params=params)
        
        if not result.success:
            return ScrapingResult(
                success=False,
                error=f"OpenLibrary API error: {result.error}",
                source=self.source_name,
                strategy_used=SearchStrategy.API_QUERY
            )
        
        data = result.data or {}
        docs = data.get("docs", [])
        
        if not docs:
            return ScrapingResult(
                success=False,
                error=f"No books found on OpenLibrary for query: {query}",
                source=self.source_name,
                strategy_used=SearchStrategy.API_QUERY
            )
        
        books = []
        for doc in docs:
            try:
                isbns = doc.get("isbn", [])
                isbn = isbns[0] if isbns else ""
                cover_id = doc.get("cover_i")
                
                book = BookMetadata(
                    title=doc.get("title", ""),
                    author=", ".join(doc.get("author_name", [])) if doc.get("author_name") else "",
                    isbn=isbn,
                    cover_url=self._get_cover_url(cover_id, isbn),
                    publication_year=doc.get("first_publish_year"),
                    page_count=doc.get("number_of_pages_median"),
                    genre=doc.get("subject", [""])[0] if doc.get("subject") else "",
                    publisher=doc.get("publisher", [""])[0] if doc.get("publisher") else "",
                    source="openlibrary",
                    source_url=f"{self.BASE_URL}{doc.get('key', '')}",
                    source_id=doc.get("key", "").replace("/works/", ""),
                )
                
                if book.title:
                    books.append(book.to_dict())
            except Exception as e:
                logger.warning(f"Error parsing OpenLibrary doc: {e}")
                continue
        
        return ScrapingResult(
            success=True,
            data={"results": books, "count": len(books)},
            source=self.source_name,
            strategy_used=SearchStrategy.API_QUERY,
            confidence=0.75 if books else 0.0
        )
