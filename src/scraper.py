"""
Goodreads Scraper - Main scraping module.

Provides functionality to scrape book metadata and reviews from Goodreads.
Includes retry logic, rate limiting, and multiple output formats.
"""

import re
import time
import random
from pathlib import Path
from typing import Dict, List, Optional, Any, Union
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from tqdm import tqdm

import config
from src.utils import (
    setup_logger, clean_text, parse_rating, parse_count, 
    save_json, save_csv, format_timestamp, safe_filename, clean_isbn
)

logger = setup_logger(__name__)


class GoodreadsScraper:
    """Scraper for Goodreads book data and reviews."""
    
    def __init__(self, delay: float = config.DEFAULT_DELAY, 
                 max_retries: int = config.MAX_RETRIES):
        """
        Initialize Goodreads scraper.
        
        Args:
            delay: Delay between requests in seconds
            max_retries: Maximum number of retries for failed requests
        """
        self.delay = delay
        self.max_retries = max_retries
        self.base_url = config.GOODREADS_BASE_URL
        self.session = requests.Session()
        self.last_request_time = 0
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=max_retries,
            backoff_factor=config.BACKOFF_FACTOR,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        logger.info(f"Initialized GoodreadsScraper (delay={delay}s, max_retries={max_retries})")
    
    def _get_headers(self) -> Dict[str, str]:
        """Get randomized request headers."""
        return {
            "User-Agent": random.choice(config.USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
            "Accept-Encoding": "gzip, deflate, br",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
    
    def _rate_limit(self) -> None:
        """Enforce rate limiting between requests."""
        elapsed = time.time() - self.last_request_time
        if elapsed < self.delay:
            sleep_time = self.delay - elapsed + random.uniform(0.1, 0.5)
            time.sleep(sleep_time)
        self.last_request_time = time.time()
    
    def _make_request(self, url: str, retries: int = 0) -> Optional[BeautifulSoup]:
        """
        Make HTTP request and return parsed BeautifulSoup object.
        
        Args:
            url: URL to request
            retries: Current retry count
        
        Returns:
            BeautifulSoup object or None if failed
        """
        self._rate_limit()
        
        try:
            response = self.session.get(
                url,
                headers=self._get_headers(),
                timeout=config.REQUEST_TIMEOUT,
            )
            response.raise_for_status()
            return BeautifulSoup(response.content, 'lxml')
        
        except requests.exceptions.HTTPError as e:
            if response.status_code == 404:
                logger.error(f"Page not found: {url}")
                return None
            elif response.status_code == 429:
                if retries < self.max_retries:
                    wait_time = (2 ** retries) + random.uniform(1, 3)
                    logger.warning(f"Rate limited. Waiting {wait_time:.1f}s...")
                    time.sleep(wait_time)
                    return self._make_request(url, retries + 1)
            logger.error(f"HTTP error {response.status_code}: {e}")
            return None
        
        except requests.exceptions.RequestException as e:
            if retries < self.max_retries:
                wait_time = (2 ** retries) + random.uniform(0.5, 1.5)
                logger.warning(f"Request failed, retrying in {wait_time:.1f}s: {e}")
                time.sleep(wait_time)
                return self._make_request(url, retries + 1)
            logger.error(f"Request failed after {self.max_retries} retries: {e}")
            return None
    
    def scrape_book(self, book_id: Union[int, str]) -> Optional[Dict[str, Any]]:
        """
        Scrape book metadata from Goodreads.
        
        Args:
            book_id: Goodreads book ID
        
        Returns:
            Dictionary with book metadata or None if failed
        """
        url = f"{self.base_url}/book/show/{book_id}"
        logger.info(f"Scraping book: {url}")
        
        soup = self._make_request(url)
        if not soup:
            return None
        
        try:
            book_data = {
                "book_id": str(book_id),
                "url": url,
                "scraped_at": format_timestamp(),
            }
            
            # Title - try multiple selectors
            title = self._extract_title(soup)
            book_data["title"] = title
            
            # Author
            author = self._extract_author(soup)
            book_data["author"] = author
            
            # Description
            description = self._extract_description(soup)
            book_data["description"] = description
            
            # Rating
            rating = self._extract_rating(soup)
            book_data["rating"] = rating
            
            # Rating count
            rating_count = self._extract_rating_count(soup)
            book_data["rating_count"] = rating_count
            
            # Review count
            review_count = self._extract_review_count(soup)
            book_data["review_count"] = review_count
            
            # ISBN
            isbn, isbn13 = self._extract_isbn(soup)
            book_data["isbn"] = isbn
            book_data["isbn13"] = isbn13
            
            # Pages
            pages = self._extract_pages(soup)
            book_data["pages"] = pages
            
            # Publication info
            pub_info = self._extract_publication_info(soup)
            book_data.update(pub_info)
            
            # Genres
            genres = self._extract_genres(soup)
            book_data["genres"] = genres
            
            # Cover image
            cover_url = self._extract_cover_url(soup)
            book_data["cover_url"] = cover_url
            
            # Series info
            series = self._extract_series(soup)
            book_data["series"] = series
            
            logger.info(f"Successfully scraped: {title} by {author}")
            return book_data
            
        except Exception as e:
            logger.error(f"Error parsing book data: {e}")
            return None
    
    def _extract_title(self, soup: BeautifulSoup) -> str:
        """Extract book title."""
        # Try data-testid attribute first (modern layout)
        title_elem = soup.find(attrs={"data-testid": "bookTitle"})
        if title_elem:
            return clean_text(title_elem.get_text())
        
        # Try h1 with id
        title_elem = soup.find("h1", id="bookTitle")
        if title_elem:
            return clean_text(title_elem.get_text())
        
        # Try meta tag
        meta_title = soup.find("meta", property="og:title")
        if meta_title:
            return clean_text(meta_title.get("content", ""))
        
        # Fallback to any h1
        h1 = soup.find("h1")
        if h1:
            return clean_text(h1.get_text())
        
        return "Unknown Title"
    
    def _extract_author(self, soup: BeautifulSoup) -> str:
        """Extract author name."""
        # Try data-testid attribute
        author_elem = soup.find("a", attrs={"data-testid": "name"})
        if author_elem:
            return clean_text(author_elem.get_text())
        
        # Try author class
        author_elem = soup.find("a", class_=re.compile(r"authorName"))
        if author_elem:
            return clean_text(author_elem.get_text())
        
        # Try span with author
        author_elem = soup.find("span", itemprop="author")
        if author_elem:
            return clean_text(author_elem.get_text())
        
        return "Unknown Author"
    
    def _extract_description(self, soup: BeautifulSoup) -> str:
        """Extract book description."""
        # Try data-testid
        desc_elem = soup.find("div", attrs={"data-testid": "description"})
        if desc_elem:
            # Remove "Show more" button text
            for span in desc_elem.find_all("span", class_=re.compile(r"Button__label")):
                span.decompose()
            return clean_text(desc_elem.get_text())
        
        # Try id
        desc_elem = soup.find("div", id="description")
        if desc_elem:
            # Get the expanded version if available
            spans = desc_elem.find_all("span")
            if len(spans) > 1:
                return clean_text(spans[-1].get_text())
            return clean_text(desc_elem.get_text())
        
        # Try meta description
        meta_desc = soup.find("meta", attrs={"name": "description"})
        if meta_desc:
            return clean_text(meta_desc.get("content", ""))
        
        return ""
    
    def _extract_rating(self, soup: BeautifulSoup) -> Optional[float]:
        """Extract average rating."""
        # Try data-testid
        rating_elem = soup.find("div", attrs={"data-testid": "rating"})
        if rating_elem:
            return parse_rating(rating_elem.get_text())
        
        # Try span with rating
        rating_elem = soup.find("span", class_=re.compile(r"rating"))
        if rating_elem:
            return parse_rating(rating_elem.get_text())
        
        # Try meta
        meta_rating = soup.find("meta", itemprop="ratingValue")
        if meta_rating:
            return parse_rating(meta_rating.get("content", ""))
        
        return None
    
    def _extract_rating_count(self, soup: BeautifulSoup) -> Optional[int]:
        """Extract rating count."""
        # Try data-testid
        count_elem = soup.find("span", attrs={"data-testid": "ratingsCount"})
        if count_elem:
            return parse_count(count_elem.get_text())
        
        # Try meta
        meta_count = soup.find("meta", itemprop="ratingCount")
        if meta_count:
            return parse_count(meta_count.get("content", ""))
        
        # Try text search
        text = soup.get_text()
        match = re.search(r'(\d[,\d]*)\s*ratings', text)
        if match:
            return parse_count(match.group(1))
        
        return None
    
    def _extract_review_count(self, soup: BeautifulSoup) -> Optional[int]:
        """Extract review count."""
        # Try data-testid
        count_elem = soup.find("span", attrs={"data-testid": "reviewsCount"})
        if count_elem:
            return parse_count(count_elem.get_text())
        
        # Try meta
        meta_count = soup.find("meta", itemprop="reviewCount")
        if meta_count:
            return parse_count(meta_count.get("content", ""))
        
        # Try text search
        text = soup.get_text()
        match = re.search(r'(\d[,\d]*)\s*reviews', text)
        if match:
            return parse_count(match.group(1))
        
        return None
    
    def _extract_isbn(self, soup: BeautifulSoup) -> tuple:
        """Extract ISBN-10 and ISBN-13."""
        isbn10 = None
        isbn13 = None
        
        # Look for ISBN in page text
        text = soup.get_text()
        
        # ISBN-13
        match13 = re.search(r'ISBN13[\s:]*(\d{13})', text, re.IGNORECASE)
        if match13:
            isbn13 = match13.group(1)
        
        # ISBN-10
        match10 = re.search(r'ISBN[\s:]*(\d[\d\-]*[Xx]?)', text, re.IGNORECASE)
        if match10:
            isbn10 = match10.group(1).replace("-", "")
        
        # Try structured data
        for elem in soup.find_all(["div", "span", "p"]):
            text = elem.get_text()
            if "ISBN" in text:
                if not isbn13:
                    match = re.search(r'(\d{13})', text)
                    if match:
                        isbn13 = match.group(1)
                if not isbn10:
                    match = re.search(r'(\d[\d\-]*[Xx]?)', text)
                    if match:
                        isbn10 = match.group(1).replace("-", "")
        
        return isbn10, isbn13
    
    def _extract_pages(self, soup: BeautifulSoup) -> Optional[int]:
        """Extract number of pages."""
        text = soup.get_text()
        match = re.search(r'(\d+)\s*pages?', text, re.IGNORECASE)
        if match:
            return int(match.group(1))
        return None
    
    def _extract_publication_info(self, soup: BeautifulSoup) -> dict:
        """Extract publication information."""
        info = {
            "publisher": None,
            "publish_date": None,
            "first_publish_date": None,
        }
        
        # Try to find publication details
        text = soup.get_text()
        
        # Publisher
        pub_match = re.search(r'Published\s+(?:by\s+)?([^\d]+)', text, re.IGNORECASE)
        if pub_match:
            info["publisher"] = clean_text(pub_match.group(1))
        
        # Publication date
        date_match = re.search(r'Published\s+([^\n]+)', text, re.IGNORECASE)
        if date_match:
            info["publish_date"] = clean_text(date_match.group(1))
        
        # First published
        first_match = re.search(r'first published\s+([^\n]+)', text, re.IGNORECASE)
        if first_match:
            info["first_publish_date"] = clean_text(first_match.group(1))
        
        return info
    
    def _extract_genres(self, soup: BeautifulSoup) -> List[str]:
        """Extract book genres."""
        genres = []
        
        # Try data-testid
        genre_container = soup.find("div", attrs={"data-testid": "genresList"})
        if genre_container:
            for link in genre_container.find_all("a"):
                genre = clean_text(link.get_text())
                if genre:
                    genres.append(genre)
        
        # Try shelves
        if not genres:
            shelves = soup.find_all("a", class_=re.compile(r"shelf"))
            for shelf in shelves:
                genre = clean_text(shelf.get_text())
                if genre and genre not in genres:
                    genres.append(genre)
        
        # Try genre links
        if not genres:
            for link in soup.find_all("a", href=re.compile(r"/genres/")):
                genre = clean_text(link.get_text())
                if genre and genre not in genres:
                    genres.append(genre)
        
        return genres
    
    def _extract_cover_url(self, soup: BeautifulSoup) -> Optional[str]:
        """Extract cover image URL."""
        # Try meta
        meta_image = soup.find("meta", property="og:image")
        if meta_image:
            return meta_image.get("content")
        
        # Try img with id
        img = soup.find("img", id="coverImage")
        if img:
            return img.get("src")
        
        # Try any large image
        for img in soup.find_all("img"):
            src = img.get("src", "")
            if "goodreads" in src and ("cover" in src or "book" in src):
                return src
        
        return None
    
    def _extract_series(self, soup: BeautifulSoup) -> Optional[Dict]:
        """Extract series information."""
        series_info = {"name": None, "position": None}
        
        # Look for series info
        for elem in soup.find_all(["div", "a", "span"]):
            text = elem.get_text()
            match = re.search(r'(.+?)\s*#(\d+(?:\.\d+)?)', text)
            if match and ("series" in text.lower() or elem.get("href", "").startswith("/series/")):
                series_info["name"] = clean_text(match.group(1))
                series_info["position"] = match.group(2)
                break
        
        return series_info if series_info["name"] else None
    
    def scrape_reviews(self, book_id: Union[int, str], 
                       max_pages: int = config.DEFAULT_MAX_REVIEW_PAGES,
                       rating_filter: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Scrape reviews for a book.
        
        Note: Goodreads reviews now require JavaScript rendering.
        This method uses alternative approaches and may have limitations.
        
        Args:
            book_id: Goodreads book ID
            max_pages: Maximum number of review pages to scrape
            rating_filter: Filter by rating (1-5 stars)
        
        Returns:
            List of review dictionaries
        """
        reviews = []
        base_url = f"{self.base_url}/book/reviews/{book_id}"
        
        params = {}
        if rating_filter:
            params["rating"] = rating_filter
        
        logger.info(f"Scraping reviews for book {book_id} (max_pages={max_pages})")
        
        for page in range(1, max_pages + 1):
            params["page"] = page
            url = f"{base_url}?{'&'.join(f'{k}={v}' for k, v in params.items())}"
            
            soup = self._make_request(url)
            if not soup:
                break
            
            page_reviews = self._parse_reviews(soup)
            if not page_reviews:
                logger.info(f"No more reviews found at page {page}")
                break
            
            reviews.extend(page_reviews)
            logger.info(f"Scraped {len(page_reviews)} reviews from page {page}")
            
            # Check if there's a next page
            if not self._has_next_page(soup):
                break
        
        logger.info(f"Total reviews scraped: {len(reviews)}")
        return reviews
    
    def _parse_reviews(self, soup: BeautifulSoup) -> List[Dict[str, Any]]:
        """Parse reviews from page."""
        reviews = []
        
        # Try to find review elements
        review_elements = soup.find_all("article", class_=re.compile(r"review"))
        
        if not review_elements:
            # Fallback to other selectors
            review_elements = soup.find_all("div", class_=re.compile(r"review"))
        
        for elem in review_elements:
            review = self._parse_single_review(elem)
            if review:
                reviews.append(review)
        
        return reviews
    
    def _parse_single_review(self, elem: BeautifulSoup) -> Optional[Dict[str, Any]]:
        """Parse a single review element."""
        try:
            review = {}
            
            # Reviewer name
            reviewer_elem = elem.find("a", class_=re.compile(r"user"))
            if reviewer_elem:
                review["reviewer"] = clean_text(reviewer_elem.get_text())
            
            # Rating
            rating_elem = elem.find("span", class_=re.compile(r"rating"))
            if rating_elem:
                review["rating"] = parse_rating(rating_elem.get_text())
            
            # Review text
            text_elem = elem.find("div", class_=re.compile(r"reviewText|content"))
            if text_elem:
                review["text"] = clean_text(text_elem.get_text())
            
            # Date
            date_elem = elem.find("span", class_=re.compile(r"date"))
            if date_elem:
                review["date"] = clean_text(date_elem.get_text())
            
            # Likes
            likes_elem = elem.find("span", class_=re.compile(r"likes?"))
            if likes_elem:
                review["likes"] = parse_count(likes_elem.get_text())
            
            return review if review.get("text") else None
            
        except Exception as e:
            logger.debug(f"Error parsing review: {e}")
            return None
    
    def _has_next_page(self, soup: BeautifulSoup) -> bool:
        """Check if there's a next page of reviews."""
        next_link = soup.find("a", class_=re.compile(r"next"))
        if next_link:
            return True
        
        # Check for pagination
        pagination = soup.find("div", class_=re.compile(r"pagination"))
        if pagination:
            next_btn = pagination.find("a", text=re.compile(r"next|›", re.I))
            return next_btn is not None
        
        return False
    
    def scrape_multiple_books(self, book_ids: List[Union[int, str]], 
                              output_dir: Union[str, Path] = config.DATA_DIR,
                              output_format: str = config.DEFAULT_FORMAT,
                              with_covers: bool = False,
                              cover_downloader = None,
                              show_progress: bool = True) -> List[Dict[str, Any]]:
        """
        Scrape multiple books and save to file.
        
        Args:
            book_ids: List of Goodreads book IDs
            output_dir: Directory to save output files
            output_format: Output format ('json' or 'csv')
            with_covers: Also download covers
            cover_downloader: CoverDownloader instance (required if with_covers=True)
            show_progress: Show progress bar
        
        Returns:
            List of scraped book data
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        books = []
        failed = []
        
        iterator = tqdm(book_ids, desc="Scraping books") if show_progress else book_ids
        
        for book_id in iterator:
            book = self.scrape_book(book_id)
            if book:
                books.append(book)
            else:
                failed.append(book_id)
        
        # Save results
        timestamp = format_timestamp()
        
        if output_format == "json":
            output_file = output_dir / f"books_{timestamp}.json"
            save_json(books, output_file)
        else:
            output_file = output_dir / f"books_{timestamp}.csv"
            save_csv(books, output_file)
        
        logger.info(f"Saved {len(books)} books to {output_file}")
        
        if failed:
            failed_file = output_dir / f"failed_{timestamp}.txt"
            with open(failed_file, 'w') as f:
                f.write('\n'.join(str(bid) for bid in failed))
            logger.warning(f"Failed to scrape {len(failed)} books. See {failed_file}")
        
        # Download covers if requested
        if with_covers and cover_downloader:
            isbns = [b.get("isbn13") or b.get("isbn") for b in books if b.get("isbn13") or b.get("isbn")]
            if isbns:
                cover_downloader.download_covers(isbns)
        
        return books
