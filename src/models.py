"""Data models for the Stacks sync system."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional


@dataclass
class Paper:
    """Represents a paper with notes and attachments.

    This model supports ANY Zotero item type (preprint, journalArticle, book, etc.)
    and maintains bidirectional sync between org-mode and Zotero.
    """

    # Core metadata (works for ANY item type)
    title: str
    category: str                       # L1 header from org ("General", "To Read")
    url: Optional[str] = None           # arXiv or other URL

    # Content
    notes: str = ""                     # Org-mode format (converted to HTML for Zotero)
    images: List[str] = field(default_factory=list)  # ["./images/fig1.png", ...]

    # Optional metadata
    tags: List[str] = field(default_factory=list)    # Additional tags beyond category

    # Sync tracking
    zotero_key: Optional[str] = None                 # Zotero item ID (once synced)
    zotero_version: Optional[int] = None             # Zotero version number (for conflict detection)
    zotero_item_type: str = "preprint"               # Actual Zotero item type
    last_synced: Optional[datetime] = None           # Last sync timestamp

    # For debugging/fidelity
    raw_org_content: str = ""           # Original org content

    def __str__(self) -> str:
        """Human-readable representation."""
        sync_status = f"[synced: {self.zotero_key}]" if self.zotero_key else "[not synced]"
        return f"Paper('{self.title}', category='{self.category}', {sync_status})"

    def __repr__(self) -> str:
        """Detailed representation for debugging."""
        return (
            f"Paper(title={self.title!r}, category={self.category!r}, "
            f"url={self.url!r}, zotero_key={self.zotero_key!r}, "
            f"notes_length={len(self.notes)}, images={len(self.images)})"
        )

    @property
    def has_notes(self) -> bool:
        """Check if paper has any notes content."""
        return bool(self.notes.strip())

    @property
    def has_images(self) -> bool:
        """Check if paper has any images."""
        return bool(self.images)

    @property
    def is_synced(self) -> bool:
        """Check if paper has been synced to Zotero."""
        return self.zotero_key is not None

    def content_hash(self) -> str:
        """Generate a hash of the content for change detection."""
        import hashlib
        content = f"{self.title}|{self.url}|{self.notes}|{'|'.join(self.images)}"
        return hashlib.sha256(content.encode()).hexdigest()[:16]


@dataclass
class ImageAttachment:
    """Represents an image attachment in Zotero."""

    filename: str                       # "fig1.png"
    local_path: str                     # "./images/fig1.png"
    zotero_key: Optional[str] = None    # Attachment key in Zotero
    parent_key: Optional[str] = None    # Parent paper's key

    def __str__(self) -> str:
        return f"ImageAttachment('{self.filename}')"


@dataclass
class SyncState:
    """Tracks sync state for conflict detection and resolution."""

    paper_title_hash: str               # Hash of paper title for lookup
    zotero_key: str                     # Zotero item key
    zotero_version: int                 # Zotero version number
    last_synced: datetime               # Last sync timestamp
    org_content_hash: str               # Hash of org content at last sync
    zotero_content_hash: str            # Hash of Zotero content at last sync

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON serialization."""
        return {
            "paper_title_hash": self.paper_title_hash,
            "zotero_key": self.zotero_key,
            "zotero_version": self.zotero_version,
            "last_synced": self.last_synced.isoformat(),
            "org_content_hash": self.org_content_hash,
            "zotero_content_hash": self.zotero_content_hash,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "SyncState":
        """Create from dictionary (from JSON)."""
        return cls(
            paper_title_hash=data["paper_title_hash"],
            zotero_key=data["zotero_key"],
            zotero_version=data["zotero_version"],
            last_synced=datetime.fromisoformat(data["last_synced"]),
            org_content_hash=data["org_content_hash"],
            zotero_content_hash=data["zotero_content_hash"],
        )
