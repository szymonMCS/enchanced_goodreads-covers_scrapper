"""
Comprehensive tests for utility functions.
Tests cover all functions in src/utils.py with 100% coverage.
"""

import json
import csv
import logging
import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import patch, mock_open

import pytest

import config
from src.utils import (
    setup_logger,
    validate_isbn,
    clean_isbn,
    clean_text,
    parse_rating,
    parse_count,
    save_json,
    save_csv,
    load_json,
    format_timestamp,
    safe_filename,
    chunk_list,
    merge_dicts,
)


class TestSetupLogger:
    """Tests for setup_logger function."""
    
    def test_setup_logger_basic(self):
        """Test basic logger setup."""
        logger = setup_logger("test_logger")
        assert logger.name == "test_logger"
        assert logger.level == getattr(logging, config.LOG_LEVEL.upper())
        assert len(logger.handlers) >= 1
    
    def test_setup_logger_with_file(self, tmp_path):
        """Test logger setup with file handler."""
        log_file = tmp_path / "test.log"
        logger = setup_logger("test_logger_file", log_file=log_file)
        assert len(logger.handlers) == 2  # console + file
        
        # Test that file handler was created
        file_handlers = [h for h in logger.handlers if isinstance(h, logging.FileHandler)]
        assert len(file_handlers) == 1
    
    def test_setup_logger_clears_existing_handlers(self):
        """Test that existing handlers are cleared."""
        logger = setup_logger("test_clear")
        initial_count = len(logger.handlers)
        
        # Call again - should clear and recreate
        logger2 = setup_logger("test_clear")
        assert len(logger2.handlers) == initial_count
    
    def test_setup_logger_custom_level(self):
        """Test logger with custom level."""
        logger = setup_logger("test_level", level="DEBUG")
        assert logger.level == logging.DEBUG
        
        logger = setup_logger("test_level2", level="ERROR")
        assert logger.level == logging.ERROR


class TestValidateIsbn:
    """Tests for ISBN validation."""
    
    def test_valid_isbn_13(self):
        """Test valid ISBN-13."""
        assert validate_isbn("9780743273565") is True
        assert validate_isbn("978-0-7432-7356-5") is True
        assert validate_isbn("978 0 7432 7356 5") is True
    
    def test_valid_isbn_10(self):
        """Test valid ISBN-10."""
        assert validate_isbn("0743273567") is True
        assert validate_isbn("0-7432-7356-7") is True
        assert validate_isbn("0140449132") is True
    
    def test_isbn_10_with_x(self):
        """Test ISBN-10 with X checksum."""
        assert validate_isbn("0306406152") is True
        assert validate_isbn("123456789X") is True
    
    def test_invalid_isbn_empty(self):
        """Test empty ISBN."""
        assert validate_isbn("") is False
        assert validate_isbn(None) is False
    
    def test_invalid_isbn_wrong_length(self):
        """Test ISBN with wrong length."""
        assert validate_isbn("123") is False
        assert validate_isbn("12345678901234567890") is False
    
    def test_invalid_isbn_13_checksum(self):
        """Test ISBN-13 with invalid checksum."""
        assert validate_isbn("9780743273566") is False  # Wrong checksum
    
    def test_invalid_isbn_10_checksum(self):
        """Test ISBN-10 with invalid checksum."""
        assert validate_isbn("0743273568") is False  # Wrong checksum
    
    def test_invalid_isbn_non_numeric(self):
        """Test ISBN with non-numeric characters."""
        assert validate_isbn("9780743ABC565") is False
        assert validate_isbn("07AB273567") is False


class TestCleanIsbn:
    """Tests for ISBN cleaning."""
    
    def test_clean_isbn_basic(self):
        """Test basic ISBN cleaning."""
        assert clean_isbn("978-0-7432-7356-5") == "9780743273565"
        assert clean_isbn("978 0 7432 7356 5") == "9780743273565"
    
    def test_clean_isbn_uppercase(self):
        """Test that X is preserved and uppercased."""
        assert clean_isbn("123456789x") == "123456789X"
    
    def test_clean_isbn_empty(self):
        """Test empty ISBN."""
        assert clean_isbn("") == ""
        assert clean_isbn(None) == ""


