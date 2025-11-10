"""Generate org-mode files from Paper objects."""

import sys
from typing import List
from collections import defaultdict
from pathlib import Path

from .models import Paper


def generate_org_file(papers: List[Paper], output_path: str) -> None:
    """Generate an org-mode file from a list of papers.

    Args:
        papers: List of Paper objects
        output_path: Path to write the org file
    """
    content = generate_org_content(papers)

    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(content)


def generate_org_content(papers: List[Paper]) -> str:
    """Generate org-mode content from papers.

    Args:
        papers: List of Paper objects

    Returns:
        Org-mode formatted string
    """
    # Group papers by category
    by_category = defaultdict(list)
    for paper in papers:
        by_category[paper.category].append(paper)

    # Build org content
    sections = []

    for category, category_papers in sorted(by_category.items()):
        # L1 header - category
        sections.append(f"* {category}")

        for paper in category_papers:
            # L2 header - paper title
            sections.append(f"** {paper.title}")

            # URL on next line (if exists)
            if paper.url:
                sections.append(paper.url)

            # Notes content (if exists)
            if paper.notes:
                # Add notes with proper spacing
                sections.append(paper.notes)

            # Add blank line between papers
            sections.append("")

    # Join all sections
    content = '\n'.join(sections)

    # Clean up excessive blank lines at the end
    content = content.rstrip() + '\n'

    return content


def format_paper_section(paper: Paper) -> str:
    """Format a single paper as an org-mode section.

    Args:
        paper: Paper object

    Returns:
        Org-mode formatted string for this paper
    """
    lines = []

    # Title (L2 header)
    lines.append(f"** {paper.title}")

    # URL
    if paper.url:
        lines.append(paper.url)

    # Notes
    if paper.notes:
        lines.append(paper.notes)

    return '\n'.join(lines)


if __name__ == '__main__':
    """Test the generator."""
    from .org_parser import parse_org_file

    # Parse existing notes.org
    notes_path = Path(__file__).parent.parent / 'notes.org'
    print(f"Parsing {notes_path}...")
    papers = parse_org_file(str(notes_path))

    print(f"Found {len(papers)} papers")

    # Generate new org content
    output_path = Path(__file__).parent.parent / 'notes_generated.org'
    print(f"Generating {output_path}...")
    generate_org_file(papers, str(output_path))

    print("Done! Check notes_generated.org")

    # Show first 30 lines
    with open(output_path, 'r') as f:
        lines = f.readlines()[:30]
        print("\nFirst 30 lines of generated file:")
        print(''.join(lines))
