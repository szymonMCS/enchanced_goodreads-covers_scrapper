"""
Tests for async scrapers.
"""
import pytest
from src.async_scrapers import (
    BookMetadata,
    ScrapingResult,
    SearchStrategy,
    GoogleBooksScraper,
    OpenLibraryScraper,
    UnifiedBookSearch,
)


class TestBookMetadata:
    """Tests for BookMetadata dataclass."""
    
    def test_book_metadata_creation(self):
        """Test creating BookMetadata."""
        book = BookMetadata(
            title="Test Book",
            author="Test Author",
            isbn13="9780743273565",
            source="test"
        )
        assert book.title == "Test Book"
        assert book.author == "Test Author"
        assert book.isbn13 == "9780743273565"
    
    def test_book_metadata_to_dict(self):
        """Test converting BookMetadata to dict."""
        book = BookMetadata(
            title="Test Book",
            author="Test Author",
            isbn13="9780743273565",
            source="test"
        )
        data = book.to_dict()
        assert data["title"] == "Test Book"
        assert data["author"] == "Test Author"
        assert "isbn" in data


class TestScrapingResult:
    """Tests for ScrapingResult dataclass."""
    
    def test_scraping_result_creation(self):
        """Test creating ScrapingResult."""
        result = ScrapingResult(
            success=True,
            data={"title": "Test"},
            source="google_books",
            strategy_used=SearchStrategy.ISBN_DIRECT,
            confidence=0.95
        )
        assert result.success is True
        assert result.source == "google_books"
        assert result.confidence == 0.95


@pytest.mark.asyncio
class TestGoogleBooksScraper:
    """Tests for GoogleBooksScraper."""
    
    async def test_search_by_isbn_success(self):
        """Test searching by ISBN."""
        async with GoogleBooksScraper() as scraper:
            result = await scraper.search_by_isbn("9780743273565")
            assert result.success is True
            assert result.data is not None
            assert "title" in result.data
    
    async def test_search_by_isbn_invalid(self):
        """Test searching with invalid ISBN."""
        async with GoogleBooksScraper() as scraper:
            result = await scraper.search_by_isbn("0000000000000")
            # Should either succeed with no data or fail gracefully
            assert isinstance(result.success, bool)
    
    async def test_search_by_title(self):
        """Test searching by title."""
        async with GoogleBooksScraper() as scraper:
            result = await scraper.search_by_title("The Great Gatsby")
            assert result.success is True
            assert result.data is not None
            assert "results" in result.data


@pytest.mark.asyncio
class TestOpenLibraryScraper:
    """Tests for OpenLibraryScraper."""
    
    async def test_search_by_isbn_success(self):
        """Test searching by ISBN."""
        async with OpenLibraryScraper() as scraper:
            result = await scraper.search_by_isbn("9780743273565")
            assert isinstance(result.success, bool)
            if result.success:
                assert result.data is not None
                assert "title" in result.data
    
    async def test_search_by_title(self):
        """Test searching by title."""
        async with OpenLibraryScraper() as scraper:
            result = await scraper.search_by_title("The Great Gatsby")
            assert isinstance(result.success, bool)
            if result.success:
                assert "results" in result.data


@pytest.mark.asyncio
class TestUnifiedBookSearch:
    """Tests for UnifiedBookSearch."""
    
    async def test_search_by_isbn(self):
        """Test unified ISBN search."""
        async with UnifiedBookSearch() as search:
            result = await search.search_by_isbn("9780743273565")
            assert result.success is True
            assert result.data is not None
            assert len(result.sources_tried) > 0
    
    async def test_search_by_title(self):
        """Test unified title search."""
        async with UnifiedBookSearch() as search:
            result = await search.search_by_title("The Great Gatsby")
            assert result.success is True
            assert result.results is not None
    
    async def test_search_all_sources(self):
        """Test searching all sources."""
        async with UnifiedBookSearch() as search:
            results = await search.search_all_sources(isbn="9780743273565")
            assert "sources" in results
            assert "best_match" in results
            assert "google_books" in results["sources"]