class TestCleanText:
    """Tests for text cleaning."""
    
    def test_clean_text_whitespace(self):
        """Test whitespace normalization."""
        assert clean_text("  hello   world  ") == "hello world"
        assert clean_text("hello\n\nworld") == "hello world"
        assert clean_text("hello\tworld") == "hello world"
    
    def test_clean_text_zero_width(self):
        """Test removal of zero-width characters."""
        assert clean_text("hello\u200bworld") == "helloworld"
        assert clean_text("hello\u200cworld") == "helloworld"
        assert clean_text("hello\ufeffworld") == "helloworld"
    
    def test_clean_text_empty(self):
        """Test empty text."""
        assert clean_text("") == ""
        assert clean_text(None) == ""


class TestParseRating:
    """Tests for rating parsing."""
    
    def test_parse_rating_valid(self):
        """Test valid ratings."""
        assert parse_rating("4.5") == 4.5
        assert parse_rating("3") == 3.0
        assert parse_rating("5.0") == 5.0
    
    def test_parse_rating_comma(self):
        """Test European format with comma."""
        assert parse_rating("4,5") == 4.5
    
    def test_parse_rating_with_text(self):
        """Test rating embedded in text."""
        assert parse_rating("Rating: 4.5 stars") == 4.5
        assert parse_rating("Average 3.75 out of 5") == 3.75
    
    def test_parse_rating_invalid(self):
        """Test invalid ratings."""
        assert parse_rating("") is None
        assert parse_rating(None) is None
        assert parse_rating("no rating") is None


class TestParseCount:
    """Tests for count parsing."""
    
    def test_parse_count_basic(self):
        """Test basic count parsing."""
        assert parse_count("1,234") == 1234
        assert parse_count("1234") == 1234
    
    def test_parse_count_with_text(self):
        """Test count with text."""
        assert parse_count("1,234 ratings") == 1234
        assert parse_count("12,345 reviews") == 12345
    
    def test_parse_count_invalid(self):
        """Test invalid counts."""
        assert parse_count("") is None
        assert parse_count(None) is None
        assert parse_count("no count") is None


class TestSaveJson:
    """Tests for JSON saving."""
    
    def test_save_json_dict(self, tmp_path):
        """Test saving dictionary."""
        filepath = tmp_path / "test.json"
        data = {"key": "value", "number": 42}
        assert save_json(data, filepath) is True
        
        # Verify content
        with open(filepath, 'r') as f:
            loaded = json.load(f)
        assert loaded == data
    
    def test_save_json_list(self, tmp_path):
        """Test saving list."""
        filepath = tmp_path / "test.json"
        data = [{"id": 1}, {"id": 2}]
        assert save_json(data, filepath) is True
        
        with open(filepath, 'r') as f:
            loaded = json.load(f)
        assert loaded == data
    
    def test_save_json_creates_directories(self, tmp_path):
        """Test that directories are created."""
        filepath = tmp_path / "subdir" / "test.json"
        data = {"test": "data"}
        assert save_json(data, filepath) is True
        assert filepath.exists()
    
    def test_save_json_failure(self, tmp_path):
        """Test failure handling."""
        # Use a path that will cause an error
        with patch('pathlib.Path.mkdir', side_effect=PermissionError):
            filepath = tmp_path / "test.json"
            assert save_json({}, filepath) is False


class TestSaveCsv:
    """Tests for CSV saving."""
    
    def test_save_csv_basic(self, tmp_path):
        """Test basic CSV saving."""
        filepath = tmp_path / "test.csv"
        data = [
            {"name": "Alice", "age": 30},
            {"name": "Bob", "age": 25},
        ]
        assert save_csv(data, filepath) is True
        
        # Verify content
        with open(filepath, 'r', newline='') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        assert len(rows) == 2
        assert rows[0]["name"] == "Alice"
    
    def test_save_csv_empty(self, tmp_path):
        """Test empty data."""
        filepath = tmp_path / "test.csv"
        assert save_csv([], filepath) is False
    
    def test_save_csv_creates_directories(self, tmp_path):
        """Test directory creation."""
        filepath = tmp_path / "subdir" / "test.csv"
        data = [{"key": "value"}]
        assert save_csv(data, filepath) is True


class TestLoadJson:
    """Tests for JSON loading."""
    
    def test_load_json_success(self, tmp_path):
        """Test successful loading."""
        filepath = tmp_path / "test.json"
        data = {"key": "value"}
        with open(filepath, 'w') as f:
            json.dump(data, f)
        
        loaded = load_json(filepath)
        assert loaded == data
    
    def test_load_json_file_not_found(self, tmp_path):
        """Test file not found."""
        filepath = tmp_path / "nonexistent.json"
        assert load_json(filepath) is None
    
    def test_load_json_invalid(self, tmp_path):
        """Test invalid JSON."""
        filepath = tmp_path / "invalid.json"
        with open(filepath, 'w') as f:
            f.write("not valid json")
        
        assert load_json(filepath) is None


