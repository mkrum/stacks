# Stacks: Org-Mode ↔ Zotero Sync System

## Project Overview

This project implements bidirectional sync between org-mode notes (stored in `notes.org`) and Zotero, enabling:
- **Desktop**: Continue using Emacs/org-mode as primary interface
- **Mobile**: Use Zotero's mobile apps (iOS/Android) for full editing
- **Backup**: Automatic cloud backup via Zotero
- **Search**: Enhanced search via Zotero's search capabilities

## Current Status

**✅ CORE SYSTEM COMPLETE - Ready for Production Use!**

**Completed:**
- ✅ Zotero account setup and API credentials configured
- ✅ Python dependencies installed (pyzotero, beautifulsoup4, pypandoc, python-dotenv)
- ✅ Project structure created
- ✅ Data models implemented (`src/models.py`)
- ✅ Org-mode parser (`src/org_parser.py`) - parses all 66 papers with notes and images
- ✅ Org-mode generator (`src/org_generator.py`) - generates notes.org from Paper objects
- ✅ HTML converter (`src/html_converter.py`) - org ↔ HTML with base64-embedded images
- ✅ Zotero client wrapper (`src/zotero_client.py`) - high-level API with duplicate detection
- ✅ CLI interface (`src/cli.py`) - import, export, and status commands
- ✅ Import functionality: Org → Zotero with duplicate detection and updating
- ✅ Multi-line bullet point support in notes
- ✅ Base64-embedded images in notes (displays on web/mobile)
- ✅ **Automatic metadata fetching** (`src/citoid_fetcher.py`) - Uses Wikipedia's Citoid service (Zotero translators) to automatically fetch bibliographic data from URLs

**Tested & Working:**
- ✅ Import creates new papers with notes and images
- ✅ Duplicate detection by URL and title
- ✅ Updating existing papers with latest notes
- ✅ Images display correctly in Zotero web interface
- ✅ Automatic metadata fetching from URLs (arXiv, DOIs, journal pages, PubMed, etc.)

**Pending:**
- ⬜ Export script: Zotero → Org (code exists, needs testing)
- ⬜ Bidirectional sync logic with conflict detection
- ⬜ Full round-trip testing (org → Zotero → org)

## Tech Stack

