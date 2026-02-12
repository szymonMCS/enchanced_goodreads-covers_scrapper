# Goodreads Scraper Modern

A modern, production-ready Python scraper for extracting book metadata and covers from Goodreads, with support for multiple cover sources and export formats.

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## Features

- **Book Metadata Scraping**: Extract title, author, ISBN, rating, description, genres, and more
- **Cover Downloading**: Download book covers from Open Library and Google Books APIs
- **Multiple Output Formats**: Export data as JSON or CSV
- **Robust Error Handling**: Retry logic with exponential backoff
- **Rate Limiting**: Configurable delays between requests
- **Progress Tracking**: Visual progress bars for long operations
- **CLI Interface**: Easy-to-use command-line interface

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

### Scrape a Single Book

```bash
python run.py --book-id 1934
```

### Scrape with Cover Download

```bash
python run.py --book-id 1934 --with-covers
```

### Scrape Multiple Books

Create a file `books.txt` with book IDs (one per line):
```
1934
18135
7624
```

Then run:
```bash
python run.py --file books.txt --with-covers
```

### Download Cover Only

```bash
python run.py --cover-only --isbn 9780140449136
```

## Usage

### Command Line Options

```
python run.py [OPTIONS]

Input Options:
  --book-id, -b TEXT       Goodreads book ID to scrape
  --file, -f TEXT          File containing book IDs (one per line)
  --cover-only, -c         Download cover only (requires --isbn)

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
  --delay FLOAT            Delay between requests in seconds (default: 2.0)
  --max-retries INTEGER    Maximum retries for failed requests (default: 3)
  --max-review-pages INT   Maximum review pages to scrape (default: 10)

Other Options:
  --with-reviews           Also scrape reviews
  --quiet, -q              Suppress progress output
  --version, -v            Show version
```

### Examples

#### Scrape a book and save as CSV
```bash
python run.py --book-id 1934 --format csv
```

#### Scrape with custom output directory
```bash
python run.py --file books.txt --output ./my_data --with-covers
```

#### Download small covers from Google Books
```bash
python run.py --file books.txt --with-covers --cover-size S --cover-source google_books
```

## Python API

You can also use the scraper programmatically:

```python
from src.scraper import GoodreadsScraper
from src.cover_downloader import CoverDownloader

# Initialize scraper
scraper = GoodreadsScraper(delay=2.0)

# Scrape a single book
book = scraper.scrape_book(1934)
print(f"Title: {book['title']}")
print(f"Author: {book['author']}")
print(f"Rating: {book['rating']}")

# Download cover
downloader = CoverDownloader()
cover_path = downloader.download_cover(book['isbn13'], size='L')
print(f"Cover saved to: {cover_path}")

# Scrape multiple books
book_ids = [1934, 18135, 7624]
books = scraper.scrape_multiple_books(
    book_ids,
    output_dir='./data',
    output_format='json',
    with_covers=True,
    cover_downloader=downloader
)
```

## Output Data Structure

### Book Metadata (JSON)

```json
{
  "book_id": "1934",
  "url": "https://www.goodreads.com/book/show/1934",
  "scraped_at": "2024-01-15_10-30-00",
  "title": "The Great Gatsby",
  "author": "F. Scott Fitzgerald",
  "description": "The story of the fabulously wealthy Jay Gatsby...",
  "rating": 3.93,
  "rating_count": 4256789,
  "review_count": 98765,
  "isbn": "0743273567",
  "isbn13": "9780743273565",
  "pages": 180,
  "publisher": "Scribner",
  "publish_date": "September 30, 2004",
  "first_publish_date": "April 10, 1925",
  "genres": ["Classics", "Fiction", "Literature"],
  "cover_url": "https://images.gr-assets.com/books/1490528560l/1934.jpg",
  "series": null
}
```

### Cover Files

Covers are saved as: `covers/{isbn}_{size}.jpg`

Example: `covers/9780743273565_L.jpg`

## Cover Sources

### Open Library Covers API
- **URL Pattern**: `https://covers.openlibrary.org/b/isbn/{ISBN}-{size}.jpg`
- **Sizes**: S (~100px), M (~200px), L (~400px)
- **No API key required**
- **Rate limits**: Be respectful, use delays

