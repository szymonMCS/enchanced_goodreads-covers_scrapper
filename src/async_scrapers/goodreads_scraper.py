"""Goodreads scraper with Cloudflare protection handling."""
import logging
import re
from typing import Any
from urllib.parse import quote_plus

from bs4 import BeautifulSoup

from .base import BaseScraper, ScrapingResult, BookMetadata, SearchStrategy

logger = logging.getLogger(__name__)


class GoodreadsScraper(BaseScraper):
    """Goodreads scraper with Cloudflare protection handling.
    
    Note: Goodreads has Cloudflare protection that may block scraping.
    This scraper implements:
    1. Multiple retry strategies with proxy rotation
    2. Cookie persistence across requests
    3. User-Agent rotation (inherited from BaseScraper)
    4. Rate limiting with jitter
    
    To further improve bypass, you can:
    - Set PROXY_LIST with residential proxies
    - Use longer delays between requests
    - Consider Selenium fallback for critical requests (see docs)
    """
    
    BASE_URL = "https://www.goodreads.com"
    
    # Goodreads specific configuration
    # Increase delays to avoid triggering protection
    REQUEST_DELAY_MIN: float = 1.0
    REQUEST_DELAY_MAX: float = 3.0
    MAX_RETRIES: int = 5  # More retries for Goodreads
    
    @property
    def source_name(self) -> str:
        return "goodreads"
    
    @classmethod
    def with_proxies(cls, proxy_list: list[str]) -> "GoodreadsScraper":
        """Create scraper with proxy list for bypassing rate limits.
        
        Args:
            proxy_list: List of proxy URLs (e.g., ["http://user:pass@proxy:port"])
            
        Returns:
            Configured GoodreadsScraper instance
        """
        instance = cls()
        instance._proxy_list = proxy_list
        return instance
    
    def _parse_book_page(self, html: str, book_id: str) -> BookMetadata | None:
        """Parse book page HTML.
        
        Uses many selectors because Goodreads frequently changes their layout.
        """
        soup = BeautifulSoup(html, "html.parser")
        
        book = BookMetadata(
            source="goodreads",
            source_url=f"{self.BASE_URL}/book/show/{book_id}",
            source_id=book_id,
        )
        
        page_text = soup.get_text()
        
        # Title - try many selectors
        title_selectors = [
            'h1[data-testid="bookTitle"]',
            'h1.bookTitle',
            '.BookPageTitleSection__title h1',
            '#bookTitle',
            'meta[property="og:title"]',
        ]
        for selector in title_selectors:
            elem = soup.select_one(selector)
            if elem:
                if selector.startswith("meta"):
                    book.title = elem.get("content", "").strip()
                else:
                    book.title = elem.get_text(strip=True)
                if book.title and book.title != "Goodreads":
                    break
        
        # Clean title
        if book.title:
            book.title = re.sub(r'\s*\(\s*Goodreads\s*\)$', '', book.title, flags=re.I)
        
        # Author
        author_selectors = [
            'a[class*="authorName"]',
            '.AuthorLink__name',
            '[data-testid="name"]',
            '.ContributorLink__name',
            'a[href*="/author/show/"]',
        ]
        for selector in author_selectors:
            elem = soup.select_one(selector)
            if elem:
                book.author = elem.get_text(strip=True)
                if book.author:
                    break
        
        # Description
        desc_selectors = [
            '[data-testid="description"]',
            '#description',
            '.BookPageMetadataSection__description',
            '.bookDescription',
            '[data-testid="expandable-description"]',
        ]
        for selector in desc_selectors:
            elem = soup.select_one(selector)
            if elem:
                # Remove collapsed content
                for span in elem.find_all("span", style=re.compile(r'display:\s*none', re.I)):
                    span.decompose()
                text = elem.get_text(separator=' ', strip=True)
                text = re.sub(r'\.\.\.\s*more\s*$', '', text, flags=re.I)
                text = re.sub(r'\s*\(less\)\s*$', '', text, flags=re.I)
                book.description = text
                if book.description:
                    break
        
        # Cover
        cover_selectors = [
            ('img[data-testid="bookCover"]', 'src'),
            ('#coverImage', 'src'),
            ('.BookCover__image img', 'src'),
            ('.bookCover img', 'src'),
            ('meta[property="og:image"]', 'content'),
        ]
        for selector, attr in cover_selectors:
            elem = soup.select_one(selector)
            if elem and elem.get(attr):
                book.cover_url = elem[attr]
                if book.cover_url and 'goodreads' in book.cover_url:
                    break
        
        # ISBN
        isbn_patterns = [
            r'ISBN13[\s:]*([\d-]{13,})',
            r'ISBN[\s:]*([\d-]{10,})',
        ]
        for pattern in isbn_patterns:
            match = re.search(pattern, page_text, re.I)
            if match:
                isbn_clean = match.group(1).replace("-", "").replace(" ", "")
                book.isbn = isbn_clean
                if len(isbn_clean) == 13:
                    book.isbn13 = isbn_clean
                elif len(isbn_clean) == 10:
                    book.isbn10 = isbn_clean
                break
        
        # Publication year
        year_patterns = [
            r'(?:published|first published)[\s]+(\d{4})',
            r'(\d{4})[\s]*(?:edition|publication)',
        ]
        for pattern in year_patterns:
            match = re.search(pattern, page_text, re.I)
            if match:
                try:
                    book.publication_year = int(match.group(1))
                    break
                except ValueError:
                    pass
        
        # Page count
        page_match = re.search(r'(\d+)[\s]+pages', page_text, re.I)
        if page_match:
            try:
                book.page_count = int(page_match.group(1))
            except ValueError:
                pass
        
        # Rating
        rating_selectors = [
            '[data-testid="averageRating"]',
            '.RatingStatistics__rating',
            'span.average',
        ]
        for selector in rating_selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                match = re.search(r'(\d+\.?\d*)', text)
                if match:
                    try:
                        book.average_rating = float(match.group(1))
                        break
                    except ValueError:
                        pass
        
        # Rating count
        count_selectors = [
            '[data-testid="ratingsCount"]',
            '.RatingStatistics__meta',
        ]
        for selector in count_selectors:
            elem = soup.select_one(selector)
            if elem:
                text = elem.get_text(strip=True)
                match = re.search(r'([\d,]+)', text)
                if match:
                    try:
                        book.ratings_count = int(match.group(1).replace(",", ""))
                        break
                    except ValueError:
                        pass
        
        # Genres
        genre_selectors = [
            '.BookPageMetadataSection__genres a',
            '.bookPageGenreLink',
            '[data-testid="genres"] a',
        ]
        genres = []
        for selector in genre_selectors:
            elems = soup.select(selector)
            if elems:
                for elem in elems[:3]:
                    genre = elem.get_text(strip=True)
                    if genre and genre not in genres:
                        genres.append(genre)
                break
        if genres:
            book.genre = ", ".join(genres)
        
        if not book.title:
            return None
        
        return book
    
    async def search_by_isbn(self, isbn: str) -> ScrapingResult:
        """Search book by ISBN.
        
        Strategy:
        1. Try to search via /search?q=isbn:{isbn}
        2. Extract book ID from results
        3. Scrape book page
        
        Note: May be blocked by Cloudflare.
        
        Args:
            isbn: ISBN-10 or ISBN-13
            
        Returns:
            ScrapingResult with BookMetadata
        """
        clean_isbn = isbn.replace("-", "").replace(" ", "").strip()
        
        try:
            # Search using the search page
            search_url = f"{self.BASE_URL}/search?q={clean_isbn}"
            
            result = await self._fetch_with_retry(
                search_url,
                acceptable_statuses=(200, 302)  # Allow redirect
            )
            
            if not result.success:
                return ScrapingResult(
                    success=False,
                    error=f"Search request failed: {result.error}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            response = result.raw_response
            
            # Check if redirected to book page
            if response.status == 302 or '/book/show/' in str(response.url):
                # Extract book ID from URL
                url_str = str(response.url)
                match = re.search(r'/book/show/(\d+)', url_str)
                if match:
                    book_id = match.group(1)
                    return await self._fetch_and_parse_book(book_id, clean_isbn)
            
            # Parse search results
            html = await response.text()
            soup = BeautifulSoup(html, "html.parser")
            
            # Find first book link
            book_links = soup.select('a[href*="/book/show/"]')
            if not book_links:
                return ScrapingResult(
                    success=False,
                    error=f"Book not found on Goodreads for ISBN: {isbn}",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            # Extract book ID from first link
            href = book_links[0].get("href", "")
            match = re.search(r'/book/show/(\d+)', href)
            if not match:
                return ScrapingResult(
                    success=False,
                    error="Could not extract book ID from search results",
                    source=self.source_name,
                    strategy_used=SearchStrategy.SCRAPE_SEARCH
                )
            
            book_id = match.group(1)
            return await self._fetch_and_parse_book(book_id, clean_isbn)
            
        except Exception as e:
            logger.error(f"Error searching Goodreads for ISBN {isbn}: {e}")
            return ScrapingResult(
                success=False,
                error=str(e),
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH
            )
    
    async def _fetch_and_parse_book(self, book_id: str, isbn: str | None = None) -> ScrapingResult:
        """Fetch and parse a specific book by ID."""
        book_url = f"{self.BASE_URL}/book/show/{book_id}"
        
        result = await self._fetch_with_retry(book_url)
        
        if not result.success:
            return ScrapingResult(
                success=False,
                error=f"Failed to fetch book: {result.error}",
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH
            )
        
        html = await result.raw_response.text()
        book = self._parse_book_page(html, book_id)
        
        if not book:
            return ScrapingResult(
                success=False,
                error="Failed to parse book page",
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH
            )
        
        if isbn:
            book.isbn = isbn
        
        return ScrapingResult(
            success=True,
            data=book.to_dict(),
            source=self.source_name,
            strategy_used=SearchStrategy.SCRAPE_SEARCH,
            confidence=0.85 if (book.isbn == isbn or book.isbn13 == isbn) else 0.75
        )
    
    async def search_by_title(self, title: str, author: str | None = None) -> ScrapingResult:
        """Search books by title.
        
        Args:
            title: Book title
            author: Optional author name
            
        Returns:
            ScrapingResult with list of BookMetadata
        """
        query = title
        if author:
            query = f"{title} {author}"
        
        encoded_query = quote_plus(query)
        search_url = f"{self.BASE_URL}/search?q={encoded_query}"
        
        result = await self._fetch_with_retry(search_url)
        
        if not result.success:
            return ScrapingResult(
                success=False,
                error=f"Search failed: {result.error}",
                source=self.source_name,
                strategy_used=SearchStrategy.SCRAPE_SEARCH
            )
        
        html = await result.raw_response.text()
        soup = BeautifulSoup(html, "html.parser")
        
        books = []
        
        # Try multiple result selectors
        result_selectors = [
            'tr[itemtype="http://schema.org/Book"]',
            '.bookCover',
            '[data-testid="bookCover"]',
            '.elementList .bookTitle',
            '.BookListItem',
            '.book',
        ]
        
        book_elements = []
        for selector in result_selectors:
            book_elements = soup.select(selector)
            if book_elements:
                break
        
        # Fallback: find any book links
        if not book_elements:
            book_elements = soup.select('a[href*="/book/show/"]')
        
        seen_ids = set()
        
        for elem in book_elements[:10]:
            try:
                # Get book ID
                href = elem.get("href", "")
                if not href:
                    link = elem.select_one('a[href*="/book/show/"]')
                    if link:
                        href = link.get("href", "")
                
                match = re.search(r'/book/show/(\d+)', href)
                if not match:
                    continue
                
                book_id = match.group(1)
                if book_id in seen_ids:
                    continue
                seen_ids.add(book_id)
                
                # Title
                title_elem = (
                    elem.select_one('a.bookTitle') or
                    elem.select_one('[data-testid="bookTitle"]') or
                    elem.select_one('span[itemprop="name"]')
                )
                book_title = ""
                if title_elem:
                    book_title = title_elem.get_text(strip=True)
                
                # Author
                author_elem = (
                    elem.select_one('a.authorName') or
                    elem.select_one('[data-testid="authorName"]') or
                    elem.select_one('span[itemprop="author"]')
                )
                book_author = ""
                if author_elem:
                    book_author = author_elem.get_text(strip=True)
                
                # Cover
                cover_elem = elem.select_one('img')
                cover_url = ""
                if cover_elem:
                    cover_url = cover_elem.get("src") or cover_elem.get("data-src", "")
                
                # Rating
                rating_elem = elem.select_one('span.minirating, .RatingStatistics__rating')
                avg_rating = None
                if rating_elem:
                    text = rating_elem.get_text(strip=True)
                    match = re.search(r'(\d+\.?\d*)', text)
                    if match:
                        try:
                            avg_rating = float(match.group(1))
                        except ValueError:
                            pass
                
                book = BookMetadata(
                    title=book_title,
                    author=book_author,
                    cover_url=cover_url,
                    average_rating=avg_rating,
                    source="goodreads",
                    source_url=f"{self.BASE_URL}/book/show/{book_id}",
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