class TestFormatTimestamp:
    """Tests for timestamp formatting."""
    
    def test_format_timestamp_format(self):
        """Test format pattern."""
        timestamp = format_timestamp()
        # Should match pattern: YYYY-MM-DD_HH-MM-SS
        assert len(timestamp) == 19
        assert timestamp[4] == '-'
        assert timestamp[7] == '-'
        assert timestamp[10] == '_'
        assert timestamp[13] == '-'
        assert timestamp[16] == '-'
    
    @patch('src.utils.datetime')
    def test_format_timestamp_value(self, mock_datetime):
        """Test specific timestamp value."""
        mock_datetime.now.return_value = datetime(2024, 1, 15, 10, 30, 45)
        mock_datetime.strftime = datetime.strftime
        
        timestamp = format_timestamp()
        assert timestamp == "2024-01-15_10-30-45"


class TestSafeFilename:
    """Tests for safe filename creation."""
    
    def test_safe_filename_basic(self):
        """Test basic filename cleaning."""
        assert safe_filename("hello world") == "hello_world"
        assert safe_filename("test.txt") == "test.txt"
    
    def test_safe_filename_special_chars(self):
        """Test removal of special characters."""
        assert safe_filename("test<file>") == "test_file"
        assert safe_filename('test"quote"') == "test_quote"
        assert safe_filename("test/path") == "test_path"
    
    def test_safe_filename_length_limit(self):
        """Test length limiting."""
        long_name = "a" * 200
        result = safe_filename(long_name)
        assert len(result) == 100
    
    def test_safe_filename_empty(self):
        """Test empty input."""
        assert safe_filename("") == "unknown"
        assert safe_filename(None) == "unknown"


class TestChunkList:
    """Tests for list chunking."""
    
    def test_chunk_list_basic(self):
        """Test basic chunking."""
        lst = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
        chunks = chunk_list(lst, 3)
        assert len(chunks) == 4
        assert chunks[0] == [1, 2, 3]
        assert chunks[-1] == [10]
    
    def test_chunk_list_exact(self):
        """Test exact division."""
        lst = [1, 2, 3, 4, 5, 6]
        chunks = chunk_list(lst, 3)
        assert len(chunks) == 2
        assert chunks[0] == [1, 2, 3]
        assert chunks[1] == [4, 5, 6]
    
    def test_chunk_list_empty(self):
        """Test empty list."""
        assert chunk_list([], 3) == []


class TestMergeDicts:
    """Tests for dictionary merging."""
    
    def test_merge_dicts_basic(self):
        """Test basic merge."""
        base = {"a": 1, "b": 2}
        override = {"b": 3, "c": 4}
        result = merge_dicts(base, override)
        assert result == {"a": 1, "b": 3, "c": 4}
    
    def test_merge_dicts_no_overlap(self):
        """Test merge with no overlapping keys."""
        base = {"a": 1}
        override = {"b": 2}
        result = merge_dicts(base, override)
        assert result == {"a": 1, "b": 2}
    
    def test_merge_dicts_empty(self):
        """Test merge with empty dicts."""
        assert merge_dicts({}, {"a": 1}) == {"a": 1}
        assert merge_dicts({"a": 1}, {}) == {"a": 1}


class TestEdgeCases:
    """Tests for edge cases and boundary conditions."""
    
    def test_isbn_13_edge_cases(self):
        """Test ISBN-13 edge cases."""
        # Valid ISBN-13 ending with 0
        assert validate_isbn("9780306406157") is True
        # Invalid - too short
        assert validate_isbn("978030640615") is False
        # Invalid - too long
        assert validate_isbn("97803064061571") is False
    
    def test_parse_rating_edge_cases(self):
        """Test rating edge cases."""
        # Multiple numbers - should take first
        assert parse_rating("4.5 out of 5") == 4.5
        # Zero
        assert parse_rating("0") == 0.0
    
    def test_parse_count_edge_cases(self):
        """Test count edge cases."""
        # Very large number
        assert parse_count("1,234,567") == 1234567
        # Zero
        assert parse_count("0") == 0
