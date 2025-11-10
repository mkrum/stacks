"""Convert between org-mode and HTML formats for Zotero notes."""

import re
import base64
import os
from typing import Dict, List
from bs4 import BeautifulSoup


def image_to_base64_data_url(image_path: str) -> str:
    """Convert image file to base64 data URL.

    Args:
        image_path: Path to image file

    Returns:
        Base64 data URL string or None if file doesn't exist
    """
    if not os.path.exists(image_path):
        return None

    # Determine MIME type
    ext = os.path.splitext(image_path)[1].lower()
    mime_types = {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.gif': 'image/gif',
    }
    mime_type = mime_types.get(ext, 'image/png')

    # Read and encode
    with open(image_path, 'rb') as f:
        data = base64.b64encode(f.read()).decode('utf-8')

    return f"data:{mime_type};base64,{data}"


def org_to_html(org_content: str, image_attachments: Dict[str, str] = None, images_dir: str = "./images") -> str:
    """Convert org-mode content to HTML for Zotero notes.

    Args:
        org_content: Org-mode formatted text
        image_attachments: Optional dict mapping image paths to Zotero attachment keys
                          e.g., {"./images/fig1.png": "ABCD1234"}

    Returns:
        HTML formatted string suitable for Zotero notes
    """
    if not org_content.strip():
        return ""

    image_attachments = image_attachments or {}
    lines = org_content.split('\n')
    html_parts = []

    in_quote = False
    in_list = False
    list_items = []
    current_paragraph = []
    current_list_item = []  # For multi-line list items
    quote_paragraphs = []  # Collect all paragraphs within a quote block

    for line in lines:
        stripped = line.strip()

        # Handle quote blocks
        if stripped == '#+BEGIN_QUOTE':
            # Flush current content
            if in_list and current_list_item:
                list_items.append(f"<li>{' '.join(current_list_item)}</li>")
                current_list_item = []
            if in_list:
                html_parts.append(f"<ul>{''.join(list_items)}</ul>")
                list_items = []
                in_list = False
            if current_paragraph:
                html_parts.append(f"<p>{' '.join(current_paragraph)}</p>")
                current_paragraph = []
            in_quote = True
            quote_paragraphs = []
            continue

        if stripped == '#+END_QUOTE':
            # Flush any remaining paragraph content
            if current_paragraph:
                quote_paragraphs.append(' '.join(current_paragraph))
                current_paragraph = []

            # Build blockquote with all paragraphs
            if quote_paragraphs:
                quote_html = ''.join(f"<p>{para}</p>" for para in quote_paragraphs)
                html_parts.append(f"<blockquote>{quote_html}</blockquote>")
                quote_paragraphs = []

            in_quote = False
            continue

        # Handle image links
        image_match = re.match(r'\[\[(\.\/images\/[^\]]+)\]\]', stripped)
        if image_match:
            # Flush current list item if in list
            if in_list and current_list_item:
                list_items.append(f"<li>{' '.join(current_list_item)}</li>")
                current_list_item = []
            # Flush current list
            if in_list:
                html_parts.append(f"<ul>{''.join(list_items)}</ul>")
                list_items = []
                in_list = False
            # Flush paragraph
            if current_paragraph:
                if in_quote:
                    # Add paragraph to quote collection
                    quote_paragraphs.append(' '.join(current_paragraph))
                    current_paragraph = []
                else:
                    html_parts.append(f"<p>{' '.join(current_paragraph)}</p>")
                    current_paragraph = []

            # Add image
            image_path = image_match.group(1)

            # Try to convert to base64 data URL
            full_path = os.path.join(images_dir, os.path.basename(image_path))
            data_url = image_to_base64_data_url(full_path)

            if data_url:
                # Embed as base64 data URL
                html_parts.append(f'<p><img src="{data_url}" alt="" width="400"></p>')
            elif image_attachments and image_path in image_attachments:
                # Fall back to attachment key if provided
                attachment_key = image_attachments[image_path]
                html_parts.append(
                    f'<p><img alt="" data-attachment-key="{attachment_key}" width="400"></p>'
                )
            else:
                # Image not found
                html_parts.append(f'<p>[Image: {image_path}]</p>')
            continue

        # Handle bullet lists
        if stripped.startswith('- '):
            # Flush current paragraph
            if current_paragraph:
                if in_quote:
                    # Add paragraph to quote collection
                    quote_paragraphs.append(' '.join(current_paragraph))
                    current_paragraph = []
                else:
                    html_parts.append(f"<p>{' '.join(current_paragraph)}</p>")
                current_paragraph = []

            # Flush previous list item if exists
            if current_list_item:
                list_items.append(f"<li>{' '.join(current_list_item)}</li>")
                current_list_item = []

            in_list = True
            # Extract list item content (remove leading '- ')
            item_content = stripped[2:].strip()
            current_list_item.append(item_content)
            continue

        # Check if this is a continuation line (indented, while in a list)
        if in_list and line and line[0] == ' ' and stripped:
            # This is a continuation of the current list item
            current_list_item.append(stripped)
            continue

        # Not a continuation - flush list if needed
        if in_list:
            if current_list_item:
                list_items.append(f"<li>{' '.join(current_list_item)}</li>")
                current_list_item = []
            html_parts.append(f"<ul>{''.join(list_items)}</ul>")
            list_items = []
            in_list = False

        # Handle empty lines
        if not stripped:
            # Flush current paragraph
            if current_paragraph:
                if in_quote:
                    # Add paragraph to quote collection
                    quote_paragraphs.append(' '.join(current_paragraph))
                    current_paragraph = []
                else:
                    html_parts.append(f"<p>{' '.join(current_paragraph)}</p>")
                    current_paragraph = []
            continue

        # Regular text line
        if in_quote or stripped:
            current_paragraph.append(stripped if stripped else '')

    # Flush remaining content
    if in_list and current_list_item:
        list_items.append(f"<li>{' '.join(current_list_item)}</li>")
    if in_list and list_items:
        html_parts.append(f"<ul>{''.join(list_items)}</ul>")

    if current_paragraph:
        if in_quote:
            # Add final paragraph to quote collection
            quote_paragraphs.append(' '.join(current_paragraph))
        else:
            html_parts.append(f"<p>{' '.join(current_paragraph)}</p>")

    # Flush any remaining quote block
    if in_quote and quote_paragraphs:
        quote_html = ''.join(f"<p>{para}</p>" for para in quote_paragraphs)
        html_parts.append(f"<blockquote>{quote_html}</blockquote>")

    html = ''.join(html_parts)

    # Wrap in proper Zotero note structure
    return f'<div data-schema-version="9">{html}</div>'


