"""Parser for org-mode files to extract papers and notes."""

import re
from typing import List, Optional
from pathlib import Path

from .models import Paper


def parse_org_file(file_path: str) -> List[Paper]:
    """Parse an org-mode file and extract papers with notes.

    Args:
        file_path: Path to the org-mode file

    Returns:
        List of Paper objects
    """
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    return parse_org_content(content)


def parse_org_content(content: str) -> List[Paper]:
    """Parse org-mode content and extract papers.

    Args:
        content: Org-mode file content as string

    Returns:
        List of Paper objects
    """
    papers = []
    lines = content.split('\n')

    current_category = None
    current_paper = None
    current_notes_lines = []
    in_paper = False

    i = 0
    while i < len(lines):
        line = lines[i]

        # L1 header - new category
        if line.startswith('* ') and not line.startswith('** '):
            # Save previous paper if exists
            if current_paper:
                _finalize_paper(current_paper, current_notes_lines)
                papers.append(current_paper)
                current_paper = None
                current_notes_lines = []
                in_paper = False

            # Extract category name (strip the '* ')
            current_category = line[2:].strip()
            i += 1
            continue

        # L2 header - new paper
        if line.startswith('** '):
            # Save previous paper if exists
            if current_paper:
                _finalize_paper(current_paper, current_notes_lines)
                papers.append(current_paper)
                current_notes_lines = []

            # Extract paper title (strip the '** ')
            title = line[3:].strip()

            # Initialize new paper
            current_paper = Paper(
                title=title,
                category=current_category or "Uncategorized"
            )
            in_paper = True

            # Look ahead for URL on next non-empty line
            j = i + 1
            while j < len(lines):
                next_line = lines[j].strip()
                if next_line:  # Non-empty line
                    if _is_url(next_line):
                        current_paper.url = next_line
                        i = j  # Skip the URL line
                    break
                j += 1

            i += 1
            continue

        # Content line - add to current paper's notes
        if in_paper and current_paper:
            # Don't add if it's the URL line (already extracted)
            if not (line.strip() and line.strip() == current_paper.url):
                current_notes_lines.append(line)

        i += 1

    # Save last paper if exists
    if current_paper:
        _finalize_paper(current_paper, current_notes_lines)
        papers.append(current_paper)

    return papers


def _finalize_paper(paper: Paper, notes_lines: List[str]) -> None:
    """Process and finalize a paper's notes content.

    Args:
        paper: Paper object to finalize
        notes_lines: List of note content lines
    """
    # Join notes and strip leading/trailing whitespace
    notes_content = '\n'.join(notes_lines).strip()

    # Store raw org content
    paper.raw_org_content = notes_content

    # Extract images
    paper.images = extract_images(notes_content)

    # Store notes (preserving org-mode formatting)
    paper.notes = notes_content


def extract_images(content: str) -> List[str]:
    """Extract image file paths from org-mode content.

    Looks for patterns like: [[./images/filename.png]]

    Args:
        content: Org-mode text content

    Returns:
        List of image file paths
    """
    # Regex pattern for org-mode links: [[path]]
    pattern = r'\[\[(\.\/images\/[^\]]+)\]\]'
    matches = re.findall(pattern, content)
    return matches


def _is_url(text: str) -> bool:
    """Check if a line is a URL.

    Args:
        text: Text to check

    Returns:
        True if text appears to be a URL
    """
    text = text.strip()
    return text.startswith('http://') or text.startswith('https://')


def extract_paper_by_title(file_path: str, title: str) -> Optional[Paper]:
    """Extract a specific paper by title.

    Args:
        file_path: Path to org file
        title: Paper title to search for

    Returns:
        Paper object if found, None otherwise
    """
    papers = parse_org_file(file_path)
    for paper in papers:
        if paper.title == title:
            return paper
    return None


def get_paper_statistics(papers: List[Paper]) -> dict:
    """Get statistics about parsed papers.

    Args:
        papers: List of Paper objects

    Returns:
        Dictionary with statistics
    """
    stats = {
        'total_papers': len(papers),
        'papers_with_notes': sum(1 for p in papers if p.has_notes),
        'papers_with_images': sum(1 for p in papers if p.has_images),
        'papers_with_url': sum(1 for p in papers if p.url),
        'total_images': sum(len(p.images) for p in papers),
        'categories': {},
    }

    # Count papers per category
    for paper in papers:
        cat = paper.category
        if cat not in stats['categories']:
            stats['categories'][cat] = 0
        stats['categories'][cat] += 1

    return stats


if __name__ == '__main__':
    """Test the parser on notes.org."""
    import sys
    from pathlib import Path

    # Try to find notes.org
    notes_path = Path(__file__).parent.parent / 'notes.org'

    if not notes_path.exists():
        print(f"Error: notes.org not found at {notes_path}")
        sys.exit(1)

    print(f"Parsing {notes_path}...")
    papers = parse_org_file(str(notes_path))

    print(f"\nFound {len(papers)} papers!")
    print("\nStatistics:")
    stats = get_paper_statistics(papers)
    for key, value in stats.items():
        if key != 'categories':
            print(f"  {key}: {value}")

    print("\nPapers per category:")
    for cat, count in stats['categories'].items():
        print(f"  {cat}: {count}")

    print("\nFirst 5 papers:")
    for i, paper in enumerate(papers[:5]):
        print(f"\n{i+1}. {paper}")
        if paper.url:
            print(f"   URL: {paper.url}")
        if paper.has_notes:
            notes_preview = paper.notes[:100].replace('\n', ' ')
            print(f"   Notes: {notes_preview}...")
        if paper.has_images:
            print(f"   Images: {paper.images}")
