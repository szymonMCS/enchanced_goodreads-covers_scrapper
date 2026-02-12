#!/usr/bin/env python3
"""
Goodreads Scraper - Command Line Interface (Async)

Main entry point for the async book scraper with support for:
- Scraping single or multiple books
- Downloading book covers
- Various output formats
- Multi-source book search with automatic fallback

Usage:
    python run.py --book-id 1934
    python run.py --book-id 1934 --with-covers
    python run.py --file books.txt
    python run.py --cover-only --isbn 9780140449136
    python run.py --search-isbn 9788383357300
    python run.py --search-title "Władca Pierścieni" --author "Tolkien"
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import List, Optional

import config
from src.async_scrapers import (
    GoodreadsScraper,
    UnifiedBookSearch,
    CoverDownloader,
)
from src.utils import setup_logger, save_json, save_csv, format_timestamp

logger = setup_logger(__name__)


def create_parser() -> argparse.ArgumentParser:
    """Create and configure argument parser."""
    parser = argparse.ArgumentParser(
        description="Goodreads Scraper - Extract book metadata and covers",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Scrape a single book
  python run.py --book-id 1934
  
  # Scrape with covers
  python run.py --book-id 1934 --with-covers
  
  # Scrape multiple books from file
  python run.py --file books.txt
  
  # Download cover only
  python run.py --cover-only --isbn 9780140449136
  
  # Search by ISBN (multi-source with fallback)
  python run.py --search-isbn 9788383357300
  
  # Search by title across all sources
  python run.py --search-title "Władca Pierścieni" --author "Tolkien"
  
  # Search all sources and compare results
  python run.py --search-all --isbn 9788383357300
        """
    )
    
    # Input options
    input_group = parser.add_mutually_exclusive_group()
    input_group.add_argument(
        "--book-id", "-b",
        type=str,
        help="Goodreads book ID to scrape"
    )
    input_group.add_argument(
        "--file", "-f",
        type=str,
        help="File containing book IDs (one per line)"
    )
    input_group.add_argument(
        "--cover-only", "-c",
        action="store_true",
        help="Download cover only (requires --isbn)"
    )
    input_group.add_argument(
        "--search-isbn",
        type=str,
        help="Search book by ISBN across all sources"
    )
    input_group.add_argument(
        "--search-title",
        type=str,
        help="Search books by title across all sources"
    )
    input_group.add_argument(
        "--search-all",
        action="store_true",
        help="Search all sources and return combined results"
    )
    
    # Search options
    parser.add_argument(
        "--author",
        type=str,
        help="Author name for title search"
    )
    parser.add_argument(
        "--sources",
        type=str,
        nargs="+
",help="Preferred source order (e.g., google_books openlibrary lubimyczytac goodreads)"
    )
    
    # Cover options
    parser.add_argument(
        "--isbn",
        type=str,
        help="ISBN for cover download"
    )
    parser.add_argument(
        "--with-covers", "-w",
        action="store_true",
        help="Also download book covers"
    )
    parser.add_argument(
        "--cover-size", "-s",
        type=str,
        choices=["S", "M", "L"],
        default="L",
        help="Cover size (default: L)"
    )
    parser.add_argument(
        "--cover-source",
        type=str,
        choices=["open_library", "google_books"],
        default="open_library",
        help="Preferred cover source"
    )
    
    # Output options
    parser.add_argument(
        "--output", "-o",
        type=str,
        default=str(config.DATA_DIR),
        help=f"Output directory (default: {config.DATA_DIR})"
    )
    parser.add_argument(
        "--format",
        type=str,
        choices=["json", "csv"],
        default="json",
        help="Output format (default: json)"
    )
    parser.add_argument(
        "--covers-dir",
        type=str,
        default=str(config.COVERS_DIR),
        help=f"Covers directory (default: {config.COVERS_DIR})"
    )
    
    # Scraping options
    parser.add_argument(
        "--delay",
        type=float,
        default=config.DEFAULT_DELAY,
        help=f"Delay between requests in seconds (default: {config.DEFAULT_DELAY})"
    )
    parser.add_argument(
        "--max-retries",
        type=int,
        default=config.MAX_RETRIES,
        help=f"Maximum retries for failed requests (default: {config.MAX_RETRIES})"
    )
    
    # Other options
    parser.add_argument(
        "--quiet", "-q",
        action="store_true",
        help="Suppress progress output"
    )
    parser.add_argument(
        "--version", "-v",
        action="version",
        version="%(prog)s 3.0.0"
    )
    
    return parser


