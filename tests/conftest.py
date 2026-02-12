"""
Pytest configuration and fixtures.
Provides shared fixtures for all test modules.
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import Mock
import pytest
from PIL import Image


# Configure pytest-asyncio
pytest_plugins = ('pytest_asyncio',)


@pytest.fixture
def temp_dir():
    """Provide a temporary directory."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


@pytest.fixture
def sample_book_data():
    """Provide sample book data."""
    return {
        "title": "The Great Gatsby",
        "author": "F. Scott Fitzgerald",
        "isbn13": "9780743273565",
        "source": "google_books",
    }


@pytest.fixture
def sample_isbn():
    """Provide a sample valid ISBN."""
    return "9780743273565"


@pytest.fixture
def create_test_image():
    """Factory fixture to create test images."""
    def _create_image(path, size=(100, 100), color='red'):
        img = Image.new('RGB', size, color=color)
        img.save(path)
        return path
    return _create_image


@pytest.fixture
def create_test_book_file():
    """Factory fixture to create test book ID files."""
    def _create_file(path, book_ids, with_comments=False):
        lines = []
        if with_comments:
            lines.append("# Sample book IDs")
        for book_id in book_ids:
            if with_comments and book_id == book_ids[0]:
                lines.append(f"# First book")
            lines.append(str(book_id))
        if with_comments:
            lines.append("# End of file")
        
        path.write_text("\n".join(lines))
        return path
    return _create_file


@pytest.fixture(autouse=True)
def reset_logging():
    """Reset logging handlers after each test."""
    import logging
    yield
    # Clean up loggers
    for handler in logging.root.handlers[:]:
        logging.root.removeHandler(handler)
