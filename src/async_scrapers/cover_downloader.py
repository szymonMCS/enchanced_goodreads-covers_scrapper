"""Async book cover downloader module.

Downloads book covers from Open Library and Google Books APIs
with support for multiple sizes and fallback sources.
"""
import asyncio
import logging
from pathlib import Path
from typing import List, Optional, Tuple
from io import BytesIO

import aiohttp
from PIL import Image
from tqdm import tqdm

from .base import BaseScraper, APIClientMixin
from .openlibrary_scraper import OpenLibraryScraper
from .google_books_scraper import GoogleBooksScraper

logger = logging.getLogger(__name__)


class CoverDownloader:
    """Async downloader for book covers with multiple source support."""
    
    # Cover size mappings
    SIZES = {
        "S": "S",  # Small ~100px
        "M": "M",  # Medium ~200px
        "L": "L",  # Large ~400px
    }
    
    DEFAULT_SIZE = "L"
    
    def __init__(self, output_dir: Path | str = "./covers", delay: float = 0.5):
        """Initialize cover downloader.
        
        Args:
            output_dir: Directory to save covers
            delay: Delay between downloads in seconds
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self._last_download_time: float = 0
        self._lock = asyncio.Lock()
        self._session: aiohttp.ClientSession | None = None
        self._openlibrary = OpenLibraryScraper()
        self._google_books = GoogleBooksScraper()
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(connect=10, total=30)
            self._session = aiohttp.ClientSession(timeout=timeout)
        return self._session
    
    async def _rate_limit(self) -> None:
        """Enforce rate limiting between downloads."""
        async with self._lock:
            import time
            elapsed = time.time() - self._last_download_time
            if elapsed < self.delay:
                await asyncio.sleep(self.delay - elapsed)
            self._last_download_time = time.time()
    
    def _clean_isbn(self, isbn: str) -> str:
        """Clean ISBN by removing non-alphanumeric characters."""
        import re
        return re.sub(r'[^0-9X]', '', isbn.upper())
    
    async def download_cover(
        self,
        isbn: str,
        size: str = "L",
        filename: Optional[str] = None,
        prefer_source: str = "open_library"
    ) -> Optional[Path]:
        """Download cover for a single ISBN.
        
        Args:
            isbn: Book ISBN
            size: Cover size (S, M, L)
            filename: Optional custom filename (without extension)
            prefer_source: Preferred source ('open_library' or 'google_books')
        
        Returns:
            Path to downloaded file or None if failed
        """
        isbn_clean = self._clean_isbn(isbn)
        if not isbn_clean:
            logger.warning(f"Invalid ISBN: {isbn}")
            return None
        
        # Determine filename
        if not filename:
            filename = f"{isbn_clean}_{size.upper()}"
        
        output_path = self.output_dir / f"{filename}.jpg"
        
        # Skip if already exists
        if output_path.exists():
            logger.debug(f"Cover already exists: {output_path}")
            return output_path
        
        # Get cover URL
        cover_url = None
        if prefer_source == "open_library":
            cover_url = self._openlibrary._get_cover_url(None, isbn_clean)
            if not cover_url:
                # Try Google Books fallback
                book = await self._google_books.get_book_by_isbn(isbn_clean)
                if book:
                    cover_url = book.get("cover_url")
        else:
            # Try Google Books first
            result = await self._google_books.search_by_isbn(isbn_clean)
            if result.success and result.data:
                cover_url = result.data.get("cover_url")
            if not cover_url:
                # Fallback to Open Library
                cover_url = self._openlibrary._get_cover_url(None, isbn_clean)
        
        if not cover_url:
            logger.warning(f"No cover URL found for ISBN: {isbn}")
            return None
        
        # Download cover
        await self._rate_limit()
        
        try:
            session = await self._get_session()
            headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
                "Accept": "image/jpeg,image/png,image/*",
            }
            
            async with session.get(cover_url, headers=headers) as response:
                if response.status != 200:
                    logger.warning(f"Failed to download cover for {isbn}: HTTP {response.status}")
                    return None
                
                # Check content type
                content_type = response.headers.get('Content-Type', '')
                if not content_type.startswith('image/'):
                    logger.warning(f"Invalid content type for {isbn}: {content_type}")
                    return None
                
                # Read image data
                image_data = BytesIO(await response.read())
                
                # Check content size (skip if too small - likely placeholder)
                content_length = len(image_data.getvalue())
                if content_length < 100:
                    logger.warning(f"Cover too small for {isbn}, likely placeholder")
                    return None
                
                # Validate image
                try:
                    img = Image.open(image_data)
                    img.verify()  # Verify it's a valid image
                    image_data.seek(0)  # Reset position
                except Exception as e:
                    logger.warning(f"Invalid image data for {isbn}: {e}")
                    return None
                
                # Save to file
                with open(output_path, 'wb') as f:
                    f.write(image_data.read())
                
                logger.info(f"Downloaded cover for {isbn}: {output_path}")
                return output_path
                
        except Exception as e:
            logger.error(f"Failed to download cover for {isbn}: {e}")
        
        return None
    
    async def download_covers(
        self,
        isbns: List[str],
        size: str = "L",
        prefer_source: str = "open_library",
        show_progress: bool = True
    ) -> Tuple[List[Path], List[str]]:
        """Download covers for multiple ISBNs concurrently.
        
        Args:
            isbns: List of ISBNs
            size: Cover size (S, M, L)
            prefer_source: Preferred source
            show_progress: Show progress bar
        
        Returns:
            Tuple of (successful downloads, failed ISBNs)
        """
        successful = []
        failed = []
        
        # Create semaphore to limit concurrent downloads
        semaphore = asyncio.Semaphore(5)
        
        async def download_with_limit(isbn: str) -> Tuple[Optional[Path], str]:
            async with semaphore:
                result = await self.download_cover(isbn, size, prefer_source=prefer_source)
                return result, isbn
        
        # Create tasks
        tasks = [download_with_limit(isbn) for isbn in isbns]
        
        # Execute with progress bar
        if show_progress:
            iterator = tqdm(
                asyncio.as_completed(tasks),
                total=len(tasks),
                desc="Downloading covers"
            )
        else:
            iterator = asyncio.as_completed(tasks)
        
        for coro in iterator:
            result, isbn = await coro
            if result:
                successful.append(result)
            else:
                failed.append(isbn)
        
        logger.info(f"Downloaded {len(successful)}/{len(isbns)} covers")
        if failed:
            logger.warning(f"Failed to download covers for: {failed}")
        
        return successful, failed
    
    async def close(self) -> None:
        """Close all resources."""
        if self._session and not self._session.closed:
            await self._session.close()
        await self._openlibrary.close()
        await self._google_books.close()
    
    async def __aenter__(self) -> "CoverDownloader":
        """Async context manager entry."""
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        """Async context manager exit."""
        await self.close()