def read_book_ids_from_file(filepath: str) -> List[str]:
    """Read book IDs from file."""
    path = Path(filepath)
    if not path.exists():
        logger.error(f"File not found: {filepath}")
        sys.exit(1)
    
    with open(path, 'r') as f:
        ids = [line.strip() for line in f if line.strip() and not line.startswith('#')]
    
    logger.info(f"Read {len(ids)} book IDs from {filepath}")
    return ids


async def scrape_single_book(args: argparse.Namespace) -> None:
    """Scrape a single book."""
    async with GoodreadsScraper() as scraper:
        logger.info(f"Scraping book ID: {args.book_id}")
        result = await scraper.search_by_isbn(args.book_id)
        
        if not result.success or not result.data:
            logger.error(f"Failed to scrape book {args.book_id}: {result.error}")
            sys.exit(1)
        
        book = result.data
        book["book_id"] = args.book_id
        book["scraped_at"] = format_timestamp()
        
        # Save book data
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        timestamp = format_timestamp()
        if args.format == "json":
            output_file = output_dir / f"book_{args.book_id}_{timestamp}.json"
            save_json(book, output_file)
        else:
            output_file = output_dir / f"book_{args.book_id}_{timestamp}.csv"
            save_csv([book], output_file)
        
        logger.info(f"Saved book data to {output_file}")
        
        # Download cover if requested
        if args.with_covers:
            isbn = book.get("isbn13") or book.get("isbn")
            if isbn:
                async with CoverDownloader(
                    output_dir=args.covers_dir,
                    delay=args.delay
                ) as downloader:
                    cover_path = await downloader.download_cover(
                        isbn,
                        size=args.cover_size,
                        prefer_source=args.cover_source
                    )
                    if cover_path:
                        logger.info(f"Downloaded cover to {cover_path}")
                    else:
                        logger.warning("Failed to download cover")
            else:
                logger.warning("No ISBN available for cover download")


async def scrape_multiple_books(args: argparse.Namespace) -> None:
    """Scrape multiple books from file."""
    book_ids = read_book_ids_from_file(args.file)
    
    if not book_ids:
        logger.error("No book IDs found in file")
        sys.exit(1)
    
    books = []
    failed = []
    
    async with GoodreadsScraper() as scraper:
        for book_id in book_ids:
            result = await scraper.search_by_isbn(book_id)
            if result.success and result.data:
                book = result.data
                book["book_id"] = book_id
                book["scraped_at"] = format_timestamp()
                books.append(book)
                logger.info(f"Scraped: {book.get('title', 'Unknown')}")
            else:
                failed.append(book_id)
                logger.warning(f"Failed to scrape book {book_id}: {result.error}")
    
    # Save results
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    timestamp = format_timestamp()
    
    if args.format == "json":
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
    if args.with_covers:
        isbns = [b.get("isbn13") or b.get("isbn") for b in books if b.get("isbn13") or b.get("isbn")]
        if isbns:
            async with CoverDownloader(
                output_dir=args.covers_dir,
                delay=args.delay
            ) as downloader:
                successful, failed_covers = await downloader.download_covers(
                    isbns,
                    size=args.cover_size,
                    prefer_source=args.cover_source,
                    show_progress=not args.quiet
                )
                logger.info(f"Downloaded {len(successful)}/{len(isbns)} covers")


async def download_cover_only(args: argparse.Namespace) -> None:
    """Download cover only."""
    if not args.isbn:
        logger.error("--isbn is required with --cover-only")
        sys.exit(1)
    
    async with CoverDownloader(
        output_dir=args.covers_dir,
        delay=args.delay
    ) as downloader:
        logger.info(f"Downloading cover for ISBN: {args.isbn}")
        cover_path = await downloader.download_cover(
            args.isbn,
            size=args.cover_size,
            prefer_source=args.cover_source
        )
        
        if cover_path:
            logger.info(f"Downloaded cover to {cover_path}")
        else:
            logger.error("Failed to download cover")
            sys.exit(1)


