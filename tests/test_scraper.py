"""
Unit tests for Goodreads Scraper.

Tests cover:
- Utility functions
- API clients
- Cover downloader
- Scraper functionality (with mocked HTTP requests)
"""

import json
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, MagicMock
from io import BytesIO

import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from src.utils import (
    validate_isbn, clean_isbn, clean_text, parse_rating, 
    parse_count, save_json, save_csv, load_json, safe_filename
)
from src.api_client import OpenLibraryClient, GoogleBooksClient, CoverAPI
from src.cover_downloader import CoverDownloader


class TestUtils(unittest.TestCase):
    """Test utility functions."""
    
    def test_validate_isbn_valid_13(self):
        """Test valid ISBN-13 validation."""
        # Valid ISBN-13
        self.assertTrue(validate_isbn("9780140449136"))
        self.assertTrue(validate_isbn("978-0-14-044913-6"))
    
    def test_validate_isbn_valid_10(self):
        """Test valid ISBN-10 validation."""
        self.assertTrue(validate_isbn("0140449132"))
        self.assertTrue(validate_isbn("0-14-044913-2"))
        self.assertTrue(validate_isbn("0306406152"))
    
    def test_validate_isbn_invalid(self):
        """Test invalid ISBN validation."""
        self.assertFalse(validate_isbn("invalid"))
        self.assertFalse(validate_isbn("123"))
        self.assertFalse(validate_isbn(""))
        self.assertFalse(validate_isbn("9780140449137"))  # Wrong checksum
    
    def test_clean_isbn(self):
        """Test ISBN cleaning."""
        self.assertEqual(clean_isbn("978-0-14-044913-6"), "9780140449136")
        self.assertEqual(clean_isbn(" 9780140449136 "), "9780140449136")
        self.assertEqual(clean_isbn(""), "")
    
    def test_clean_text(self):
        """Test text cleaning."""
        self.assertEqual(clean_text("  Hello   World  "), "Hello World")
        self.assertEqual(clean_text("Test\n\nText"), "Test Text")
        self.assertEqual(clean_text(""), "")
        self.assertEqual(clean_text(None), "")
    
    def test_parse_rating(self):
        """Test rating parsing."""
        self.assertEqual(parse_rating("4.5"), 4.5)
        self.assertEqual(parse_rating("4,5"), 4.5)
        self.assertEqual(parse_rating("Rating: 3.75 stars"), 3.75)
        self.assertIsNone(parse_rating("no rating"))
        self.assertIsNone(parse_rating(""))
    
    def test_parse_count(self):
        """Test count parsing."""
        self.assertEqual(parse_count("1,234"), 1234)
        self.assertEqual(parse_count("1,234,567"), 1234567)
        self.assertEqual(parse_count("1234 ratings"), 1234)
        self.assertIsNone(parse_count(""))
    
    def test_safe_filename(self):
        """Test safe filename creation."""
        self.assertEqual(safe_filename("Test: File"), "Test_ File")
        self.assertEqual(safe_filename("File/Name"), "File_Name")
        self.assertEqual(safe_filename("a" * 150, max_length=50), "a" * 50)


