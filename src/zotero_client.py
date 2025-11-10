"""High-level wrapper around pyzotero for paper management."""

import os
import time
from typing import List, Optional, Dict, Tuple
from pathlib import Path

from pyzotero import zotero
from dotenv import load_dotenv

from .models import Paper, ImageAttachment
from .html_converter import org_to_html, html_to_org, extract_image_references
from .citoid_fetcher import fetch_metadata_from_url, enrich_item_with_metadata


# Load environment variables
load_dotenv()


class ZoteroClient:
    """High-level client for Zotero operations."""

    def __init__(
        self,
        user_id: Optional[str] = None,
        api_key: Optional[str] = None,
        library_type: str = "user"
    ):
        """Initialize Zotero client.

        Args:
            user_id: Zotero user ID (from env if not provided)
            api_key: Zotero API key (from env if not provided)
            library_type: Library type (usually 'user')
        """
        self.user_id = user_id or os.getenv('ZOTERO_USER_ID')
        self.api_key = api_key or os.getenv('ZOTERO_API_KEY')
        self.library_type = library_type or os.getenv('ZOTERO_LIBRARY_TYPE', 'user')

        if not self.user_id or not self.api_key:
            raise ValueError(
                "Zotero credentials not found. Set ZOTERO_USER_ID and ZOTERO_API_KEY "
                "in .env file or pass them as arguments."
            )

        self.zot = zotero.Zotero(self.user_id, self.library_type, self.api_key)
        self._items_cache = None  # Cache for all items

    def _get_all_items(self, use_cache: bool = True) -> List:
        """Get all items, with optional caching.

        Args:
            use_cache: If True, use cached items if available

        Returns:
            List of all items
        """
        if use_cache and self._items_cache is not None:
            return self._items_cache

        self._items_cache = self.zot.items(limit=None)
        return self._items_cache

    def clear_cache(self):
        """Clear the items cache."""
        self._items_cache = None

    def find_paper_by_title(self, title: str, use_cache: bool = True) -> Optional[str]:
        """Find a paper in Zotero by title.

        Args:
            title: Paper title to search for
            use_cache: If True, use cached items

        Returns:
            Item key if found, None otherwise
        """
        items = self._get_all_items(use_cache=use_cache)

        for item in items:
            if item['data'].get('title', '').strip() == title.strip():
                return item['key']

        return None

    def find_paper_by_url(self, url: str, use_cache: bool = True) -> Optional[str]:
        """Find a paper in Zotero by URL.

        Args:
            url: Paper URL to search for
            use_cache: If True, use cached items

        Returns:
            Item key if found, None otherwise
        """
        if not url:
            return None

        items = self._get_all_items(use_cache=use_cache)

        for item in items:
            if item['data'].get('url', '').strip() == url.strip():
                return item['key']

        return None

    def create_paper(self, paper: Paper, images_dir: str = "./images", update_existing: bool = True, fetch_metadata: bool = True) -> tuple[str, bool]:
        """Create a paper in Zotero with notes and images, or update if exists.

        Args:
            paper: Paper object to create
            images_dir: Directory containing image files
            update_existing: If True, update existing papers; if False, skip them (default: True)
            fetch_metadata: If True, fetch metadata from URL using Citoid/Zotero translators (default: True)

        Returns:
            Tuple of (item_key, was_created) where was_created is True for new items

        Raises:
            FileNotFoundError: If image files don't exist
            Exception: If Zotero API call fails
        """
        # Check for duplicates
        existing_key = self.find_paper_by_url(paper.url) if paper.url else None
        if not existing_key:
            existing_key = self.find_paper_by_title(paper.title)

        if existing_key:
            paper.zotero_key = existing_key
            if update_existing:
                print(f"Paper already exists, updating: '{paper.title}' (key: {existing_key})")
                self.update_paper(paper, images_dir)
                return existing_key, False
            else:
                print(f"Paper already exists, skipping: '{paper.title}' (key: {existing_key})")
                return existing_key, False

        # Try to fetch metadata from URL using Citoid/Zotero translators
        fetched_metadata = None
        if fetch_metadata and paper.url:
            print(f"Fetching metadata from URL: {paper.url}")
            fetched_metadata = fetch_metadata_from_url(paper.url)
            if fetched_metadata:
                print(f"✓ Fetched metadata: {fetched_metadata.get('itemType', 'unknown type')}, "
                      f"{len(fetched_metadata.get('creators', []))} authors")

        # Create the paper item
        item_template = self.zot.item_template(paper.zotero_item_type)

        # Set basic fields from paper
        item_template['title'] = paper.title
        if paper.url:
            item_template['url'] = paper.url

        # Add tags: category + any additional tags
        all_tags = [{'tag': paper.category}] + [{'tag': tag} for tag in paper.tags]
        item_template['tags'] = all_tags

        # Enrich with fetched metadata if available
        if fetched_metadata:
            item_template = enrich_item_with_metadata(item_template, fetched_metadata)
            # Preserve our category tag even if Citoid adds others
            item_template['tags'] = all_tags + [tag for tag in item_template.get('tags', [])
                                                 if tag not in all_tags]

        # Create the item
        resp = self.zot.create_items([item_template])

        if 'successful' not in resp or '0' not in resp['successful']:
            raise Exception(f"Failed to create paper: {resp}")

        item_key = resp['successful']['0']['key']
        paper.zotero_key = item_key
        paper.zotero_version = resp['successful']['0']['version']

        print(f"Created paper '{paper.title}' with key: {item_key}")

        # Create note with HTML content (images will be embedded as base64)
        if paper.notes:
            html_content = org_to_html(paper.notes, images_dir=images_dir)
            self.create_note(html_content, item_key)

        return item_key, True

    def update_paper(self, paper: Paper, images_dir: str = "./images") -> None:
        """Update an existing paper in Zotero.

        Args:
            paper: Paper object with zotero_key set
            images_dir: Directory containing image files

        Raises:
            ValueError: If paper doesn't have a zotero_key
            Exception: If Zotero API call fails
        """
        if not paper.zotero_key:
            raise ValueError("Paper must have a zotero_key to update")

        # Get current item
        item = self.zot.item(paper.zotero_key)

        # Update fields
        item['data']['title'] = paper.title
        if paper.url:
            item['data']['url'] = paper.url

        # Update tags
        all_tags = [{'tag': paper.category}] + [{'tag': tag} for tag in paper.tags]
        item['data']['tags'] = all_tags

        # Update the item
        self.zot.update_item(item)
        print(f"Updated paper '{paper.title}'")

        # Handle notes - delete old, create new
        children = self.zot.children(paper.zotero_key)
        for child in children:
            if child['data']['itemType'] == 'note':
                self.zot.delete_item(child)
                time.sleep(0.1)

        # Create new note with base64-embedded images
        if paper.notes:
            html_content = org_to_html(paper.notes, images_dir=images_dir)
            self.create_note(html_content, paper.zotero_key)
            print(f"Updated notes for '{paper.title}'")

    def fetch_all_papers(self) -> List[Paper]:
        """Fetch all papers from Zotero.

        Returns:
            List of Paper objects
        """
        papers = []

        # Get all top-level items
        items = self.zot.items(limit=None)

        for item in items:
            data = item['data']

            # Skip standalone attachments and notes
            if data['itemType'] in ['attachment', 'note']:
                continue

            # Create Paper object
            paper = Paper(
                title=data.get('title', 'Untitled'),
                category='General',  # Will be extracted from tags
                url=data.get('url', ''),
                zotero_key=item['key'],
                zotero_version=item['version'],
                zotero_item_type=data['itemType']
            )

            # Extract category from tags (first tag becomes category)
            if 'tags' in data and data['tags']:
                paper.category = data['tags'][0]['tag']
                paper.tags = [tag['tag'] for tag in data['tags'][1:]]

            # Fetch children (notes and attachments)
            children = self.zot.children(item['key'])

            attachment_mapping = {}  # attachment_key -> local_path
            notes_html = []

            for child in children:
                child_data = child['data']

                if child_data['itemType'] == 'note':
                    notes_html.append(child_data.get('note', ''))

                elif child_data['itemType'] == 'attachment':
                    filename = child_data.get('filename', '')
                    if filename:
                        local_path = f"./images/{filename}"
                        attachment_mapping[child['key']] = local_path
                        paper.images.append(local_path)

            # Convert notes from HTML to org
            if notes_html:
                combined_html = ''.join(notes_html)
                paper.notes = html_to_org(combined_html, attachment_mapping)

            papers.append(paper)

        return papers

    def fetch_paper(self, item_key: str) -> Optional[Paper]:
        """Fetch a specific paper by key.

        Args:
            item_key: Zotero item key

        Returns:
            Paper object or None if not found
        """
        try:
            item = self.zot.item(item_key)
        except Exception:
            return None

        data = item['data']

        paper = Paper(
            title=data.get('title', 'Untitled'),
            category='General',
            url=data.get('url', ''),
            zotero_key=item['key'],
            zotero_version=item['version'],
            zotero_item_type=data['itemType']
        )

        # Extract tags
        if 'tags' in data and data['tags']:
            paper.category = data['tags'][0]['tag']
            paper.tags = [tag['tag'] for tag in data['tags'][1:]]

        # Fetch children
        children = self.zot.children(item['key'])

        attachment_mapping = {}
        notes_html = []

        for child in children:
            child_data = child['data']

            if child_data['itemType'] == 'note':
                notes_html.append(child_data.get('note', ''))

            elif child_data['itemType'] == 'attachment':
                filename = child_data.get('filename', '')
                if filename:
                    local_path = f"./images/{filename}"
                    attachment_mapping[child['key']] = local_path
                    paper.images.append(local_path)

        if notes_html:
            combined_html = ''.join(notes_html)
            paper.notes = html_to_org(combined_html, attachment_mapping)

        return paper

    def upload_image(self, image_path: str, parent_key: str) -> str:
        """Upload an image as an attachment.

        Args:
            image_path: Path to image file
            parent_key: Parent item key

        Returns:
            Attachment key

        Raises:
            FileNotFoundError: If image doesn't exist
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        # Upload attachment
        resp = self.zot.attachment_simple([image_path], parent_key)

        # Check various response formats
        if resp and 'success' in resp and len(resp['success']) > 0:
            # Format: {'success': [{'key': '...', ...}], ...}
            attachment_key = resp['success'][0]['key']
            print(f"Uploaded image: {os.path.basename(image_path)} -> {attachment_key}")
            return attachment_key
        elif resp and 'unchanged' in resp and len(resp['unchanged']) > 0:
            # Image already exists, use existing key
            attachment_key = resp['unchanged'][0]['key']
            print(f"Image already exists: {os.path.basename(image_path)} -> {attachment_key}")
            return attachment_key
        elif resp and 'successful' in resp and '0' in resp['successful']:
            # Alternative format: {'successful': {'0': {'key': '...'}}}
            attachment_key = resp['successful']['0']['key']
            print(f"Uploaded image: {os.path.basename(image_path)} -> {attachment_key}")
            return attachment_key
        else:
            raise Exception(f"Failed to upload image: {resp}")

    def upload_embedded_image(self, image_path: str, note_key: str) -> str:
        """Upload an image as an embedded_image attachment to a note.

        Args:
            image_path: Path to image file
            note_key: Parent note item key

        Returns:
            Attachment key

        Raises:
            FileNotFoundError: If image doesn't exist
        """
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")

        # First upload as a regular attachment using attachment_simple
        resp = self.zot.attachment_simple([image_path], note_key)

        # Get the attachment key
        attachment_key = None
        if resp and 'success' in resp and len(resp['success']) > 0:
            attachment_key = resp['success'][0]['key']
        elif resp and 'unchanged' in resp and len(resp['unchanged']) > 0:
            attachment_key = resp['unchanged'][0]['key']
        elif resp and 'successful' in resp and '0' in resp['successful']:
            attachment_key = resp['successful']['0']['key']

        if not attachment_key:
            raise Exception(f"Failed to upload image to note: {resp}")

        # Now update it to be embedded_image link mode
        time.sleep(0.3)  # Small delay to ensure item is created
        att_item = self.zot.item(attachment_key)
        att_item['data']['linkMode'] = 'embedded_image'
        self.zot.update_item(att_item)

        print(f"Uploaded embedded image: {os.path.basename(image_path)} -> {attachment_key}")
        return attachment_key

    def create_note(self, html_content: str, parent_key: str) -> str:
        """Create a note as a child item.

        Args:
            html_content: HTML content for the note
            parent_key: Parent item key

        Returns:
            Note item key
        """
        note_template = self.zot.item_template('note')
        note_template['note'] = html_content

        resp = self.zot.create_items([note_template], parent_key)

        if 'successful' in resp and '0' in resp['successful']:
            note_key = resp['successful']['0']['key']
            print(f"Created note for item {parent_key}")
            return note_key
        else:
            raise Exception(f"Failed to create note: {resp}")

    def delete_paper(self, item_key: str) -> None:
        """Delete a paper and all its children.

        Args:
            item_key: Zotero item key to delete
        """
        item = self.zot.item(item_key)
        self.zot.delete_item(item)
        print(f"Deleted item {item_key}")

    def get_library_stats(self) -> dict:
        """Get statistics about the Zotero library.

        Returns:
            Dictionary with stats
        """
        items = self.zot.items(limit=None)

        stats = {
            'total_items': len(items),
            'item_types': {},
            'tags': {},
        }

        for item in items:
            item_type = item['data']['itemType']
            stats['item_types'][item_type] = stats['item_types'].get(item_type, 0) + 1

            for tag in item['data'].get('tags', []):
                tag_name = tag['tag']
                stats['tags'][tag_name] = stats['tags'].get(tag_name, 0) + 1

        return stats


if __name__ == '__main__':
    """Test the Zotero client."""
    client = ZoteroClient()

    print("=== Zotero Library Stats ===")
    stats = client.get_library_stats()

    print(f"Total items: {stats['total_items']}")
    print(f"\nItem types:")
    for item_type, count in stats['item_types'].items():
        print(f"  {item_type}: {count}")

    print(f"\nTop tags:")
    sorted_tags = sorted(stats['tags'].items(), key=lambda x: x[1], reverse=True)
    for tag, count in sorted_tags[:10]:
        print(f"  {tag}: {count}")
