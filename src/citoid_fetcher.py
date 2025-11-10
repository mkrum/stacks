"""Fetch bibliographic metadata using Wikipedia's Citoid service.

Citoid uses Zotero's translators to fetch metadata from URLs, DOIs, ISBNs,
PMIDs, PMCIDs, and more. This is a general solution that works with any
source that Zotero supports (arXiv, journals, books, etc.).
"""

import urllib.request
import urllib.parse
import json
from typing import Optional, Dict


CITOID_API_URL = "https://en.wikipedia.org/api/rest_v1/data/citation/zotero/{}"


def fetch_metadata_from_url(url: str, timeout: int = 10) -> Optional[Dict]:
    """Fetch bibliographic metadata from a URL using Citoid/Zotero translators.

    This works with:
    - arXiv URLs (https://arxiv.org/abs/...)
    - DOI URLs (https://doi.org/...)
    - Journal article pages
    - PubMed links
    - And many more sources supported by Zotero

    Args:
        url: URL to fetch metadata for
        timeout: Request timeout in seconds

    Returns:
        Dictionary with Zotero-formatted metadata, or None if fetch fails.
        The returned dict can be used directly with Zotero's create_items().

    Example:
        >>> metadata = fetch_metadata_from_url("https://doi.org/10.1038/nature14539")
        >>> metadata['title']
        'Deep learning'
        >>> metadata['creators']
        [{'firstName': 'Yann', 'lastName': 'LeCun', 'creatorType': 'author'}, ...]
    """
    if not url:
        return None

    # URL-encode the input URL
    encoded_url = urllib.parse.quote(url, safe='')

    # Build API request
    api_url = CITOID_API_URL.format(encoded_url)

    try:
        # Add User-Agent header (Wikipedia API requires it)
        # Users should customize this with their own project info and contact
        req = urllib.request.Request(
            api_url,
            headers={
                'User-Agent': 'Stacks-OrgZoteroSync/1.0 (Personal research tool)'
            }
        )

        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.loads(response.read())

        # Citoid returns a list; take the first result
        if isinstance(data, list) and len(data) > 0:
            return data[0]
        elif isinstance(data, dict) and 'error' in data:
            print(f"Citoid error: {data['error']}")
            return None
        else:
            return None

    except Exception as e:
        print(f"Warning: Failed to fetch metadata from Citoid for {url}: {e}")
        return None


def enrich_item_with_metadata(item_template: dict, metadata: Dict) -> dict:
    """Enrich a Zotero item template with fetched metadata.

    Args:
        item_template: Base Zotero item template (from zot.item_template())
        metadata: Metadata from fetch_metadata_from_url()

    Returns:
        Updated item template with enriched metadata
    """
    # Copy relevant fields from metadata to item template
    # Note: We preserve any fields already set in the template

    # Basic fields
    if 'title' in metadata and not item_template.get('title'):
        item_template['title'] = metadata['title']

    if 'abstractNote' in metadata and not item_template.get('abstractNote'):
        item_template['abstractNote'] = metadata['abstractNote']

    if 'date' in metadata and not item_template.get('date'):
        item_template['date'] = metadata['date']

    # Creators (authors, editors, etc.)
    if 'creators' in metadata:
        # Check if template has any meaningful creators (not just empty placeholders)
        existing_creators = item_template.get('creators', [])
        has_real_creators = any(
            c.get('lastName') or c.get('name') or c.get('firstName')
            for c in existing_creators
        )
        if not has_real_creators:
            item_template['creators'] = metadata['creators']

    # Publication details
    if 'publicationTitle' in metadata and not item_template.get('publicationTitle'):
        item_template['publicationTitle'] = metadata['publicationTitle']

    if 'volume' in metadata and not item_template.get('volume'):
        item_template['volume'] = metadata['volume']

    if 'issue' in metadata and not item_template.get('issue'):
        item_template['issue'] = metadata['issue']

    if 'pages' in metadata and not item_template.get('pages'):
        item_template['pages'] = metadata['pages']

    # Identifiers
    if 'DOI' in metadata and not item_template.get('DOI'):
        item_template['DOI'] = metadata['DOI']

    if 'ISSN' in metadata and not item_template.get('ISSN'):
        item_template['ISSN'] = metadata['ISSN']

    if 'ISBN' in metadata and not item_template.get('ISBN'):
        item_template['ISBN'] = metadata['ISBN']

    # Tags (merge if needed)
    if 'tags' in metadata:
        existing_tags = {tag['tag'] for tag in item_template.get('tags', [])}
        for tag in metadata['tags']:
            if tag['tag'] not in existing_tags:
                item_template.setdefault('tags', []).append(tag)

    # Other useful fields
    for field in ['language', 'libraryCatalog', 'rights', 'extra']:
        if field in metadata and not item_template.get(field):
            item_template[field] = metadata[field]

    return item_template


if __name__ == '__main__':
    """Test the Citoid fetcher."""
    import sys

    test_urls = [
        "https://doi.org/10.1038/nature14539",  # Nature paper
        "https://arxiv.org/abs/1706.03762",      # arXiv paper
        "https://www.ncbi.nlm.nih.gov/pubmed/12345678",  # PubMed
    ]

    for url in test_urls:
        print(f"\n{'='*60}")
        print(f"Testing: {url}")
        print('='*60)

        metadata = fetch_metadata_from_url(url)

        if metadata:
            print(f"✓ Success!")
            print(f"  Title: {metadata.get('title', 'N/A')[:80]}")
            print(f"  Type: {metadata.get('itemType', 'N/A')}")
            print(f"  Date: {metadata.get('date', 'N/A')}")

            authors = metadata.get('creators', [])
            if authors:
                author_names = [f"{c.get('firstName', '')} {c.get('lastName', '')}".strip() for c in authors[:3]]
                print(f"  Authors: {', '.join(author_names)}")
                if len(authors) > 3:
                    print(f"           ... and {len(authors) - 3} more")

            if 'abstractNote' in metadata:
                abstract = metadata['abstractNote'][:200] + "..." if len(metadata['abstractNote']) > 200 else metadata['abstractNote']
                print(f"  Abstract: {abstract}")
        else:
            print("✗ Failed to fetch metadata")

    sys.exit(0)