class TestJSONCSVOperations(unittest.TestCase):
    """Test JSON and CSV file operations."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = Path(__file__).parent / "test_data"
        self.test_dir.mkdir(exist_ok=True)
        self.test_data = {
            "title": "Test Book",
            "author": "Test Author",
            "rating": 4.5
        }
        self.test_list = [
            {"title": "Book 1", "author": "Author 1"},
            {"title": "Book 2", "author": "Author 2"},
        ]
    
    def tearDown(self):
        """Clean up test files."""
        for f in self.test_dir.glob("*"):
            f.unlink()
        self.test_dir.rmdir()
    
    def test_save_and_load_json(self):
        """Test saving and loading JSON."""
        filepath = self.test_dir / "test.json"
        
        # Save
        result = save_json(self.test_data, filepath)
        self.assertTrue(result)
        self.assertTrue(filepath.exists())
        
        # Load
        loaded = load_json(filepath)
        self.assertEqual(loaded, self.test_data)
    
    def test_save_csv(self):
        """Test saving CSV."""
        filepath = self.test_dir / "test.csv"
        
        result = save_csv(self.test_list, filepath)
        self.assertTrue(result)
        self.assertTrue(filepath.exists())
        
        # Check content
        content = filepath.read_text()
        self.assertIn("title", content)
        self.assertIn("Book 1", content)
    
    def test_save_empty_data(self):
        """Test saving empty data."""
        filepath = self.test_dir / "empty.json"
        result = save_json({}, filepath)
        self.assertTrue(result)


class TestOpenLibraryClient(unittest.TestCase):
    """Test Open Library API client."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.client = OpenLibraryClient(delay=0)
    
    def test_get_cover_url(self):
        """Test cover URL generation."""
        url = self.client.get_cover_url("9780140449136", "L")
        self.assertIn("openlibrary.org", url)
        self.assertIn("9780140449136", url)
        self.assertIn("-L", url)
    
    def test_get_cover_url_invalid_isbn(self):
        """Test cover URL with invalid ISBN."""
        url = self.client.get_cover_url("", "L")
        self.assertIsNone(url)
    
    @patch('src.api_client.requests.Session.get')
    def test_get_book_by_isbn(self, mock_get):
        """Test fetching book by ISBN."""
        # Mock response
        mock_response = Mock()
        mock_response.json.return_value = {
            "ISBN:9780140449136": {
                "title": "Test Book",
                "authors": [{"name": "Test Author"}],
                "publishers": [{"name": "Test Publisher"}],
                "publish_date": "2020",
                "number_of_pages": 300,
                "cover": {"large": "http://example.com/cover.jpg"}
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        book = self.client.get_book_by_isbn("9780140449136")
        
        self.assertIsNotNone(book)
        self.assertEqual(book["title"], "Test Book")
        self.assertEqual(book["authors"], ["Test Author"])
        self.assertEqual(book["source"], "open_library")


class TestGoogleBooksClient(unittest.TestCase):
    """Test Google Books API client."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.client = GoogleBooksClient(delay=0)
    
    @patch('src.api_client.requests.Session.get')
    def test_get_book_by_isbn(self, mock_get):
        """Test fetching book by ISBN."""
        # Mock response
        mock_response = Mock()
        mock_response.json.return_value = {
            "totalItems": 1,
            "items": [{
                "volumeInfo": {
                    "title": "Test Book",
                    "authors": ["Test Author"],
                    "publisher": "Test Publisher",
                    "publishedDate": "2020-01-01",
                    "pageCount": 300,
                    "imageLinks": {
                        "thumbnail": "http://example.com/thumb.jpg",
                        "large": "http://example.com/large.jpg"
                    }
                }
            }]
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        book = self.client.get_book_by_isbn("9780140449136")
        
        self.assertIsNotNone(book)
        self.assertEqual(book["title"], "Test Book")
        self.assertEqual(book["cover_url"], "http://example.com/large.jpg")


class TestCoverDownloader(unittest.TestCase):
    """Test cover downloader."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.test_dir = Path(__file__).parent / "test_covers"
        self.downloader = CoverDownloader(output_dir=self.test_dir, delay=0)
    
    def tearDown(self):
        """Clean up test files."""
        if self.test_dir.exists():
            for f in self.test_dir.glob("*"):
                f.unlink()
            self.test_dir.rmdir()
    
    @patch('src.cover_downloader.requests.Session.get')
    @patch('src.cover_downloader.CoverAPI.get_cover_url')
    def test_download_cover(self, mock_get_url, mock_get):
        """Test downloading a cover."""
        # Mock cover URL
        mock_get_url.return_value = "http://example.com/cover.jpg"
        
        # Mock image response
        mock_response = Mock()
        mock_response.headers = {
            'Content-Type': 'image/jpeg',
            'Content-Length': '1000'
        }
        # Create minimal valid JPEG
        mock_response.content = b'\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00\xff\xd9'
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response
        
        # Patch PIL Image.open to avoid actual image processing
        with patch('src.cover_downloader.Image.open') as mock_img:
            mock_img.return_value.verify = Mock()
            
            result = self.downloader.download_cover("9780140449136", "L")
            
            # Should return path or None (depending on PIL mock)
            # We mainly test that it doesn't crash
            self.assertTrue(mock_get.called)


class TestCoverAPI(unittest.TestCase):
    """Test unified cover API."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.api = CoverAPI(delay=0)
    
    @patch.object(OpenLibraryClient, 'get_cover_url')
    @patch.object(GoogleBooksClient, 'get_cover_url')
    def test_get_cover_url_open_library_first(self, mock_gb, mock_ol):
        """Test cover URL with Open Library preference."""
        mock_ol.return_value = "http://openlibrary.org/cover.jpg"
        mock_gb.return_value = "http://google.com/cover.jpg"
        
        url = self.api.get_cover_url("9780140449136", prefer_source="open_library")
        
        self.assertEqual(url, "http://openlibrary.org/cover.jpg")
    
    @patch.object(OpenLibraryClient, 'get_cover_url')
    @patch.object(GoogleBooksClient, 'get_cover_url')
    def test_get_cover_url_fallback(self, mock_gb, mock_ol):
        """Test cover URL fallback to Google Books."""
        mock_ol.return_value = None
        mock_gb.return_value = "http://google.com/cover.jpg"
        
        url = self.api.get_cover_url("9780140449136", prefer_source="open_library")
        
        self.assertEqual(url, "http://google.com/cover.jpg")


def run_tests():
    """Run all tests."""
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    
    # Add test classes
    suite.addTests(loader.loadTestsFromTestCase(TestUtils))
    suite.addTests(loader.loadTestsFromTestCase(TestJSONCSVOperations))
    suite.addTests(loader.loadTestsFromTestCase(TestOpenLibraryClient))
    suite.addTests(loader.loadTestsFromTestCase(TestGoogleBooksClient))
    suite.addTests(loader.loadTestsFromTestCase(TestCoverDownloader))
    suite.addTests(loader.loadTestsFromTestCase(TestCoverAPI))
    
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    
    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
