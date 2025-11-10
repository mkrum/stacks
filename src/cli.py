"""Command-line interface for Stacks sync system."""

import argparse
import sys
import os
from pathlib import Path
from datetime import datetime

from .models import Paper
from .org_parser import parse_org_file, get_paper_statistics
from .org_generator import generate_org_file
from .zotero_client import ZoteroClient


def import_to_zotero(args):
    """Import papers from org file to Zotero."""
    notes_path = args.notes or os.getenv('NOTES_ORG_PATH', 'notes.org')
    images_dir = args.images or os.getenv('IMAGES_DIR', 'images')

    if not os.path.exists(notes_path):
        print(f"Error: Notes file not found: {notes_path}")
        sys.exit(1)

    print(f"Parsing {notes_path}...")
    papers = parse_org_file(notes_path)

    # Get statistics
    stats = get_paper_statistics(papers)
    print(f"\nFound {stats['total_papers']} papers:")
    print(f"  - {stats['papers_with_notes']} with notes")
    print(f"  - {stats['papers_with_images']} with images")
    print(f"  - {stats['total_images']} total images")

    # Filter papers if limit is set
    if args.limit:
        papers = papers[:args.limit]
        print(f"\nLimiting to first {args.limit} papers")

    # Initialize Zotero client
    print("\nConnecting to Zotero...")
    client = ZoteroClient()

    # Pre-load items cache for duplicate detection
    print("Loading existing items from Zotero...")
    client._get_all_items(use_cache=False)  # Force fresh fetch
    print(f"Found {len(client._items_cache)} existing items")

    # Import papers
    print(f"\nImporting {len(papers)} papers to Zotero...")
    created_count = 0
    updated_count = 0
    error_count = 0

    for i, paper in enumerate(papers, 1):
        try:
            print(f"\n[{i}/{len(papers)}] Processing: {paper.title}")
            item_key, was_created = client.create_paper(
                paper,
                images_dir,
                update_existing=True,
                fetch_metadata=args.fetch_metadata
            )

            if was_created:
                created_count += 1
                # Clear cache after creating new item so next iteration sees it
                client.clear_cache()
            else:
                updated_count += 1

        except Exception as e:
            print(f"  ERROR: {e}")
            error_count += 1
            if not args.continue_on_error:
                print("\nStopping due to error. Use --continue-on-error to keep going.")
                break

    print(f"\n{'='*60}")
    print(f"Import complete!")
    print(f"  Created: {created_count}")
    print(f"  Updated: {updated_count}")
    print(f"  Errors: {error_count}")


def export_from_zotero(args):
    """Export papers from Zotero to org file."""
    output_path = args.output or os.getenv('NOTES_ORG_PATH', 'notes.org')

    # Initialize Zotero client
    print("Connecting to Zotero...")
    client = ZoteroClient()

    # Fetch papers
    print("Fetching papers from Zotero...")
    papers = client.fetch_all_papers()

    print(f"\nFound {len(papers)} papers in Zotero")

    # Generate org file
    print(f"\nGenerating {output_path}...")
    generate_org_file(papers, output_path)

    print(f"✓ Export complete! Wrote {len(papers)} papers to {output_path}")


def show_status(args):
    """Show status of org file and Zotero library."""
    notes_path = args.notes or os.getenv('NOTES_ORG_PATH', 'notes.org')

    print("=== Org File Status ===")
    if os.path.exists(notes_path):
        papers = parse_org_file(notes_path)
        stats = get_paper_statistics(papers)

        print(f"File: {notes_path}")
        print(f"Total papers: {stats['total_papers']}")
        print(f"Papers with notes: {stats['papers_with_notes']}")
        print(f"Papers with images: {stats['papers_with_images']}")
        print(f"Papers with URLs: {stats['papers_with_url']}")
        print(f"Total images: {stats['total_images']}")

        print(f"\nCategories:")
        for cat, count in sorted(stats['categories'].items()):
            print(f"  {cat}: {count}")
    else:
        print(f"File not found: {notes_path}")

    print("\n=== Zotero Library Status ===")
    try:
        client = ZoteroClient()
        stats = client.get_library_stats()

        print(f"Total items: {stats['total_items']}")
        print(f"\nItem types:")
        for item_type, count in sorted(stats['item_types'].items()):
            print(f"  {item_type}: {count}")

        if stats['tags']:
            print(f"\nTop 10 tags:")
            sorted_tags = sorted(stats['tags'].items(), key=lambda x: x[1], reverse=True)
            for tag, count in sorted_tags[:10]:
                print(f"  {tag}: {count}")
    except Exception as e:
        print(f"Error connecting to Zotero: {e}")


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Stacks: Bidirectional sync between org-mode and Zotero',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Import all papers from notes.org to Zotero
  python -m src.cli import

  # Import only first 5 papers (for testing)
  python -m src.cli import --limit 5

  # Export from Zotero to notes.org
  python -m src.cli export

  # Show status
  python -m src.cli status
        """
    )

    subparsers = parser.add_subparsers(dest='command', help='Command to run')

    # Import command
    import_parser = subparsers.add_parser('import', help='Import from org to Zotero')
    import_parser.add_argument(
        '--notes',
        help='Path to notes.org file (default: from .env or notes.org)'
    )
    import_parser.add_argument(
        '--images',
        help='Path to images directory (default: from .env or images/)'
    )
    import_parser.add_argument(
        '--limit',
        type=int,
        help='Limit number of papers to import (for testing)'
    )
    import_parser.add_argument(
        '--continue-on-error',
        action='store_true',
        help='Continue importing even if errors occur'
    )
    import_parser.add_argument(
        '--fetch-metadata',
        action='store_true',
        default=True,
        help='Fetch metadata from URLs using Zotero translators (default: enabled)'
    )
    import_parser.add_argument(
        '--no-fetch-metadata',
        dest='fetch_metadata',
        action='store_false',
        help='Skip metadata fetching from URLs'
    )
    import_parser.set_defaults(func=import_to_zotero)

    # Export command
    export_parser = subparsers.add_parser('export', help='Export from Zotero to org')
    export_parser.add_argument(
        '--output',
        help='Output path for notes.org (default: from .env or notes.org)'
    )
    export_parser.set_defaults(func=export_from_zotero)

    # Status command
    status_parser = subparsers.add_parser('status', help='Show status of org and Zotero')
    status_parser.add_argument(
        '--notes',
        help='Path to notes.org file (default: from .env or notes.org)'
    )
    status_parser.set_defaults(func=show_status)

    # Parse arguments
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    # Run command
    args.func(args)


if __name__ == '__main__':
    main()
