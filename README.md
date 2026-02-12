# Goodreads Scraper Modern (Async)

A modern, production-ready **async** Python scraper for extracting book metadata and covers from multiple sources, with automatic fallback and support for various export formats.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Features

- **Multi-Source Book Search**: Google Books, OpenLibrary, LubimyCzytac.pl, Goodreads
- **Automatic Fallback**: If one source fails, automatically tries others
- **Async/Await**: All operations are asynchronous for better performance
- **Unified Search API**: Search across all sources with a single call
- **Cover Downloading**: Download book covers from multiple sources
- **Multiple Output Formats**: Export data as JSON or CSV
- **Robust Error Handling**: Retry logic with exponential backoff
- **Rate Limiting**: Configurable delays between requests

## Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/goodreads-scraper-modern.git
cd goodreads-scraper-modern
```

2. Create a virtual environment (recommended):
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

## Quick Start

### Search by ISBN (Multi-Source)

```bash
python run.py --search-isbn 9780743273565
```

### Search by Title

```bash
python run.py --search-title "The Great Gatsby" --author "Fitzgerald"
```

### Search All Sources and Compare

```bash
python run.py --search-all --isbn 9780743273565
```

### Download Cover Only

```bash
python run.py --cover-only --isbn 9780140449136
```

## Usage

### Command Line Options

```
python run.py [OPTIONS]

Search Options:
  --search-isbn TEXT       Search book by ISBN across all sources
  --search-title TEXT      Search books by title
  --search-all             Search all sources and return combined results
  --author TEXT            Author name for title search
  --sources TEXT [TEXT ...]  Preferred source order

Cover Options:
  --isbn TEXT              ISBN for cover download
  --with-covers, -w        Also download book covers
  --cover-size, -s [S|M|L] Cover size (default: L)
  --cover-source TEXT      Preferred cover source (open_library/google_books)

Output Options:
  --output, -o DIRECTORY   Output directory (default: ./data)
  --format [json|csv]      Output format (default: json)
  --covers-dir DIRECTORY   Covers directory (default: ./covers)

Scraping Options:
  --delay FLOAT            Delay between requests in seconds (default: 0.5)
  --max-retries INTEGER    Maximum retries for failed requests (default: 3)

Other Options:
  --quiet, -q              Suppress progress output
  --version, -v            Show version
```

### Python API

You can also use the scraper programmatically:

```python
import asyncio
from src.async_scrapers import UnifiedBookSearch, CoverDownloader

async def main():
    # Search across all sources
    async with UnifiedBookSearch() as search:
        # Search by ISBN
        result = await search.search_by_isbn("9780743273565")
        if result.success:
            print(f"Found: {result.data['title']}")
            print(f"Author: {result.data['author']}")
            print(f"Source: {result.source}")
        
        # Search by title
        result = await search.search_by_title("Władca Pierścieni", author="Tolkien")
        if result.success:
            for book in result.results:
                print(f"- {book['title']} by {book['author']}")
        
        # Search all sources and compare
        results = await search.search_all_sources(isbn="9780743273565")
        for source, data in results['sources'].items():
            status = "✓" if data['success'] else "✗"
            print(f"{status} {source}")

# Download covers
async with CoverDownloader() as downloader:
    cover_path = await downloader.download_cover("9780743273565", size='L')
    print(f"Cover saved to: {cover_path}")

asyncio.run(main())
```

### Using Individual Scrapers

```python
import asyncio
from src.async_scrapers import GoogleBooksScraper, OpenLibraryScraper

async def main():
    # Google Books API
    async with GoogleBooksScraper() as scraper:
        result = await scraper.search_by_isbn("9780743273565")
        if result.success:
            print(result.data)
    
    # Open Library API
    async with OpenLibraryScraper() as scraper:
        result = await scraper.search_by_title("The Great Gatsby")
        if result.success:
            print(result.data)

asyncio.run(main())
```

## Data Sources

The scraper uses the following sources (in order of preference):

1. **Google Books API** - Most reliable, good coverage
2. **OpenLibrary API** - Open data, no rate limits
3. **LubimyCzytac.pl** - Polish books (scraping)
4. **Goodreads** - Last resort, may be blocked

## Output Data Structure

### Book Metadata (JSON)

```json
{
  "title": "The Great Gatsby",
  "author": "F. Scott Fitzgerald",
  "isbn": "9780743273565",
  "isbn13": "9780743273565",
  "isbn10": "0743273567",
  "description": "The story of the fabulously wealthy Jay Gatsby...",
  "cover_url": "https://books.google.com/books/content?id=...",
  "publication_year": 2004,
  "page_count": 180,
  "genre": "Fiction",
  "language": "en",
  "publisher": "Scribner",
  "average_rating": 3.93,
  "ratings_count": 4256789,
  "source": "google_books",
  "source_url": "https://books.google.com/books?id=...",
  "source_id": "..."
}
```

## Project Structure

```
goodreads-scraper-modern/
├── src/
│   ├── __init__.py              # Package initialization
│   ├── utils.py                 # Utility functions
│   └── async_scrapers/          # Async scraper modules
│       ├── __init__.py
│       ├── base.py              # BaseScraper, BookMetadata, ScrapingResult
│       ├── google_books_scraper.py
│       ├── openlibrary_scraper.py
│       ├── lubimyczytac_scraper.py
│       ├── goodreads_scraper.py
│       ├── unified_search.py    # UnifiedBookSearch
│       └── cover_downloader.py
├── examples/                    # Usage examples
├── tests/                       # Test suite
├── data/                        # Output directory
├── covers/                      # Covers directory
├── config.py                    # Configuration
├── run.py                       # CLI entry point
├── requirements.txt
└── README.md
```

## Configuration

Edit `config.py` to customize:

- `DEFAULT_DELAY`: Delay between requests (default: 0.5s)
- `MAX_RETRIES`: Maximum retry attempts (default: 3)
- `DEFAULT_COVER_SIZE`: Default cover size (default: 'L')
- `USER_AGENTS`: List of user agents for rotation

## Rate Limiting & Ethics

This scraper includes built-in rate limiting:

- Default 0.5-second delay between requests
- Exponential backoff on failures
- Randomized user agents
- Configurable retry logic

**Please be responsible:**
- Don't scrape too aggressively
- Respect robots.txt
- Consider using official APIs when available

## Testing

Run tests:

```bash
# Run all tests
python -m pytest tests/

# Run with coverage
python -m pytest tests/ --cov=src --cov-report=html

# Using Makefile
make test
```

## Migration from v2.x

The v3.0 introduces async/await pattern. If you were using the old synchronous API:

**Old (v2.x):**
```python
from src.scraper import GoodreadsScraper

scraper = GoodreadsScraper()
book = scraper.scrape_book(1934)
```

**New (v3.0):**
```python
import asyncio
from src.async_scrapers import UnifiedBookSearch

async def main():
    async with UnifiedBookSearch() as search:
        result = await search.search_by_isbn("9780743273565")
        book = result.data

asyncio.run(main())
```

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Changelog

### v3.0.0 (2024)
- Complete rewrite with async/await pattern
- Multi-source search with automatic fallback
- New scrapers: Google Books, OpenLibrary, LubimyCzytac.pl
- UnifiedBookSearch for seamless source switching
- Improved performance with concurrent requests

### v2.0.0 (2024)
- Original synchronous version
- Goodreads scraping
- Cover downloading from Open Library and Google Books

---

**Note**: Source websites may change their layout which could break scraping. If you encounter issues, please check for updates or report an issue.