### Google Books API
- **URL Pattern**: Via Google Books API
- **Sizes**: Various (thumbnail, small, medium, large)
- **API key optional** (higher rate limits with key)
- **Documentation**: https://developers.google.com/books

## Project Structure

```
goodreads-scraper-modern/
├── src/
│   ├── __init__.py          # Package initialization
│   ├── scraper.py           # Main Goodreads scraper
│   ├── cover_downloader.py  # Cover download functionality
│   ├── api_client.py        # API clients (Open Library, Google Books)
│   └── utils.py             # Utility functions
├── tests/
│   ├── __init__.py
│   └── test_scraper.py      # Unit tests
├── examples/                # Usage examples
├── data/                    # Output directory for scraped data
├── covers/                  # Output directory for covers
├── config.py                # Configuration settings
├── run.py                   # CLI entry point
├── requirements.txt         # Python dependencies
├── README.md               # This file
└── .gitignore              # Git ignore rules
```

## Configuration

Edit `config.py` to customize:

- `DEFAULT_DELAY`: Delay between requests (default: 2.0s)
- `MAX_RETRIES`: Maximum retry attempts (default: 3)
- `DEFAULT_COVER_SIZE`: Default cover size (default: 'L')
- `USER_AGENTS`: List of user agents for rotation

## Rate Limiting & Ethics

This scraper includes built-in rate limiting to be respectful to Goodreads servers:

- Default 2-second delay between requests
- Exponential backoff on failures
- Randomized user agents
- Configurable retry logic

**Please be responsible:**
- Don't scrape too aggressively
- Respect robots.txt
- Consider using official APIs when available
- This tool is for educational/personal use

## Limitations

- Goodreads may block or rate-limit excessive requests
- Some data may require JavaScript rendering (limited support)
- Review scraping is limited due to Goodreads' anti-scraping measures
- Layout changes may break selectors (report issues!)

## Troubleshooting

### "403 Forbidden" errors
- Increase delay: `--delay 5.0`
- Check if your IP is blocked
- Try using a different network

### Covers not downloading
- Verify ISBN is correct
- Try different source: `--cover-source google_books`
- Check if cover exists on Open Library/Google Books

### Slow performance
- Reduce delay if appropriate: `--delay 1.0`
- Use smaller cover sizes: `--cover-size S`
- Skip reviews: don't use `--with-reviews`

## Testing

This project has **100% test coverage** with comprehensive test suite.

### Quick Test Run

```bash
# Run all tests
python -m pytest tests/

# Run with coverage (requires 100%)
python -m pytest tests/ --cov=src --cov=run --cov-fail-under=100

# Using Makefile
make test-cov
```

### Test Statistics

- **Test Files**: 7
- **Total Test Lines**: ~3,249
- **Coverage Target**: 100%
- **Test Framework**: pytest

### Test Files

- `tests/test_utils.py` - Utility functions (567 lines)
- `tests/test_api_client.py` - API clients (470 lines)
- `tests/test_cover_downloader.py` - Cover downloading (470 lines)
- `tests/test_scraper.py` - Main scraper (846 lines)
- `tests/test_run.py` - CLI interface (542 lines)
- `tests/test_examples.py` - Example scripts (160 lines)

### Documentation

- [TESTING.md](TESTING.md) - Detailed testing guide
- [COVERAGE_SUMMARY.md](COVERAGE_SUMMARY.md) - Coverage breakdown

### CI/CD

Tests run automatically on every push and pull request via GitHub Actions.

[![Tests](https://github.com/yourusername/goodreads-scraper-modern/actions/workflows/tests.yml/badge.svg)](https://github.com/yourusername/goodreads-scraper-modern/actions)

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Disclaimer

This tool is for educational and personal use only. Please respect Goodreads' Terms of Service and robots.txt. The authors are not responsible for any misuse of this tool.

## Acknowledgments

- [Open Library](https://openlibrary.org/) for their free Covers API
- [Google Books](https://books.google.com/) for their API
- [BeautifulSoup](https://www.crummy.com/software/BeautifulSoup/) for HTML parsing

## Changelog

### v2.0.0 (2024)
- Complete rewrite with modern Python practices
- Added cover downloading from multiple sources
- Improved error handling and retry logic
- Added CLI interface
- Added comprehensive tests
- Type hints throughout

---

**Note**: Goodreads layout changes may require selector updates. If scraping fails, please check for updates or report an issue.