def html_to_org(html_content: str, attachment_mapping: Dict[str, str] = None) -> str:
    """Convert HTML content from Zotero notes to org-mode format.

    Args:
        html_content: HTML formatted string from Zotero
        attachment_mapping: Optional dict mapping Zotero attachment keys to local paths
                           e.g., {"ABCD1234": "./images/fig1.png"}

    Returns:
        Org-mode formatted string
    """
    if not html_content.strip():
        return ""

    attachment_mapping = attachment_mapping or {}

    # Parse HTML
    soup = BeautifulSoup(html_content, 'html.parser')

    org_parts = []

    # Process elements
    for element in soup.descendants:
        if element.name == 'p':
            # Check for images in paragraph
            img = element.find('img')
            if img and img.get('data-attachment-key'):
                attachment_key = img['data-attachment-key']
                if attachment_key in attachment_mapping:
                    org_parts.append(f"[[{attachment_mapping[attachment_key]}]]")
                else:
                    org_parts.append(f"[Image: {attachment_key}]")
            else:
                # Regular paragraph
                text = element.get_text(separator='<br>', strip=True)
                if text:
                    # Convert <br> back to newlines
                    text = text.replace('<br>', '\n')
                    org_parts.append(text)

        elif element.name == 'ul':
            # Process list items
            for li in element.find_all('li', recursive=False):
                text = li.get_text(strip=True)
                if text:
                    org_parts.append(f"- {text}")

        elif element.name == 'blockquote':
            # Quote block
            text = element.get_text(strip=True)
            if text:
                org_parts.append("#+BEGIN_QUOTE")
                org_parts.append(text)
                org_parts.append("#+END_QUOTE")

    # Join with newlines and clean up
    org_content = '\n'.join(org_parts)

    # Clean up excessive newlines
    org_content = re.sub(r'\n{3,}', '\n\n', org_content)

    return org_content.strip()


def extract_image_references(html_content: str) -> List[str]:
    """Extract Zotero attachment keys from HTML content.

    Args:
        html_content: HTML content from Zotero note

    Returns:
        List of attachment keys
    """
    soup = BeautifulSoup(html_content, 'html.parser')
    attachment_keys = []

    for img in soup.find_all('img'):
        key = img.get('data-attachment-key')
        if key:
            attachment_keys.append(key)

    return attachment_keys


if __name__ == '__main__':
    """Test the converter with sample content."""

    # Test org to HTML
    org_sample = """- This is a bullet point
- Another bullet point with some content
- Third point

This is a regular paragraph with some text.
It spans multiple lines.

#+BEGIN_QUOTE
This is a quoted section.
It has multiple lines too.
#+END_QUOTE

[[./images/test.png]]

Another paragraph after the image.
"""

    print("=== Testing org_to_html ===")
    print("Input (org):")
    print(org_sample)
    print("\nOutput (HTML):")

    image_map = {"./images/test.png": "TEST1234"}
    html_result = org_to_html(org_sample, image_map)
    print(html_result)

    print("\n\n=== Testing html_to_org ===")
    print("Input (HTML):")
    print(html_result)
    print("\nOutput (org):")

    reverse_map = {"TEST1234": "./images/test.png"}
    org_result = html_to_org(html_result, reverse_map)
    print(org_result)

    print("\n\n=== Round-trip comparison ===")
    print("Original:", org_sample.strip())
    print("\nAfter round-trip:", org_result)
    print("\nMatch:", org_sample.strip() == org_result)