**Package Manager:** uv (https://github.com/astral-sh/uv)
```bash
# Add dependencies
uv add package-name

# Run Python scripts
uv run python script.py

# Sync dependencies from pyproject.toml
uv sync
```

**Dependencies:**
- `pyzotero` - Python client for Zotero API
- `beautifulsoup4` - HTML parsing/manipulation for notes
- `pypandoc` - Converting between org-mode and HTML (if needed)
- `python-dotenv` - Loading environment variables

**Python Version:** 3.13+ (specified in `pyproject.toml`)

## Configuration

**Environment Variables** (stored in `.env`):
```
ZOTERO_API_KEY=<your_key>
ZOTERO_USER_ID=<your_id>
ZOTERO_LIBRARY_TYPE=user
NOTES_ORG_PATH=notes.org
IMAGES_DIR=images
```

**Getting Zotero Credentials:**
1. Go to https://www.zotero.org/settings/keys
2. Create new private key with library access + write permissions
3. Copy API key and User ID

## Data Structure Mapping

### Org-Mode Structure
```org
* Category (L1 header, e.g., "General", "To Read")
** Paper Title (L2 header)
https://arxiv.org/abs/2024.12345
- Note content here
- More notes
[[./images/fig1.png]]
```

### Zotero Structure (As Implemented)
```
Paper Item (preprint/journalArticle/etc)
├─ title: "Paper Title"
├─ url: "https://arxiv.org/abs/2024.12345"
├─ tags: [{'tag': 'General'}]  ← Category becomes a tag
├─ itemType: "preprint"
│
└─ Child: Note Item
   └─ note: "<div data-schema-version=\"9\">
              <ul>
                <li>Bullet point with continuation lines</li>
              </ul>
              <p><img src=\"data:image/png;base64,...\" width=\"400\"></p>
            </div>"
```

### Key Design Decisions

1. **Generic Item Type Support**: Work with ANY Zotero item type (preprint, journalArticle, book, etc.)
   - Default to `preprint` when creating new items
   - Store original `itemType` for round-trip fidelity

2. **Category → Tags**: L1 headers in org-mode become Zotero tags

3. **Notes as HTML**: Zotero notes use HTML; convert org-mode ↔ HTML
   - Multi-line bullet points: Continuation lines (indented) are properly combined
   - Quote blocks: `#+BEGIN_QUOTE` → `<blockquote>`
   - Paragraphs and lists properly formatted

4. **Base64-Embedded Images** (Final Implementation):
   - Images are embedded directly in note HTML as base64 data URLs
   - Format: `<img src="data:image/png;base64,..." width="400">`
   - **Pros**: Works perfectly on web and mobile, no separate attachments needed
   - **Cons**: Increases note size, but this is acceptable for reasonable image counts
   - In Org: Standard `[[./images/filename.png]]` syntax

5. **Duplicate Detection**:
   - Checks by URL first (most reliable), then by title
   - Updates existing papers instead of creating duplicates
   - Caches items list for performance during batch imports

## Python Data Model

```python
@dataclass
class Paper:
    """Represents a paper with notes and attachments."""

    # Core metadata (works for ANY item type)
    title: str
    category: str                      # L1 header from org ("General", "To Read")
    url: Optional[str] = None          # arXiv or other URL

    # Content
    notes: str = ""                    # Org-mode format (converted to HTML for Zotero)
    images: List[str] = []             # ["./images/fig1.png", ...]

    # Optional metadata
    tags: List[str] = []               # Additional tags beyond category

    # Sync tracking
    zotero_key: Optional[str] = None           # Zotero item ID (once synced)
    zotero_version: Optional[int] = None       # Zotero version number (for conflict detection)
    zotero_item_type: str = "preprint"         # Actual Zotero item type
    last_synced: Optional[datetime] = None     # Last sync timestamp

    # For debugging/fidelity
    raw_org_content: str = ""          # Original org content
```

## Zotero API Reference

### Common Item Types
- `preprint` - Most common for arXiv papers
- `journalArticle` - Published journal articles
- `conferencePaper`, `book`, `blogPost`, etc.
- Full list: https://api.zotero.org/itemTypes

### Core pyzotero Operations

**Creating Items:**
```python
from pyzotero import zotero

# Initialize
zot = zotero.Zotero(user_id, 'user', api_key)

# Create paper
article = zot.item_template('preprint')
article['title'] = 'Paper Title'
article['url'] = 'https://arxiv.org/...'
article['tags'] = [{'tag': 'General'}, {'tag': 'machine-learning'}]

resp = zot.create_items([article])
item_key = resp['successful']['0']['key']

# Add note as child
note = zot.item_template('note')
note['note'] = '<p>My notes in HTML</p>'
zot.create_items([note], parentid=item_key)

# Add image attachment
zot.attachment_simple(['./images/fig.png'], parentid=item_key)
```

**Retrieving Items:**
```python
# Get all items
items = zot.items(limit=100)

# Get specific item
item = zot.item(item_key)

# Get children (notes and attachments)
children = zot.children(item_key)
```

**Updating Items:**
```python
# Modify item data
item['data']['title'] = 'Updated Title'
item['data']['version']  # Important: must match current version

# Update
zot.update_items([item])
```

### Important Zotero Concepts

1. **Item Keys**: Every item has a unique key (e.g., "P63IGB85")
2. **Versions**: Each item has a version number; must match for updates (optimistic locking)
3. **Parent-Child**: Notes and attachments are child items with `parentItem` field
4. **Link Modes**: Attachments can be:
   - `imported_file` - Regular file attachment
   - `embedded_image` - Image embedded in a note
   - `linked_url` - External link

## File Structure

```
stacks/
├── .env                    # API credentials (not committed)
├── .venv/                  # Virtual environment
├── about.org               # Project requirements
├── notes.org               # Main org-mode notes (source of truth initially)
├── images/                 # Image files (130+ PNG files)
├── pyproject.toml          # Python dependencies
├── uv.lock                 # Locked dependencies
├── CLAUDE.md               # This file
│
├── src/                    # Source code
│   ├── models.py           # Paper dataclass and data models
│   ├── org_parser.py       # Parse notes.org → Paper objects
│   ├── org_generator.py    # Generate notes.org from Paper objects
│   ├── zotero_client.py    # Zotero API wrapper
│   ├── sync_engine.py      # Bidirectional sync logic
│   ├── html_converter.py   # Org-mode ↔ HTML conversion
│   └── cli.py              # Command-line interface
│
├── tests/                  # Test files
│   └── test_*.py
│
├── scripts/                # Utility scripts
│   ├── explore_zotero.py   # API exploration
│   └── fetch_test_item.py  # Fetch and inspect items
│
└── data/                   # Sync metadata (future)
    └── sync_state.json     # Track sync state, mappings
```

## Implementation Plan

### Phase 1: Core Parsing & Data Models (4-6 hours)

**1.1 Org Parser** (`src/org_parser.py`)
- Parse notes.org structure:
  - Extract L1 headers (categories)
  - Extract L2 headers (paper titles)
  - Extract URLs (first line matching `https?://...`)
  - Extract notes content (everything else)
  - Extract images (`[[./images/filename.png]]`)
- Return list of `Paper` objects

**1.2 Org Generator** (`src/org_generator.py`)
- Take list of `Paper` objects
- Generate notes.org matching original format:
  - Group by category (L1 headers)
  - Papers as L2 headers
  - URL on line after title
  - Notes content
  - Image links

**1.3 HTML Converter** (`src/html_converter.py`)
- Convert org-mode text → HTML for Zotero notes
  - Bullet lists (`- item`) → `<ul><li>item</li></ul>`
  - Paragraphs → `<p>...</p>`
  - Image references → `<img data-attachment-key="KEY">`
  - Quote blocks → `<blockquote>`
- Convert HTML → org-mode for export
  - Strip HTML tags intelligently
  - Convert `<ul><li>` → `- `
  - Extract image references

### Phase 2: Zotero Integration (3-4 hours)

**2.1 Zotero Client** (`src/zotero_client.py`)
- Wrapper around pyzotero with high-level operations:
  ```python
  def create_paper(paper: Paper) -> str:
      """Create paper in Zotero, return item_key."""

  def update_paper(paper: Paper) -> None:
      """Update existing paper in Zotero."""

  def fetch_all_papers() -> List[Paper]:
      """Fetch all papers from Zotero."""

  def upload_image(image_path: str, parent_key: str) -> str:
      """Upload image, return attachment_key."""
  ```

**2.2 Import Script** (Org → Zotero)
- Parse notes.org
- For each paper:
  - Create Zotero item (default to `preprint`)
  - Upload images as attachments
  - Create note with HTML content (with image references)
  - Store mapping (paper → zotero_key)
- Save sync state

### Phase 3: Export & Bidirectional Sync (2-3 hours)

**3.1 Export Script** (Zotero → Org)
- Fetch all items from Zotero
- Filter to relevant item types (skip standalone notes, PDFs, etc.)
- For each item:
  - Extract metadata (title, url, tags)
  - Fetch child notes and attachments
  - Convert HTML notes → org-mode
  - Map image attachments → local files
- Generate notes.org

**3.2 Sync Engine** (`src/sync_engine.py`)
- Detect changes on both sides (timestamps, versions, content hashes)
- Merge strategies:
  - **Last-write-wins**: Simple, use timestamps
  - **Three-way merge**: Complex, track common ancestor
- Conflict detection and resolution
- Maintain sync state database

### Phase 4: CLI & Testing (1-2 hours)

**4.1 CLI** (`src/cli.py`)
```bash
# Import all from org to Zotero
python -m src.cli import

# Export from Zotero to org
python -m src.cli export

# Bidirectional sync
python -m src.cli sync

# Status report
python -m src.cli status
```

**4.2 Testing**
- Test with subset of papers first
- Verify round-trip: org → Zotero → org produces identical result
- Test on mobile: add paper on phone → sync → appears in org
- Test reverse: edit in Emacs → sync → appears on phone

## Key Challenges & Solutions

### Challenge 1: Image Reference Mapping
**Problem**: Org uses `[[./images/fig.png]]`, Zotero uses `<img data-attachment-key="KEY">`

**Solution**:
- Maintain mapping: `{attachment_key: filename}` during sync
- When converting org → HTML: upload image first, get key, insert in HTML
- When converting HTML → org: fetch attachment by key, get filename, use local path

### Challenge 2: HTML in Notes
**Problem**: Zotero requires HTML, org-mode is plain text with markup

**Solution**:
- Use simple regex-based converter for common cases:
  - Bullets, paragraphs, quotes
  - Don't try to handle complex org features (tables, code blocks, etc.)
- Alternative: Use pandoc for more robust conversion
  ```python
  import pypandoc
  html = pypandoc.convert_text(org_content, 'html', format='org')
  ```

### Challenge 3: Sync State Management
**Problem**: Need to know what changed and where

**Solution**:
- Store sync metadata in `data/sync_state.json`:
  ```json
  {
    "papers": {
      "paper_title_hash": {
        "zotero_key": "P63IGB85",
        "zotero_version": 5,
        "last_synced": "2025-11-10T19:30:00Z",
        "org_content_hash": "abc123...",
        "zotero_content_hash": "def456..."
      }
    }
  }
  ```
- On sync:
  - Compare current hashes with stored hashes
  - If org changed: push to Zotero
  - If Zotero changed: pull to org
  - If both changed: conflict (flag for manual resolution)

### Challenge 4: Existing Papers in Zotero
**Problem**: User might already have papers in Zotero

**Solution**:
- First sync is "import": treats org as source of truth
- Create all papers from org → Zotero
- Or: provide "merge" mode that tries to match by title/URL

## Testing Strategy

### Unit Tests
- Test org parser with sample org snippets
- Test HTML converter with various inputs
- Test Zotero client methods (use test library/sandbox)

### Integration Tests
1. Create test paper in notes.org
2. Run import → verify in Zotero
3. Edit in Zotero
4. Run export → verify changes in notes.org
5. Edit in notes.org
6. Run sync → verify changes in Zotero

### Manual Testing
1. Add paper on mobile (Zotero app)
2. Run sync on computer
3. Verify paper appears in notes.org
4. Edit notes in Emacs
5. Run sync
6. Verify changes on mobile

## Gotchas & Important Notes

1. **Zotero Rate Limits**: API has rate limits; add delays between bulk operations
2. **Image File Sizes**: 130+ images might hit storage limits (free: 300MB)
3. **HTML Schema Version**: Zotero notes have `data-schema-version="9"` attribute
4. **Quote Blocks**: Org `#+BEGIN_QUOTE` blocks should convert to `<blockquote>`
5. **Empty Lines**: Preserve spacing/structure when converting
6. **URL Extraction**: Some papers might not have URLs; handle gracefully
7. **Item Type Flexibility**: Don't assume `preprint`; read actual `itemType`
8. **Version Conflicts**: Always check `version` field before updating

## Development Workflow

```bash
# 1. Make changes to code
vim src/org_parser.py

# 2. Test locally
uv run python src/org_parser.py

# 3. Run tests
uv run pytest tests/

# 4. Try on small subset first
uv run python -m src.cli import --limit 5

# 5. Check Zotero web interface to verify

# 6. Export back to org and diff
uv run python -m src.cli export
diff notes.org notes.org.backup
```

## Useful Commands

```bash
# Explore Zotero API
uv run python scripts/explore_zotero.py

# Fetch specific item
uv run python scripts/fetch_test_item.py

# Get item templates
curl "https://api.zotero.org/items/new?itemType=preprint"

# List item types
curl "https://api.zotero.org/itemTypes"

# Check current library
uv run python -c "
from pyzotero import zotero
from dotenv import load_dotenv
import os
load_dotenv()
zot = zotero.Zotero(os.getenv('ZOTERO_USER_ID'), 'user', os.getenv('ZOTERO_API_KEY'))
print(f'Items: {len(zot.items())}')
"
```

## Resources

- **Zotero API Docs**: https://www.zotero.org/support/dev/web_api/v3/start
- **Pyzotero Docs**: https://pyzotero.readthedocs.io/
- **Org-mode Syntax**: https://orgmode.org/manual/
- **UV Package Manager**: https://github.com/astral-sh/uv

## Quick Start

### Import All Papers to Zotero
```bash
# Check current status
uv run python -m src.cli status

# Import all papers (creates new, updates existing)
# By default, this fetches metadata from URLs using Zotero translators
uv run python -m src.cli import

# Import with a limit (for testing)
uv run python -m src.cli import --limit 10

# Import without metadata fetching (faster, but less metadata)
uv run python -m src.cli import --no-fetch-metadata

# Import and continue on errors
uv run python -m src.cli import --continue-on-error
```

### Export from Zotero to Org
```bash
# Export all papers from Zotero to notes.org
uv run python -m src.cli export

# Export to a different file
uv run python -m src.cli export --output notes_backup.org
```

### How It Works

**Import Process (org → Zotero):**
1. Parses `notes.org` to extract papers, notes, and images
2. For each paper:
   - Checks if it already exists (by URL or title)
   - If exists: Updates with latest notes and images
   - If new: Creates paper with notes and base64-embedded images
3. Reports: Created X, Updated Y, Errors Z

**Export Process (Zotero → org):**
1. Fetches all papers from Zotero
2. Converts HTML notes back to org-mode format
3. Extracts images from base64 and saves to `images/` directory
4. Generates `notes.org` with original structure

## Next Steps

**Ready Now:**
1. ✅ Import all 66 papers to Zotero: `uv run python -m src.cli import`
2. ✅ Verify on Zotero web interface (check notes and images)
3. ✅ Test mobile app (notes and images should display)

**To Implement:**
4. ⬜ Test export script: `uv run python -m src.cli export`
5. ⬜ Verify round-trip fidelity (org → Zotero → org)
6. ⬜ Add bidirectional sync with conflict detection
7. ⬜ Add manual sync workflow: edit on mobile → export → merge

**Future Enhancements:**
- Automatic sync daemon (watch for changes)
- Conflict resolution UI
- Support for Zotero collections (not just tags)
- PDF attachment handling

## Success Criteria

**Completed:**
- ✅ Can import 66 papers from notes.org to Zotero
- ✅ All 122 images properly embedded in notes (base64)
- ✅ Multi-line bullet points preserved correctly
- ✅ Duplicate detection prevents creating copies
- ✅ Updating existing papers works correctly
- ✅ Images display on Zotero web interface

**To Test:**
- ⬜ Export from Zotero back to notes.org
- ⬜ Round-trip produces identical/acceptable org file
- ⬜ Can add paper on mobile → export → appears in org
- ⬜ Can edit in Emacs → import → appears on mobile
- ⬜ All original org-mode structure preserved

## Known Limitations & Trade-offs

1. **Base64 Images**: Images are embedded as base64 in HTML, which increases note size. This is acceptable for reasonable image counts (<10 per paper) but may be slow for papers with many large images.

2. **No Conflict Detection Yet**: If you edit the same paper in both org-mode and Zotero, the last import/export wins. Manual conflict resolution required.

3. **Quote Block Formatting**: Quote blocks lose some newline formatting in round-trip conversion (HTML treats multiple newlines as one).

4. **No PDF Attachments**: Currently only handles notes and images. PDF attachments are ignored.

5. **Tags = Categories**: Only the L1 header (category) becomes a tag. No support for additional tagging yet.

## Troubleshooting

### Import Issues

**"Zotero credentials not found"**
- Check that `.env` file exists with `ZOTERO_API_KEY` and `ZOTERO_USER_ID`
- Verify credentials at https://www.zotero.org/settings/keys

**"Image not found" warnings**
- Ensure images exist in the `images/` directory
- Check that image paths in notes.org match actual filenames

**Duplicates being created**
- Duplicate detection uses URL (primary) or title (fallback)
- Papers without URLs may create duplicates if titles don't match exactly
- Manually delete duplicates from Zotero web interface

### Performance

**Import is slow**
- Normal! Each paper requires multiple API calls (create item, create note, etc.)
- Average: ~2-3 seconds per paper
- 66 papers ≈ 3-4 minutes total
- Use `--limit` flag to test with smaller batches first

**Large images causing issues**
- Base64 encoding increases size by ~33%
- Consider compressing images before import if notes become too large
- Zotero has no strict size limit, but very large notes may be slow on mobile

### Verification

**Check import success:**
1. Go to https://www.zotero.org/
2. Click on "My Library"
3. Look for papers with your tags (General, To Read, etc.)
4. Click on a paper → right panel shows notes with images

**Check mobile:**
1. Open Zotero app (iOS/Android)
2. Navigate to paper
3. Tap notes section
4. Images should display inline
