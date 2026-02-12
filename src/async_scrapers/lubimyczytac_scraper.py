"""LubimyCzytac.pl scraper with multiple search strategies."""
import json
import logging
import re
from typing import Any
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup

from .base import BaseScraper, ScrapingResult, BookMetadata, SearchStrategy

logger = logging.getLogger(__name__)


class LubimyCzytacScraper(BaseScraper):
    """LubimyCzytac.pl scraper with improved search strategies.
    
    Strategies (in order):
    1. Direct search via szukaj/ksiazki (for ISBN)
    2. API suggestions endpoint (for title)
    3. Scrape search results page (fallback)
    """
    
    BASE_URL = "https://lubimyczytac.pl"
    
    @property
    def source_name(self) -> str:
        return "lubimyczytac"
    
    def _clean_text(self, text: str | None) -> str:
        """Clean text from HTML entities and whitespace."""
        if not text:
            return ""
        text = text.replace("&quot;", '"').replace("&amp;", "&")
        text = text.replace("&#34;", '"').replace("&#39;", "'")
        return text.strip()
    
    def _parse_book_page(self, html: str, book_id: str, expected_isbn: str | None = None, source_url: str | None = None) -> BookMetadata | None:
        """Parse book details from LubimyCzytac.pl book page.
        
        Args:
            html: HTML content of the book page
            book_id: Book ID
            expected_isbn: Expected ISBN for validation
            source_url: Full source URL if known
            
        Returns:
            BookMetadata or None
        """
        soup = BeautifulSoup(html, "html.parser")
        
        book = BookMetadata(
            source="lubimyczytac",
            source_url=source_url or f"{self.BASE_URL}/ksiazka/{book_id}",
            source_id=book_id,
        )
        
        # Title - try multiple selectors
        title_selectors = [
            'h1.book__title',
            'h1.title',
            '[data-testid="book-title"]',
            'meta[property="og:title"]',
        ]
        for selector in title_selectors:
            elem = soup.select_one(selector)
            if elem:
                if selector.startswith("meta"):
                    book.title = self._clean_text(elem.get("content", ""))
                else:
                    book.title = self._clean_text(elem.get_text())
                if book.title:
                    # Clean up common suffixes
                    book.title = re.sub(r'\s*-\s*LubimyCzytac\.pl$', '', book.title)
                    break
        
        # Author - try multiple selectors
        author_selectors = [
            'a.author',
            '.author__name',
            '[data-testid="author-link"]',
            'a[href*="/autor/"]',
        ]
        for selector in author_selectors:
            elem = soup.select_one(selector)
            if elem:
                book.author = self._clean_text(elem.get_text())
                if book.author:
                    break
        
        # Description
        desc_selectors = [
            '#sBookDescriptionLong',
            '.book__description',
            '[data-testid="book-description"]',
            'meta[property="og:description"]',
        ]
        for selector in desc_selectors:
            elem = soup.select_one(selector)
            if elem:
                if selector.startswith("meta"):
                    book.description = self._clean_text(elem.get("content", ""))
                else:
                    # Remove "...more" and "(less)"
                    for span in elem.find_all("span", style=re.compile(r'display:\s*none', re.I)):
                        span.decompose()
                    text = elem.get_text(separator=' ', strip=True)
                    text = re.sub(r'\s+', ' ', text)
                    text = re.sub(r'\.\.\.\s*more$', '', text)
                    text = re.sub(r'\s*\(less\)$', '', text)
                    book.description = text
                if book.description:
                    break
        
        # Cover image
        cover_selectors = [
            'img.book__cover',
            '.book-cover img',
            '[data-testid="book-cover"] img',
            'meta[property="og:image"]',
        ]
        for selector in cover_selectors:
            elem = soup.select_one(selector)
            if elem:
                if selector.startswith("meta"):
                    book.cover_url = elem.get("content", "")
                else:
                    book.cover_url = elem.get("src") or elem.get("data-src", "")
                if book.cover_url:
                    break
        
        # ISBN - look in multiple places
        if expected_isbn:
            book.isbn = expected_isbn
        
        # Try to find ISBN on page
        isbn_selectors = [
            '.book__isbn',
            '[data-testid="book-isbn"]',
        ]
        for selector in isbn_selectors:
            elem = soup.select_one(selector)
            if elem:
                isbn_text = elem.get_text()
                isbn_match = re.search(r'(\d[\d\-]{8,}\d)', isbn_text)
                if isbn_match:
                    book.isbn = isbn_match.group(1).replace("-", "")
                    if len(book.isbn) == 13:
                        book.isbn13 = book.isbn
                    elif len(book.isbn) == 10:
                        book.isbn10 = book.isbn
                    break
        
        # Page count
        page_selectors = [
            '.book__pages',
            '[data-testid="book-pages"]',
        ]
        for selector in page_selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text()
                match = re.search(r'(\d+)\s*str', text, re.I)
                if match:
                    book.page_count = int(match.group(1))
                    break
        
        # Publication year
        year_selectors = [
            '.book__year',
            '[data-testid="book-year"]',
        ]
        for selector in year_selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text()
                match = re.search(r'(\d{4})', text)
                if match:
                    book.publication_year = int(match.group(1))
                    break
        
        # Genre
        genre_selectors = [
            '.book__category a',
            '.book__categories a',
            '[data-testid="book-genre"]',
        ]
        for selector in genre_selectors:
            elem = soup.select_one(selector)
            if elem:
                book.genre = self._clean_text(elem.get_text())
                break
        
        # Rating (LubimyCzytac uses 1-10 scale)
        rating_selectors = [
            '.book__rating',
            '[data-testid="book-rating"]',
        ]
        for selector in rating_selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text()
                match = re.search(r'(\d+(?:[.,]\d+)?)', text.replace(",", "."))
                if match:
                    rating = float(match.group(1))
                    # Convert from 10-scale to 5-scale
                    book.average_rating = round(rating / 2, 2)
                    break
        
        if not book.title:
            logger.warning(f"Could not parse title for book ID {book_id}")
            return None
        
        return book
    
    def _extract_book_url_from_search(self, html: str) -> tuple[str, str] | None:
        """Extract book URL and ID from search results page.
        
        Returns:
            Tuple of (book_id, full_url_path) or None
        """
        soup = BeautifulSoup(html, "html.parser")
        
        # Try to find first book link with full URL (including slug)
        book_links = soup.select('a[href*="/ksiazka/"]')
        for link in book_links:
            href = link.get("href", "")
            # Skip the "add book" link
            if href == '/ksiazka/dodaj':
                continue
            # Match full URL with slug: /ksiazka/12345/title-slug
            match = re.search(r'/ksiazka/(\d+)/[^/"\']+', href)
            if match:
                book_id = match.group(1)
                return book_id, href
            # Fallback: match just ID
            match = re.search(r'/ksiazka/(\d+)', href)
            if match:
                return match.group(1), href
        
        # Try other patterns in HTML
        patterns = [
            r'href="(/ksiazka/\d+/[^"]+)"',
            r'data-book-url="(/ksiazka/[^"]+)"',
        ]
        for pattern in patterns:
            match = re.search(pattern, html)
            if match:
                href = match.group(1)
                id_match = re.search(r'/ksiazka/(\d+)', href)
                if id_match:
                    return id_match.group(1), href
        
        return None
    
    async def search_by_isbn(self, isbn: str) -> ScrapingResult:
        """Search book by ISBN on LubimyCzytac.pl.
        
        Strategy:
        1. Search via szukaj/ksiazki
        2. Extract book ID from results
        3. Scrape book details page
        
        Args:
            isbn: ISBN-10 or ISBN-13
            
        Returns:
            ScrapingResult with BookMetadata
        """
        clean_isbn = isbn.replace("-", "").replace(" ", "").strip()
        
        try:
            # Search via general search
            search_url = f"{self.BASE_URL}/szukaj/ksiazki?phrase={clean_isbn}&main_search=1"
            
            result = await self._fetch_with_retry(search_url)
            
            if not result.success:
                return ScrapingResult(
                    success=False,
                    error=f"Search failed: {result.error}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            response = result.raw_response
            html = await response.text()
            
            # Extract book URL and ID from search results
            book_info = self._extract_book_url_from_search(html)
            
            if not book_info:
                return ScrapingResult(
                    success=False,
                    error=f"Book not found on LubimyCzytac.pl for ISBN: {isbn}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            book_id, book_path = book_info
            
            # book_path might be a full URL or relative path
            if book_path.startswith('http'):
                book_url = book_path
            else:
                book_url = f"{self.BASE_URL}{book_path}"
            book_result = await self._fetch_with_retry(book_url)
            
            if not book_result.success:
                return ScrapingResult(
                    success=False,
                    error=f"Failed to fetch book details: {book_result.error}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            book_html = await book_result.raw_response.text()
            book = self._parse_book_page(book_html, book_id, clean_isbn, book_url)
            
            if not book:
                return ScrapingResult(
                    success=False,
                    error="Failed to parse book details",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            return ScrapingResult(
                success=True,
                data=book.to_dict(),
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH,
                confidence=0.9 if book.isbn == clean_isbn else 0.7
            )
            
        except Exception as e:
            logger.error(f"Error searching LubimyCzytac.pl for ISBN {isbn}: {e}")
            return ScrapingResult(
                success=False,
                error=str(e),
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH
            )
    
    async def search_by_title(self, title: str, author: str | None = None) -> ScrapingResult:
        """Search books by title on LubimyCzytac.pl.
        
        Strategies (in order):
        1. Try API suggestions endpoint
        2. Scrape search results page
        
        Args:
            title: Book title
            author: Optional author name
            
        Returns:
            ScrapingResult with list of BookMetadata
        """
        clean_title = title.strip()
        
        # Try API first
        api_result = await self._search_api(clean_title)
        if api_result.success:
            return api_result
        
        # Fallback to scraping
        return await self._search_scrape(clean_title, author)
    
    async def _search_api(self, title: str) -> ScrapingResult:
        """Search using the suggestions API."""
        try:
            encoded_title = quote_plus(title)
            url = f"{self.BASE_URL}/searcher/getsuggestions?phrase={encoded_title}"
            
            result = await self._fetch_with_retry(url)
            
            if not result.success:
                return ScrapingResult(
                    success=False,
                    error=f"API request failed: {result.error}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.API_QUERY
                )
            
            response = result.raw_response
            text = await response.text()
            
            # Parse JSON
            try:
                data = json.loads(text)
            except json.JSONDecodeError as e:
                logger.debug(f"API returned non-JSON: {text[:200]}")
                return ScrapingResult(
                    success=False,
                    error=f"Invalid JSON response: {e}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.API_QUERY
                )
            
            if not isinstance(data, list):
                return ScrapingResult(
                    success=False,
                    error="Unexpected API response format",
                    source=self.source_name,
                    strategy_used=SearchStrategy.API_QUERY
                )
            
            books = []
            for item in data:
                if item.get("category") != "book":
                    continue
                
                try:
                    book_id = str(item.get("id", ""))
                    if not book_id:
                        continue
                    
                    # Decode escaped strings
                    book_title = self._clean_text(
                        item.get("title", "").encode().decode('unicode_escape', errors='ignore')
                    )
                    
                    # Get author
                    authors = item.get("authors", [])
                    author_name = ""
                    if authors and isinstance(authors, list) and len(authors) > 0:
                        author_name = self._clean_text(
                            authors[0].get("fullname", "").encode().decode('unicode_escape', errors='ignore')
                        )
                    
                    # Cover URL
                    cover = item.get("cover", "")
                    if cover:
                        cover = cover.replace("\\/", "/")
                    
                    book = BookMetadata(
                        title=book_title,
                        author=author_name,
                        cover_url=cover,
                        source="lubimyczytac",
                        source_url=f"{self.BASE_URL}/ksiazka/{book_id}",
                        source_id=book_id,
                    )
                    
                    books.append(book.to_dict())
                except Exception as e:
                    logger.warning(f"Error parsing API item: {e}")
                    continue
            
            if not books:
                return ScrapingResult(
                    success=False,
                    error="No books found in API response",
                    source=self.source_name,
                    strategy_used=SearchStrategy.API_QUERY
                )
            
            return ScrapingResult(
                success=True,
                data={"results": books, "count": len(books)},
                source=self.source_name,
                strategy_used=SearchStrategy.API_QUERY,
                confidence=0.8
            )
            
        except Exception as e:
            logger.error(f"Error in API search: {e}")
            return ScrapingResult(
                success=False,
                error=str(e),
                source=self.source_name,
                strategy_used=SearchStrategy.API_QUERY
            )
    
    async def _search_scrape(self, title: str, author: str | None = None) -> ScrapingResult:
        """Search by scraping the search results page."""
        try:
            query = title
            if author:
                query = f"{title} {author}"
            
            encoded_query = quote_plus(query)
            url = f"{self.BASE_URL}/szukaj/ksiazki?phrase={encoded_query}&main_search=1"
            
            result = await self._fetch_with_retry(url)
            
            if not result.success:
                return ScrapingResult(
                    success=False,
                    error=f"Search failed: {result.error}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            response = result.raw_response
            html = await response.text()
            soup = BeautifulSoup(html, "html.parser")
            
            books = []
            
            # Try multiple selectors for book results
            result_selectors = [
                '.book-list .book',
                '.search-results .book',
                '[data-testid="book-result"]',
                '.authorAllBooks__single',
            ]
            
            book_elements = []
            for selector in result_selectors:
                book_elements = soup.select(selector)
                if book_elements:
                    logger.debug(f"Found {len(book_elements)} books with selector: {selector}")
                    break
            
            for elem in book_elements[:10]:  # Limit to 10 results
                try:
                    # Find link with book ID
                    link = elem.select_one('a[href*="/ksiazka/"]')
                    if not link:
                        continue
                    
                    href = link.get("href", "")
                    match = re.search(r'/ksiazka/(\d+)', href)
                    if not match:
                        continue
                    
                    book_id = match.group(1)
                    
                    # Title
                    title_elem = (
                        elem.select_one('.book__title') or
                        elem.select_one('.title') or
                        elem.select_one('h3')
                    )
                    book_title = self._clean_text(title_elem.get_text()) if title_elem else ""
                    
                    # Author
                    author_elem = elem.select_one('a[href*="/autor/"]')
                    book_author = self._clean_text(author_elem.get_text()) if author_elem else ""
                    
                    # Cover
                    cover_elem = elem.select_one('img')
                    cover_url = ""
                    if cover_elem:
                        cover_url = cover_elem.get("src") or cover_elem.get("data-src", "")
                    
                    book = BookMetadata(
                        title=book_title,
                        author=book_author,
                        cover_url=cover_url,
                        source="lubimyczytac",
                        source_url=f"{self.BASE_URL}/ksiazka/{book_id}",
                        source_id=book_id,
                    )
                    
                    if book.title:
                        books.append(book.to_dict())
                except Exception as e:
                    logger.warning(f"Error parsing search result: {e}")
                    continue
            
            if not books:
                return ScrapingResult(
                    success=False,
                    error=f"No books found for query: {title}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            return ScrapingResult(
                success=True,
                data={"results": books, "count": len(books)},
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH,
                confidence=0.7
            )
            
        except Exception as e:
            logger.error(f"Error in scrape search: {e}")
            return ScrapingResult(
                success=False,
                error=str(e),
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH
            )
