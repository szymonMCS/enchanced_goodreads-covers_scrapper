"""
Utility functions for Goodreads Scraper.

Provides helper functions for data validation, text cleaning,
file operations, and logging configuration.
"""

import json
import csv
import re
import logging
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from datetime import datetime

import config


def setup_logger(name: str, log_file: Optional[Path] = None, level: str = config.LOG_LEVEL) -> logging.Logger:
    """
    Configure and return a logger instance.
    
    Args:
        name: Logger name
        log_file: Optional file path for logging
        level: Logging level (DEBUG, INFO, WARNING, ERROR)
    
    Returns:
        Configured logger instance
    """
    logger = logging.getLogger(name)
    logger.setLevel(getattr(logging, level.upper()))
    
    # Clear existing handlers
    logger.handlers.clear()
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter(config.LOG_FORMAT)
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # File handler
    if log_file:
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_formatter = logging.Formatter(config.LOG_FORMAT)
        file_handler.setFormatter(file_formatter)
        logger.addHandler(file_handler)
    
    return logger


def validate_isbn(isbn: str) -> bool:
    """
    Validate ISBN-10 or ISBN-13 format.
    
    Args:
        isbn: ISBN string to validate
    
    Returns:
        True if valid ISBN format, False otherwise
    """
    if not isbn:
        return False
    
    # Remove hyphens and spaces
    isbn_clean = isbn.replace("-", "").replace(" ", "").upper()
    
    # ISBN-13
    if len(isbn_clean) == 13:
        if not isbn_clean.isdigit():
            return False
        # ISBN-13 checksum validation
        total = 0
        for i, digit in enumerate(isbn_clean[:-1]):
            weight = 1 if i % 2 == 0 else 3
            total += int(digit) * weight
        checksum = (10 - (total % 10)) % 10
        return checksum == int(isbn_clean[-1])
    
    # ISBN-10
    if len(isbn_clean) == 10:
        if not isbn_clean[:-1].isdigit():
            return False
        if not (isbn_clean[-1].isdigit() or isbn_clean[-1] == 'X'):
            return False
        # ISBN-10 checksum validation
        total = 0
        for i, char in enumerate(isbn_clean):
            if char == 'X':
                value = 10
            else:
                value = int(char)
            total += value * (10 - i)
        return total % 11 == 0
    
    return False


def clean_isbn(isbn: str) -> str:
    """
    Clean ISBN by removing non-alphanumeric characters.
    
    Args:
        isbn: Raw ISBN string
    
    Returns:
        Cleaned ISBN string
    """
    if not isbn:
        return ""
    return re.sub(r'[^0-9X]', '', isbn.upper())


def clean_text(text: Optional[str]) -> str:
    """
    Clean text by removing extra whitespace and special characters.
    
    Args:
        text: Raw text string
    
    Returns:
        Cleaned text string
    """
    if not text:
        return ""
    
    # Replace multiple whitespace with single space
    text = re.sub(r'\s+', ' ', text)
    
    # Remove leading/trailing whitespace
    text = text.strip()
    
    # Remove zero-width characters
    text = re.sub(r'[\u200b\u200c\u200d\ufeff]', '', text)
    
    return text


def parse_rating(text: str) -> Optional[float]:
    """
    Parse rating from text (e.g., "4.5" or "4,5").
    
    Args:
        text: Rating text
    
    Returns:
        Float rating or None if parsing fails
    """
    if not text:
        return None
    
    try:
        # Replace comma with dot for European format
        text = text.replace(',', '.')
        # Extract number from text
        match = re.search(r'(\d+\.?\d*)', text)
        if match:
            return float(match.group(1))
    except (ValueError, TypeError):
        pass
    
    return None


def parse_count(text: str) -> Optional[int]:
    """
    Parse count from text (e.g., "1,234 ratings" -> 1234).
    
    Args:
        text: Count text with possible commas
    
    Returns:
        Integer count or None if parsing fails
    """
    if not text:
        return None
    
    try:
        # Remove non-numeric characters except commas
        text = re.sub(r'[^\d,]', '', text)
        # Remove commas
        text = text.replace(',', '')
        return int(text) if text else None
    except (ValueError, TypeError):
        return None


def save_json(data: Union[Dict, List], filepath: Union[str, Path], indent: int = 2) -> bool:
    """
    Save data to JSON file.
    
    Args:
        data: Data to save (dict or list)
        filepath: Output file path
        indent: JSON indentation level
    
    Returns:
        True if successful, False otherwise
    """
    filepath = Path(filepath)
    
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=indent, ensure_ascii=False, default=str)
        return True
    except Exception as e:
        logging.error(f"Failed to save JSON to {filepath}: {e}")
        return False


def save_csv(data: List[Dict], filepath: Union[str, Path]) -> bool:
    """
    Save list of dictionaries to CSV file.
    
    Args:
        data: List of dictionaries
        filepath: Output file path
    
    Returns:
        True if successful, False otherwise
    """
    filepath = Path(filepath)
    
    if not data:
        logging.warning("No data to save to CSV")
        return False
    
    try:
        filepath.parent.mkdir(parents=True, exist_ok=True)
        
        # Get all unique keys
        fieldnames = set()
        for item in data:
            fieldnames.update(item.keys())
        fieldnames = sorted(fieldnames)
        
        with open(filepath, 'w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)
        
        return True
    except Exception as e:
        logging.error(f"Failed to save CSV to {filepath}: {e}")
        return False


def load_json(filepath: Union[str, Path]) -> Optional[Union[Dict, List]]:
    """
    Load data from JSON file.
    
    Args:
        filepath: Input file path
    
    Returns:
        Loaded data or None if failed
    """
    filepath = Path(filepath)
    
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception as e:
        logging.error(f"Failed to load JSON from {filepath}: {e}")
        return None


def format_timestamp() -> str:
    """
    Get current timestamp as formatted string.
    
    Returns:
        Formatted timestamp (YYYY-MM-DD_HH-MM-SS)
    """
    return datetime.now().strftime("%Y-%m-%d_%H-%M-%S")


def safe_filename(text: str, max_length: int = 100) -> str:
    """
    Create safe filename from text.
    
    Args:
        text: Original text
        max_length: Maximum filename length
    
    Returns:
        Safe filename string
    """
    if not text:
        return "unknown"
    
    # Remove or replace unsafe characters
    safe = re.sub(r'[<>:"/\\|?*]', '_', text)
    safe = re.sub(r'\s+', '_', safe)
    safe = safe.strip('._')
    
    # Limit length
    if len(safe) > max_length:
        safe = safe[:max_length]
    
    return safe or "unknown"


def chunk_list(lst: List, chunk_size: int) -> List[List]:
    """
    Split list into chunks of specified size.
    
    Args:
        lst: List to split
        chunk_size: Size of each chunk
    
    Returns:
        List of chunks
    """
    return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]


def merge_dicts(base: Dict, override: Dict) -> Dict:
    """
    Merge two dictionaries, with override taking precedence.
    
    Args:
        base: Base dictionary
        override: Dictionary with override values
    
    Returns:
        Merged dictionary
    """
    result = base.copy()
    result.update(override)
    return result
