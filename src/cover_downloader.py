"""
Book cover downloader module.

Downloads book covers from Open Library and Google Books APIs
with support for multiple sizes and fallback sources.
"""

import time
import random
from pathlib import Path
from typing import List, Optional, Tuple, Union
from io import BytesIO

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from PIL import Image
from tqdm import tqdm

import config
from src.utils import setup_logger, validate_isbn, clean_isbn, safe_filename
from src.api_client import CoverAPI, OpenLibraryClient, GoogleBooksClient

logger = setup_logger(__name__)


class CoverDownloader:
    """Downloader for book covers with multiple source support."""
    
    def __init__(self, output_dir: Union[str, Path] = config.COVERS_DIR, 
                 delay: float = config.DEFAULT_DELAY):
        """
        Initialize cover downloader.
        
        Args:
            output_dir: Directory to save covers
            delay: Delay between downloads in seconds
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.delay = delay
        self.cover_api = CoverAPI(delay)
        self.session = requests.Session()
        
        # Configure retry strategy
        retry_strategy = Retry(
            total=config.MAX_RETRIES,
            backoff_factor=config.BACKOFF_FACTOR,
            status_forcelist=[429, 500, 502, 503, 504],
        )
        adapter = HTTPAdapter(max_retries=retry_strategy)
        self.session.mount("http://", adapter)
        self.session.mount("https://", adapter)
        
        self.last_download_time = 0
    
    def _rate_limit(self) -> None:
        """Enforce rate limiting between downloads."""
        elapsed = time.time() - self.last_download_time
        if elapsed < self.delay:
            sleep_time = self.delay - elapsed + random.uniform(0.1, 0.5)
            time.sleep(sleep_time)
        self.last_download_time = time.time()
    
    def download_cover(self, isbn: str, size: str = config.DEFAULT_COVER_SIZE,
                       filename: Optional[str] = None, 
                       prefer_source: str = "open_library") -> Optional[Path]:
        """
        Download cover for a single ISBN.
        
        Args:
            isbn: Book ISBN
            size: Cover size (S, M, L)
            filename: Optional custom filename (without extension)
            prefer_source: Preferred source ('open_library' or 'google_books')
        
        Returns:
            Path to downloaded file or None if failed
        """
        isbn_clean = clean_isbn(isbn)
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
        cover_url = self.cover_api.get_cover_url(isbn_clean, size, prefer_source)
        if not cover_url:
            logger.warning(f"No cover URL found for ISBN: {isbn}")
            return None
        
        # Download cover
        self._rate_limit()
        
        try:
            headers = {
                "User-Agent": random.choice(config.USER_AGENTS),
                "Accept": "image/jpeg,image/png,image/*",
            }
            
            response = self.session.get(
                cover_url,
                headers=headers,
                timeout=config.REQUEST_TIMEOUT,
                stream=True,
            )
            response.raise_for_status()
            
            # Check content type
            content_type = response.headers.get('Content-Type', '')
            if not content_type.startswith('image/'):
                logger.warning(f"Invalid content type for {isbn}: {content_type}")
                return None
            
            # Check content size (skip if too small - likely placeholder)
            content_length = int(response.headers.get('Content-Length', 0))
            if content_length > 0 and content_length < 100:
                logger.warning(f"Cover too small for {isbn}, likely placeholder")
                return None
            
            # Save image
            image_data = BytesIO(response.content)
            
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
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Failed to download cover for {isbn}: {e}")
        except Exception as e:
            logger.error(f"Unexpected error downloading cover for {isbn}: {e}")
        
        return None
    
    def download_covers(self, isbns: List[str], size: str = config.DEFAULT_COVER_SIZE,
                        prefer_source: str = "open_library",
                        show_progress: bool = True) -> Tuple[List[Path], List[str]]:
        """
        Download covers for multiple ISBNs.
        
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
        
        iterator = tqdm(isbns, desc="Downloading covers") if show_progress else isbns
        
        for isbn in iterator:
            result = self.download_cover(isbn, size, prefer_source=prefer_source)
            if result:
                successful.append(result)
            else:
                failed.append(isbn)
        
        logger.info(f"Downloaded {len(successful)}/{len(isbns)} covers")
        if failed:
            logger.warning(f"Failed to download covers for: {failed}")
        
        return successful, failed
    
    def download_cover_with_fallback(self, isbn: str, 
                                     sizes: List[str] = None) -> Optional[Path]:
        """
        Download cover with size fallback (try larger sizes if smaller fails).
        
        Args:
            isbn: Book ISBN
            sizes: List of sizes to try (default: [L, M, S])
        
        Returns:
            Path to downloaded file or None if all failed
        """
        if sizes is None:
            sizes = ["L", "M", "S"]
        
        isbn_clean = clean_isbn(isbn)
        if not isbn_clean:
            return None
        
        for size in sizes:
            result = self.download_cover(isbn_clean, size)
            if result:
                return result
        
        logger.warning(f"All size fallbacks failed for ISBN: {isbn}")
        return None
    
    def get_cover_info(self, isbn: str) -> dict:
        """
        Get information about available covers for an ISBN.
        
        Args:
            isbn: Book ISBN
        
        Returns:
            Dictionary with cover information
        """
        isbn_clean = clean_isbn(isbn)
        if not isbn_clean:
            return {"isbn": isbn, "valid": False, "covers": {}}
        
        info = {
            "isbn": isbn_clean,
            "valid": True,
            "covers": {},
        }
        
        # Check Open Library
        ol_client = OpenLibraryClient()
        for size in ["S", "M", "L"]:
            url = ol_client.get_cover_url(isbn_clean, size)
            info["covers"][f"open_library_{size}"] = {
                "url": url,
                "exists": ol_client.check_cover_exists(isbn_clean, size) if url else False,
            }
        
        # Check Google Books
        gb_client = GoogleBooksClient()
        url = gb_client.get_cover_url(isbn_clean)
        info["covers"]["google_books"] = {
            "url": url,
            "exists": url is not None,
        }
        
        # Check local files
        info["local_files"] = []
        for size in ["S", "M", "L"]:
            filepath = self.output_dir / f"{isbn_clean}_{size}.jpg"
            if filepath.exists():
                info["local_files"].append({
                    "size": size,
                    "path": str(filepath),
                    "size_bytes": filepath.stat().st_size,
                })
        
        return info
    
    def verify_cover(self, filepath: Union[str, Path]) -> bool:
        """
        Verify that a cover file is valid.
        
        Args:
            filepath: Path to cover file
        
        Returns:
            True if valid image file
        """
        filepath = Path(filepath)
        
        if not filepath.exists():
            return False
        
        if filepath.stat().st_size < 100:
            return False
        
        try:
            with Image.open(filepath) as img:
                img.verify()
                return True
        except Exception:
            return False
    
    def cleanup_invalid_covers(self) -> List[Path]:
        """
        Remove invalid/corrupted cover files.
        
        Returns:
            List of removed files
        """
        removed = []
        
        for filepath in self.output_dir.glob("*.jpg"):
            if not self.verify_cover(filepath):
                logger.warning(f"Removing invalid cover: {filepath}")
                filepath.unlink()
                removed.append(filepath)
        
        logger.info(f"Removed {len(removed)} invalid covers")
        return removed
    
    def get_stats(self) -> dict:
        """
        Get statistics about downloaded covers.
        
        Returns:
            Dictionary with statistics
        """
        covers = list(self.output_dir.glob("*.jpg"))
        
        total_size = sum(c.stat().st_size for c in covers)
        valid_covers = [c for c in covers if self.verify_cover(c)]
        
        # Group by size
        by_size = {"S": 0, "M": 0, "L": 0, "unknown": 0}
        for cover in covers:
            name = cover.stem
            if name.endswith("_S"):
                by_size["S"] += 1
            elif name.endswith("_M"):
                by_size["M"] += 1
            elif name.endswith("_L"):
                by_size["L"] += 1
            else:
                by_size["unknown"] += 1
        
        return {
            "total_covers": len(covers),
            "valid_covers": len(valid_covers),
            "invalid_covers": len(covers) - len(valid_covers),
            "total_size_bytes": total_size,
            "total_size_mb": round(total_size / (1024 * 1024), 2),
            "by_size": by_size,
            "output_directory": str(self.output_dir),
        }