async def search_by_isbn(args: argparse.Namespace) -> None:
    """Search book by ISBN across all sources."""
    async with UnifiedBookSearch() as search:
        result = await search.search_by_isbn(
            args.search_isbn,
            preferred_sources=args.sources
        )
        
        if result.success:
            logger.info(f"✓ Found book: {result.data.get('title', 'Unknown')}")
            logger.info(f"  Author: {result.data.get('author', 'Unknown')}")
            logger.info(f"  Source: {result.source}")
            logger.info(f"  Confidence: {result.confidence}")
            
            # Save result
            output_dir = Path(args.output)
            output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = format_timestamp()
            
            output_data = {
                "query": {"isbn": args.search_isbn},
                "result": result.data,
                "source": result.source,
                "confidence": result.confidence,
                "sources_tried": result.sources_tried,
            }
            
            if args.format == "json":
                output_file = output_dir / f"search_isbn_{args.search_isbn}_{timestamp}.json"
                save_json(output_data, output_file)
            else:
                output_file = output_dir / f"search_isbn_{args.search_isbn}_{timestamp}.csv"
                save_csv([output_data], output_file)
            
            logger.info(f"Saved result to {output_file}")
            
            # Download cover if requested
            if args.with_covers:
                isbn = result.data.get("isbn13") or result.data.get("isbn")
                if isbn:
                    async with CoverDownloader(
                        output_dir=args.covers_dir,
                        delay=args.delay
                    ) as downloader:
                        cover_path = await downloader.download_cover(
                            isbn,
                            size=args.cover_size,
                            prefer_source=args.cover_source
                        )
                        if cover_path:
                            logger.info(f"Downloaded cover to {cover_path}")
        else:
            logger.error(f"✗ Book not found: {result.error}")
            logger.info(f"Sources tried: {', '.join(result.sources_tried)}")
            sys.exit(1)


async def search_by_title(args: argparse.Namespace) -> None:
    """Search books by title across all sources."""
    async with UnifiedBookSearch() as search:
        result = await search.search_by_title(
            args.search_title,
            author=args.author,
            preferred_sources=args.sources
        )
        
        if result.success:
            books = result.results or []
            logger.info(f"✓ Found {len(books)} books from {result.source}")
            
            for i, book in enumerate(books[:5], 1):
                logger.info(f"  {i}. {book.get('title')} by {book.get('author', 'Unknown')}")
            
            # Save result
            output_dir = Path(args.output)
            output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = format_timestamp()
            
            output_data = {
                "query": {"title": args.search_title, "author": args.author},
                "results": books,
                "source": result.source,
                "confidence": result.confidence,
                "sources_tried": result.sources_tried,
            }
            
            if args.format == "json":
                output_file = output_dir / f"search_title_{timestamp}.json"
                save_json(output_data, output_file)
            else:
                output_file = output_dir / f"search_title_{timestamp}.csv"
                save_csv(books, output_file)
            
            logger.info(f"Saved {len(books)} results to {output_file}")
        else:
            logger.error(f"✗ No books found: {result.error}")
            logger.info(f"Sources tried: {', '.join(result.sources_tried)}")
            sys.exit(1)


async def search_all_sources(args: argparse.Namespace) -> None:
    """Search all sources and return combined results."""
    if not args.isbn and not args.search_title:
        logger.error("--search-all requires --isbn or --search-title")
        sys.exit(1)
    
    async with UnifiedBookSearch() as search:
        results = await search.search_all_sources(
            isbn=args.isbn,
            title=args.search_title,
            author=args.author
        )
        
        # Print summary
        logger.info("=" * 50)
        logger.info("Search Results Summary")
        logger.info("=" * 50)
        
        for source, data in results["sources"].items():
            status = "✓" if data["success"] else "✗"
            logger.info(f"{status} {source}: {'OK' if data['success'] else data.get('error', 'Failed')}")
        
        best = results.get("best_match")
        if best:
            logger.info("-" * 50)
            logger.info(f"Best match: {best['source']} (confidence: {best['confidence']})")
            if best['data']:
                logger.info(f"Title: {best['data'].get('title', 'Unknown')}")
                logger.info(f"Author: {best['data'].get('author', 'Unknown')}")
        
        # Save results
        output_dir = Path(args.output)
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = format_timestamp()
        
        output_file = output_dir / f"search_all_{timestamp}.json"
        save_json(results, output_file)
        logger.info(f"Saved full results to {output_file}")


async def main() -> None:
    """Main entry point."""
    parser = create_parser()
    args = parser.parse_args()
    
    try:
        if args.cover_only:
            await download_cover_only(args)
        elif args.book_id:
            await scrape_single_book(args)
        elif args.file:
            await scrape_multiple_books(args)
        elif args.search_isbn:
            await search_by_isbn(args)
        elif args.search_title:
            await search_by_title(args)
        elif args.search_all:
            await search_all_sources(args)
        else:
            parser.print_help()
            sys.exit(1)
    except KeyboardInterrupt:
        logger.info("Operation cancelled by user")
        sys.exit(130)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
